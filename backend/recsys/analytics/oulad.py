"""Learning analytics on OULAD: early engagement -> course outcome.

Research question: using only what a platform can observe in the first ``early_days`` days of a
module run (VLE activity, early assessment results, registration timing, prior attempts and
study load), how well can we tell which students will *not* pass (Fail or Withdrawn)?

Design decisions (all reported):

* **No demographics as features.** gender, region, IMD band, age band, disability and highest
  education are excluded, so the model cannot use protected or socio-economic attributes. They are
  used only *after* training to audit error rates per group.
* **No outcome leakage.** Students who had already unregistered before day ``early_days`` are
  excluded (their outcome is known at prediction time). Only assessments due and submitted by
  that day and clicks on days < ``early_days`` are used.
* **Temporal split by presentation.** Train on 2013B + 2013J, tune on 2014B, test once on 2014J
  (later runs predict earlier ones never).
* Models: majority baseline, logistic regression, histogram gradient boosting; selection by
  validation ROC-AUC, decision threshold chosen on validation (max F1).

OULAD covers 7 modules of one UK distance-learning university, so the findings are evidence about
engagement patterns, not a model of the student using this app. The app shows them as insights.
"""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from recsys.config import Settings
from recsys.data.sources import oulad as src

log = logging.getLogger(__name__)

KEY = ["code_module", "code_presentation", "id_student"]
DEMOGRAPHICS = ["gender", "region", "highest_education", "imd_band", "age_band", "disability"]


