"""Checks on the real MOOCCubeX / catalogue data and the artifacts produced by the pipeline."""

from __future__ import annotations

import json

import numpy as np
import pytest

from recsys.evaluation.protocol import build_warm_task, compute_scores, primary_value
from recsys.models.registry import create

pytestmark = pytest.mark.real_data


def test_processed_data_matches_manifest(processed, settings):
    m = processed.manifest
    df = processed.interactions
    assert processed.n_users == m["n_users"] and len(df) == m["n_interactions"]
    assert (df["rating"] == 1.0).all()                      # implicit enrolments, never "ratings"
    assert not df.duplicated(["user_id", "item_id"]).any()
    cfg = settings.dataset
    assert df.groupby("user_id").size().min() >= cfg.min_user_courses
    assert df.groupby("item_id").size().min() >= cfg.min_item_users


def test_primary_split_is_temporal_and_disjoint(processed):
    df = processed.interactions
    tr, va, te = (df[df.split == s] for s in ("train", "val", "test"))
    assert tr.ts.max() <= va.ts.min() and va.ts.max() <= te.ts.min()
    assert processed.manifest["leakage_checks"]["primary"]["temporal_order_ok"]
    assert processed.manifest["leakage_checks"]["secondary"]["temporal_order_ok"]


def test_report_contains_real_metrics(settings):
    report = json.loads((settings.p.reports_dir / "model_comparison.json").read_text(encoding="utf-8"))
    assert not report["quick_mode"], "report was produced by a quick (smoke-test) run"
    assert report["protocol"]["feedback"] == "implicit"
    metric = report["protocol"]["primary_metric"]
    assert report["selection"]["selected"] in report["models"]
    for name, entry in report["models"].items():
        if "skipped" in entry:
            continue
        for part in ("val", "test", "secondary_test"):
            value = entry[part]["metrics"][metric]
            assert 0.0 <= value <= 1.0, (name, part, value)


def test_reported_test_metric_is_reproducible(processed, settings):
    """Refit two deterministic models with their reported best params and recompute the test metric."""
    report = json.loads((settings.p.reports_dir / "model_comparison.json").read_text(encoding="utf-8"))
    metric = report["protocol"]["primary_metric"]
    thr = report["protocol"]["relevance_threshold"]
    task = build_warm_task(processed, ("train", "val"), "test", thr)
    X = processed.matrix(("train", "val"))
    T = processed.matrix(("train", "val"), value="ts")
    for name in ("popularity", "ease"):
        if name not in report["models"] or "skipped" in report["models"][name]:
            continue
        params = report["models"][name]["best_params"]
        model = create(name, seed=report["seed"], **params).fit(X, None, T)
        value = primary_value(compute_scores(model, task), task, metric)
        assert value == pytest.approx(report["models"][name]["test"]["metrics"][metric], abs=1e-6), name


def test_engine_self_check(engine):
    result = engine.self_check(n_users=30)
    assert result["ok"], result["problems"]


def test_recommendations_for_real_students_are_valid(engine):
    rng = np.random.default_rng(0)
    for uid in rng.choice(engine.dataset_user_ids(), 25, replace=False):
        hist = engine.dataset_history(int(uid))
        recs = engine.recommend(hist, k=20, dataset_user_id=int(uid))
        ids = [r.item_id for r in recs]
        assert len(ids) == 20 and len(set(ids)) == 20
        assert not set(ids) & {i for i, _ in hist}
        assert all(np.isfinite(r.score) for r in recs)


def test_catalogue_provenance_and_no_invented_fields(settings):
    from recsys.data.catalog import load_catalog

    cat = load_catalog(settings.p.catalog_dir)
    assert not cat["resource_id"].duplicated().any()
    assert cat["provenance"].map(lambda p: bool(p.get("source")) and bool(p.get("imported_at"))).all()
    ocw = cat[cat["resource_type"] == "ocw_course"]
    assert (ocw["license"].str.contains("CC BY-NC-SA")).all()
    books = cat[cat["resource_type"] == "book"]
    assert "rating" not in books.columns                    # no invented rating column; real OL ratings stay in extra
    assert cat[cat["resource_type"] == "university_course"].empty or \
        (settings.p.raw_dir / "university" / "current.json").exists()


def test_dataset_report_counts_match_catalogue(settings):
    from recsys.data.catalog import load_catalog

    report = json.loads((settings.p.reports_dir / "dataset_report.json").read_text(encoding="utf-8"))
    cat = load_catalog(settings.p.catalog_dir)
    assert report["n_resources"] == len(cat)
    assert report["by_type"] == cat["resource_type"].value_counts().to_dict()


def test_oulad_report_uses_held_out_presentation(settings):
    path = settings.p.reports_dir / "oulad_analytics.json"
    if not path.exists():
        pytest.skip("run `uv run recsys analytics`")
    r = json.loads(path.read_text(encoding="utf-8"))
    split = r["dataset"]["split"]
    assert set(split["test_presentations"]).isdisjoint(split["val_presentations"])
    assert split["test"] > 0 and split["train"] > split["test"]
    assert set(r["excluded_features"]) >= {"gender", "age_band", "imd_band", "disability"}