def build_features(t: dict[str, pd.DataFrame], early_days: int) -> tuple[pd.DataFrame, dict[str, Any]]:
    info = t["studentInfo"].copy()
    reg = t["studentRegistration"]
    df = info.merge(reg, on=KEY, how="left")
    stats: dict[str, Any] = {"enrolments": len(df)}
    already_gone = df["date_unregistration"].notna() & (df["date_unregistration"] < early_days)
    stats["excluded_unregistered_before_cutoff"] = int(already_gone.sum())
    df = df[~already_gone].copy()
    df["label_at_risk"] = df["final_result"].isin(["Fail", "Withdrawn"]).astype(int)

    vle = t["studentVle"]
    vle = vle[vle["date"] < early_days]
    act = vle.merge(t["vle"][["id_site", "activity_type"]], on="id_site", how="left")
    grp = act.groupby(KEY)
    feats = pd.DataFrame({
        "clicks_total": grp["sum_click"].sum(),
        "active_days": grp["date"].nunique(),
        "distinct_resources": grp["id_site"].nunique(),
        "clicks_before_start": act[act["date"] < 0].groupby(KEY)["sum_click"].sum(),
    })
    for w in range(0, (early_days + 6) // 7):
        lo, hi = 7 * w, min(7 * (w + 1), early_days)
        feats[f"clicks_week_{w + 1}"] = act[(act["date"] >= lo) & (act["date"] < hi)].groupby(KEY)["sum_click"].sum()
    top_types = act["activity_type"].value_counts().head(8).index
    by_type = act[act["activity_type"].isin(top_types)].pivot_table(index=KEY, columns="activity_type",
                                                                    values="sum_click", aggfunc="sum")
    by_type.columns = [f"clicks_{c}" for c in by_type.columns]
    feats = feats.join(by_type, how="outer").fillna(0).reset_index()

    ass = t["studentAssessment"].merge(t["assessments"], on="id_assessment", how="left")
    early = ass[(ass["date"] < early_days) & (ass["date_submitted"] < early_days)]
    due = t["assessments"][t["assessments"]["date"] < early_days].groupby(["code_module", "code_presentation"]).size()
    ag = early.groupby(KEY).agg(early_assessments_submitted=("id_assessment", "nunique"),
                                early_score_mean=("score", "mean"))
    delay = early.assign(delay=early["date_submitted"] - early["date"]).groupby(KEY)["delay"].mean()
    ag["early_submit_delay"] = delay
    ag = ag.reset_index()

    df = df.merge(feats, on=KEY, how="left").merge(ag, on=KEY, how="left")
    df["early_assessments_due"] = df.set_index(["code_module", "code_presentation"]).index.map(due).fillna(0).values
    df["missed_early_assessments"] = (df["early_assessments_due"] - df["early_assessments_submitted"].fillna(0)).clip(0)
    df["registered_days_before_start"] = -df["date_registration"]
    df["no_activity"] = (df["clicks_total"].fillna(0) == 0).astype(int)
    num = [c for c in df.columns if c.startswith("clicks_")] + [
        "active_days", "distinct_resources", "early_assessments_submitted", "early_score_mean", "early_submit_delay",
        "early_assessments_due", "missed_early_assessments", "registered_days_before_start", "num_of_prev_attempts",
        "studied_credits", "no_activity"]
    stats["features"] = num
    stats["students_modelled"] = len(df)
    stats["at_risk_share"] = float(df["label_at_risk"].mean())
    return df, stats


def _impute(X: pd.DataFrame) -> pd.DataFrame:
    X = X.copy()
    X["early_score_missing"] = X["early_score_mean"].isna().astype(int)
    X["early_score_mean"] = X["early_score_mean"].fillna(0)
    X["early_submit_delay"] = X["early_submit_delay"].fillna(0)
    return X.fillna(0)


def _metrics(y: np.ndarray, p: np.ndarray, thr: float) -> dict[str, float]:
    pred = (p >= thr).astype(int)
    return {"roc_auc": float(roc_auc_score(y, p)), "pr_auc": float(average_precision_score(y, p)),
            "brier": float(brier_score_loss(y, p)), "accuracy": float(accuracy_score(y, pred)),
            "precision": float(precision_score(y, pred, zero_division=0)),
            "recall": float(recall_score(y, pred, zero_division=0)), "f1": float(f1_score(y, pred, zero_division=0)),
            "threshold": float(thr), "n": int(len(y)), "positive_rate": float(y.mean())}


def _best_threshold(y: np.ndarray, p: np.ndarray) -> float:
    grid = np.unique(np.quantile(p, np.linspace(0.05, 0.95, 91)))
    return float(max(grid, key=lambda t: f1_score(y, (p >= t).astype(int), zero_division=0)))


def _bootstrap_auc(y: np.ndarray, p: np.ndarray, n: int, seed: int) -> list[float]:
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        idx = rng.integers(0, len(y), len(y))
        if y[idx].min() != y[idx].max():
            vals.append(roc_auc_score(y[idx], p[idx]))
    return [float(np.quantile(vals, 0.025)), float(np.quantile(vals, 0.975))]


def run_analytics(settings: Settings) -> dict[str, Any]:
    cfg = settings.analytics
    tables = src.load_tables(settings.p.raw_dir)
    df, stats = build_features(tables, cfg.early_days)
    feature_cols = stats["features"]
    test_mask = df["code_presentation"].isin(cfg.test_presentations)
    val_mask = df["code_presentation"].isin(cfg.val_presentations)
    train_mask = ~(test_mask | val_mask)
    X = _impute(df[feature_cols])
    cols = list(X.columns)
    y = df["label_at_risk"].to_numpy()
    seed = settings.seed

    candidates: dict[str, list[tuple[dict[str, Any], Any]]] = {
        "logistic_regression": [({"C": c}, lambda c=c: make_pipeline(StandardScaler(), LogisticRegression(
            C=c, max_iter=2000))) for c in (0.01, 0.1, 1.0)],
        "gradient_boosting": [({"learning_rate": lr, "max_leaf_nodes": ml}, lambda lr=lr, ml=ml:
                               HistGradientBoostingClassifier(learning_rate=lr, max_leaf_nodes=ml, max_iter=300,
                                                              early_stopping=False, random_state=seed))
                              for lr in (0.05, 0.1) for ml in (15, 31)],
    }
    results: dict[str, Any] = {}
    p_major = np.full(int(val_mask.sum()), y[train_mask].mean())
    results["majority_baseline"] = {"val": {"roc_auc": 0.5, "pr_auc": float(y[val_mask].mean()),
                                            "brier": float(brier_score_loss(y[val_mask], p_major))}}
    best: tuple[float, str, dict[str, Any], Any] = (-1.0, "", {}, None)
    for name, grid in candidates.items():
        rows = []
        for params, make in grid:
            model = make().fit(X[train_mask], y[train_mask])
            p = model.predict_proba(X[val_mask])[:, 1]
            auc = float(roc_auc_score(y[val_mask], p))
            rows.append({"params": params, "val_roc_auc": auc})
            log.info("  OULAD %-20s %-40s val AUC=%.4f", name, params, auc)
            if auc > best[0]:
                best = (auc, name, params, make)
        results[name] = {"grid": rows}
    _, best_name, best_params, best_make = best

    # Threshold on validation with a model fitted on train only, then refit on train+val and test once.
    m_train = best_make().fit(X[train_mask], y[train_mask])
    p_val = m_train.predict_proba(X[val_mask])[:, 1]
    thr = _best_threshold(y[val_mask], p_val)
    fit_mask = train_mask | val_mask
    final = best_make().fit(X[fit_mask], y[fit_mask])
    p_test = final.predict_proba(X[test_mask])[:, 1]
    test = _metrics(y[test_mask], p_test, thr)
    test["roc_auc_ci95"] = _bootstrap_auc(y[test_mask], p_test, 500, seed)
    for name in candidates:
        params = max(results[name]["grid"], key=lambda r: r["val_roc_auc"])["params"]
        make = next(mk for pr, mk in candidates[name] if pr == params)
        mdl = make().fit(X[fit_mask], y[fit_mask])
        results[name]["best_params"] = params
        results[name]["test"] = _metrics(y[test_mask], mdl.predict_proba(X[test_mask])[:, 1], thr)
    results["majority_baseline"]["test"] = {"roc_auc": 0.5, "pr_auc": float(y[test_mask].mean())}

    # Permutation importance on the test split (top 12).
    from sklearn.inspection import permutation_importance

    imp = permutation_importance(final, X[test_mask], y[test_mask], scoring="roc_auc", n_repeats=5,
                                 random_state=seed, n_jobs=1)
    importance = sorted(({"feature": c, "auc_drop": float(m)} for c, m in zip(cols, imp.importances_mean,
                                                                              strict=True)),
                        key=lambda r: -r["auc_drop"])[:12]

    # Fairness audit (demographics used only here).
    test_df = df[test_mask].assign(p=p_test, pred=(p_test >= thr).astype(int))
    audit = {}
    for g in ("gender", "age_band", "disability", "imd_band"):
        rows = []
        for val, part in test_df.groupby(g, dropna=False):
            if len(part) < 100:
                continue
            pos = part["label_at_risk"] == 1
            rows.append({"group": str(val), "n": len(part), "at_risk_rate": float(pos.mean()),
                         "flagged_rate": float(part["pred"].mean()),
                         "recall": float(part.loc[pos, "pred"].mean()) if pos.any() else None,
                         "false_positive_rate": float(part.loc[~pos, "pred"].mean()) if (~pos).any() else None})
        audit[g] = rows

    # Descriptive insight: outcome by early activity quartile (all presentations).
    q = pd.qcut(df["clicks_total"].fillna(0).rank(method="first"), 4, labels=["Q1 (lowest)", "Q2", "Q3", "Q4 (highest)"])
    by_q = df.groupby(q, observed=True).agg(students=("label_at_risk", "size"),
                                            at_risk_rate=("label_at_risk", "mean"),
                                            median_clicks=("clicks_total", "median")).reset_index(names="quartile")
    by_assess = df.assign(submitted=df["early_assessments_submitted"].fillna(0).clip(upper=2).astype(int)).groupby(
        "submitted").agg(students=("label_at_risk", "size"), at_risk_rate=("label_at_risk", "mean")).reset_index()

    out_dir = settings.p.models_dir / "analytics"
    out_dir.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": final, "features": cols, "threshold": thr, "early_days": cfg.early_days},
                out_dir / "oulad_risk.joblib", compress=3)

    report = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "question": f"Predict Fail/Withdrawn from the first {cfg.early_days} days of activity",
        "dataset": {"source": "OULAD", "license": src.LICENSE, "modules": int(df["code_module"].nunique()),
                    "presentations": sorted(df["code_presentation"].unique().tolist()), **stats,
                    "split": {"train": int(train_mask.sum()), "val": int(val_mask.sum()), "test": int(test_mask.sum()),
                              "val_presentations": cfg.val_presentations,
                              "test_presentations": cfg.test_presentations}},
        "excluded_features": DEMOGRAPHICS,
        "selected": {"model": best_name, "params": best_params, "rule": "highest validation ROC-AUC",
                     "threshold_rule": "max F1 on validation (model fitted on train only)"},
        "test": test,
        "models": results,
        "permutation_importance_test": importance,
        "fairness_audit_test": audit,
        "insights": {"at_risk_by_activity_quartile": by_q.to_dict(orient="records"),
                     "at_risk_by_early_assessments_submitted": by_assess.to_dict(orient="records")},
        "limitations": "Seven modules of one UK distance-learning university (2013-2014). Correlational evidence; "
                       "not applied to individual app users.",
    }
    rd = settings.p.reports_dir
    (rd / "oulad_analytics.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    (rd / "oulad_analytics.md").write_text(_markdown(report), encoding="utf-8")
    log.info("OULAD analytics: %s test AUC=%.4f", best_name, test["roc_auc"])
    return report


def _markdown(r: dict[str, Any]) -> str:
    t = r["test"]
    lines = ["# OULAD learning analytics hesabatı", "", f"Sual: {r['question']}.", "",
             f"Tələbə (modelləşdirilən): {r['dataset']['students_modelled']:,} · risk payı "
             f"{r['dataset']['at_risk_share']:.1%} · split {r['dataset']['split']}", "",
             f"Demoqrafik sahələr feature kimi istifadə edilmir: {', '.join(r['excluded_features'])}.", "",
             f"Seçilən model: **{r['selected']['model']}** {r['selected']['params']}", "",
             "| Model | test ROC-AUC | PR-AUC | F1 | Recall | Precision |", "|---|---|---|---|---|---|"]
    for name in ("logistic_regression", "gradient_boosting"):
        m = r["models"][name]["test"]
        lines.append(f"| {name} | {m['roc_auc']:.4f} | {m['pr_auc']:.4f} | {m['f1']:.4f} | {m['recall']:.4f} | "
                     f"{m['precision']:.4f} |")
    lines.append(f"| majority baseline | 0.5000 | {r['models']['majority_baseline']['test']['pr_auc']:.4f} | — | — | — |")
    lines += ["", f"Seçilən modelin test ROC-AUC 95% CI: {t['roc_auc_ci95']}", "", "## Ən vacib feature-lər (test, "
              "permutation)", "", "| Feature | AUC azalması |", "|---|---|",
              *[f"| {x['feature']} | {x['auc_drop']:.4f} |" for x in r["permutation_importance_test"]], "",
              "## Aktivlik kvartilinə görə risk", "", "| Kvartil | Tələbə | Risk payı | Median klik |", "|---|---|---|---|",
              *[f"| {x['quartile']} | {x['students']:,} | {x['at_risk_rate']:.1%} | {x['median_clicks']:.0f} |"
                for x in r["insights"]["at_risk_by_activity_quartile"]], "", "## Ədalət auditi (test)", ""]
    for g, rows in r["fairness_audit_test"].items():
        lines += [f"**{g}**", "", "| Qrup | n | Risk payı | İşarələnən | Recall | FPR |", "|---|---|---|---|---|---|",
                  *[f"| {x['group']} | {x['n']} | {x['at_risk_rate']:.1%} | {x['flagged_rate']:.1%} | "
                    f"{(x['recall'] or 0):.1%} | {(x['false_positive_rate'] or 0):.1%} |" for x in rows], ""]
    lines += [f"Məhdudiyyət: {r['limitations']}", ""]
    return "\n".join(lines)
