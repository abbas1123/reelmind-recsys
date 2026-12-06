"""Unified multi-source catalogue: every recommendable resource in one table with provenance.

``recsys build-catalog`` runs each source's ``build`` on its stored raw snapshot, adds a few
*derived* columns, and writes

    data/processed/catalog/catalog.parquet        all resources (canonical schema + derived columns)
    data/processed/catalog/requirements.parquet   O*NET occupation x skill/knowledge/technology ratings
    data/processed/catalog/prerequisites.parquet  MOOCCubeX course -> course prerequisite evidence
    artifacts/reports/dataset_report.{json,md}    counts, missing values, duplicates, filters, limitations

Derived columns (and only these) are computed by the project and labelled as such:

* ``technologies`` — O*NET technology names whose keyword rule (``TECH_PATTERNS``) matches the
  resource's title/subjects/description. A keyword match says the text *mentions* the technology.
* ``popularity`` for MOOCCubeX courses — number of enrolments in the processed behavioural subset.
* ``text`` — the document embedded for semantic matching (title, subjects, description, ...).
"""

from __future__ import annotations

import json
import logging
import re
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from recsys.config import Settings
from recsys.data.sources import mit_ocw, mooccubex, onet, openalex, openlibrary, university
from recsys.data.sources.base import RESOURCE_TYPES, read_fetch_manifest

log = logging.getLogger(__name__)

SOURCES = ("mooccubex", "mit_ocw", "openlibrary", "openalex", "onet", "university")
SOURCE_LABEL = {
    "mooccubex": "MOOCCubeX (XuetangX, THU-KEG)", "mit_ocw": "MIT OpenCourseWare", "openlibrary": "Open Library",
    "openalex": "OpenAlex", "onet": "O*NET 31.0 (USDOL/ETA)", "university": "University elective catalogue",
    "oulad": "OULAD (Open University)",
}
LIMITATIONS = {
    "mooccubex": "Chinese-language MOOCs from XuetangX (2015-2020). Enrolment is implicit feedback: it shows "
                 "interest, not satisfaction or completion. Only ~15% of courses carry human discipline labels; "
                 "the rest are derived from linked concepts. No public course URLs are provided.",
    "mit_ocw": "Course materials of MIT, not electives of the student's university. The API gives no syllabus "
               "text, reading lists or structured prerequisites; prerequisites appear only when the description "
               "states them.",
    "openlibrary": "Subject-driven subset (most editions per subject). Descriptions exist for part of the works. "
                   "Popularity = number of editions, which favours older classics.",
    "openalex": "Most-cited papers per subfield (all-time and recent). Citation counts favour older papers; "
                "abstracts are publisher-provided and missing for some works.",
    "onet": "Describes the U.S. labour market (job titles, skills, technologies). Importance ratings come from "
            "U.S. incumbents/analysts and may differ in other countries.",
    "university": "No official catalogue is bundled. Electives appear only after an institution imports its file.",
}

#: O*NET technology name -> keyword rule (case-insensitive, latin-letter boundaries so it also works in Chinese text).
TECH_PATTERNS: dict[str, str] = {
    "Python": r"python", "Oracle Java": r"java(?!\s*script|nese)", "JavaScript": r"javascript|\bjs\b",
    "C++": r"c\+\+", "C#": r"c#", "C": r"(?<![a-z+#])c (?:programming|language)|c语言|c程序",
    "R": r"\br (?:programming|language)|\bin r\b|r语言", "The MathWorks MATLAB": r"matlab",
    "Structured query language SQL": r"\bsql\b", "MySQL": r"mysql", "PostgreSQL": r"postgres",
    "NoSQL": r"nosql", "MongoDB": r"mongodb", "Linux": r"linux", "UNIX": r"\bunix\b", "Git": r"\bgit\b(?!\.io)",
    # Ambiguous words (spark, swift, excel, Dockery, github.com links) need context to count as the technology.
    "GitHub": r"github(?!\.com/)", "Docker": r"docker(?![a-z])", "Kubernetes": r"kubernetes",
    "Apache Hadoop": r"hadoop",
    "Apache Spark": r"apache spark|pyspark|spark ?(?:sql|streaming|mllib|rdd)|\bspark\b(?=\s*(?:and|with|,|、|等|\)))",
    "Amazon Web Services AWS software": r"\baws\b|amazon web services",
    "Microsoft Azure software": r"\bazure\b", "Hypertext markup language HTML": r"\bhtml",
    "Cascading style sheets CSS": r"\bcss\b", "PHP": r"\bphp\b", "Node.js": r"node\.?js", "React": r"(?<!to )\breact\b(?!\s+(?:to|against)\b)",
    "Ruby": r"\bruby\b", "Go": r"\bgolang\b|\bgo programming", "Swift": r"swift ?(?:programming|language|ui|编程)|\bswift\b(?=[^.]{0,40}\b(?:ios|xcode|objective-c)\b)",
    "Scala": r"\bscala\b", "Tableau": r"tableau(?!x)", "Microsoft Power BI": r"power ?bi", "SAS": r"\bsas\b",
    "IBM SPSS Statistics": r"spss", "StataCorp Stata": r"\bstata\b", "Microsoft Excel": r"\bexcel\b(?!\s+(?:at|in)\b)|电子表格",
    "Jupyter Notebook": r"jupyter", "Autodesk AutoCAD": r"autocad", "Dassault Systemes SolidWorks": r"solidworks",
    "Perl": r"\bperl\b", "Bash": r"\bbash\b", "Shell script": r"shell script",
}
_TECH_RE = {name: re.compile(rf"(?<![A-Za-z]){pat}" if not pat.startswith(r"\b") else pat, re.IGNORECASE)
            for name, pat in TECH_PATTERNS.items()}


def detect_technologies(text: str) -> list[str]:
    return [name for name, rx in _TECH_RE.items() if rx.search(text)]


def resource_text(row: pd.Series, max_chars: int = 1500) -> str:
    """Document embedded for semantic matching; the most informative fields come first."""
    extra = row["extra"] if isinstance(row["extra"], dict) else {}
    parts = [str(row["title"])]
    if row["subjects"]:
        parts.append("Topics: " + ", ".join(map(str, row["subjects"][:12])))
    if row["description"]:
        parts.append(str(row["description"]))
    t = row["resource_type"]
    if t == "mooc_course":
        if extra.get("concepts"):
            parts.append("Concepts: " + ", ".join(extra["concepts"][:20]))
        if extra.get("chapters"):
            parts.append("Chapters: " + "; ".join(extra["chapters"][:10]))
    elif t == "career":
        if extra.get("core_tasks"):
            parts.append("Tasks: " + " ".join(extra["core_tasks"][:4]))
        if extra.get("technologies"):
            parts.append("Technologies: " + ", ".join(extra["technologies"][:12]))
    elif t == "technology":
        parts.append("Technology used by occupations such as: " + ", ".join(extra.get("example_occupations", [])[:8]))
    elif t == "university_course" and extra.get("learning_outcomes"):
        parts.append("Learning outcomes: " + "; ".join(extra["learning_outcomes"]))
    return ". ".join(p for p in parts if p)[:max_chars]


def _mooc_popularity(settings: Settings) -> dict[str, float]:
    path = settings.p.processed_dir / "interactions.parquet"
    items = settings.p.processed_dir / "items.parquet"
    if not path.exists() or not items.exists():
        log.warning("No processed MOOCCubeX interactions yet; MOOC popularity left empty (run preprocess first)")
        return {}
    counts = pd.read_parquet(path, columns=["item_id"])["item_id"].value_counts()
    ids = pd.read_parquet(items, columns=["item_id", "external_ids"])
    rid = {int(i): json.loads(e)["resource_id"] for i, e in zip(ids["item_id"], ids["external_ids"], strict=True)}
    return {rid[int(i)]: float(n) for i, n in counts.items() if int(i) in rid}


def build_catalog(settings: Settings, sources: tuple[str, ...] = SOURCES) -> dict[str, Any]:
    raw, out_dir = settings.p.raw_dir, settings.p.catalog_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    sc = settings.sources
    frames: list[pd.DataFrame] = []
    source_info: dict[str, Any] = {}
    requirements = None

    builders = {
        "mooccubex": lambda: mooccubex.build_catalog(raw, max_concepts=settings.dataset.max_concepts_per_item),
        "mit_ocw": lambda: mit_ocw.build(raw),
        "openlibrary": lambda: openlibrary.build(raw),
        "openalex": lambda: openalex.build(raw),
        "university": lambda: university.build(raw),
    }
    for name in sources:
        try:
            if name == "onet":
                df, requirements = onet.build(raw, min_occupations=sc.onet_min_occupations)
            else:
                df = builders[name]()
        except FileNotFoundError as exc:
            log.warning("Source %s skipped: %s", name, exc)
            source_info[name] = {"status": "missing", "detail": str(exc)}
            continue
        source_info[name] = {"status": "ok" if len(df) else "empty", "rows": len(df),
                             "fetch_manifest": read_fetch_manifest(raw / name), **dict(df.attrs)}
        if len(df):
            frames.append(df)
    if not frames:
        raise RuntimeError("No catalogue source could be built. Run `uv run recsys download` first.")

    cat = pd.concat(frames, ignore_index=True)
    n_before = len(cat)
    dup_mask = cat.duplicated("resource_id", keep="first")
    cat = cat[~dup_mask].reset_index(drop=True)

    pop = _mooc_popularity(settings)
    if pop:
        is_mooc = cat["resource_type"].eq("mooc_course")
        cat.loc[is_mooc, "popularity"] = cat.loc[is_mooc, "resource_id"].map(pop).astype(float)

    search_text = (cat["title"].astype(str) + " " + cat["subjects"].map(lambda s: " ".join(map(str, s))) + " "
                   + cat["description"].astype(str))
    cat["technologies"] = [[] if t == "technology" else detect_technologies(x)
                           for t, x in zip(cat["resource_type"], search_text, strict=True)]
    cat["text"] = cat.apply(resource_text, axis=1)

    # Prerequisite evidence between MOOCCubeX courses.
    mooc_ids = set(cat.loc[cat["source"].eq("mooccubex"), "source_id"])
    edges = pd.DataFrame(columns=["from_course", "to_course", "support", "reverse_support"])
    if mooc_ids:
        edges = mooccubex.prerequisite_course_edges(raw, mooc_ids, sc.prerequisite_max_concept_courses,
                                                    sc.prerequisite_min_support)
    edges.to_parquet(out_dir / "prerequisites.parquet", index=False)
    if requirements is not None:
        requirements.to_parquet(out_dir / "requirements.parquet", index=False)

    stored = cat.assign(extra=cat["extra"].map(lambda d: json.dumps(d, ensure_ascii=False, default=str)),
                        provenance=cat["provenance"].map(lambda d: json.dumps(d, ensure_ascii=False)),
                        year=cat["year"].astype("Int64"))
    stored.to_parquet(out_dir / "catalog.parquet", index=False)

    report = dataset_report(cat, source_info, n_before - len(cat), edges, requirements, settings)
    log.info("Catalogue written: %d resources %s", len(cat), cat["resource_type"].value_counts().to_dict())
    return report


def load_catalog(catalog_dir: Path) -> pd.DataFrame:
    path = catalog_dir / "catalog.parquet"
    if not path.exists():
        raise FileNotFoundError(f"{path} missing. Run `uv run recsys build-catalog`.")
    df = pd.read_parquet(path)
    for col in ("subjects", "departments", "formats", "authors", "technologies"):
        df[col] = df[col].map(lambda v: list(v) if v is not None else [])
    df["extra"] = df["extra"].map(json.loads)
    df["provenance"] = df["provenance"].map(json.loads)
    return df


# ------------------------------------------------------------------ reporting
def _missing(series: pd.Series) -> int:
    def empty(v: Any) -> bool:
        if v is None:
            return True
        if isinstance(v, float) and np.isnan(v):
            return True
        if isinstance(v, str | list | tuple | dict | np.ndarray):
            return len(v) == 0
        return bool(pd.isna(v)) if not isinstance(v, bool) else False
    return int(series.map(empty).sum())


def dataset_report(cat: pd.DataFrame, source_info: dict[str, Any], duplicates: int, edges: pd.DataFrame,
                   requirements: pd.DataFrame | None, settings: Settings) -> dict[str, Any]:
    fields = ["description", "language", "subjects", "departments", "level", "formats", "authors", "year", "url",
              "license", "popularity", "technologies"]
    per_source: dict[str, Any] = {}
    for (src, rtype), g in cat.groupby(["source", "resource_type"]):
        entry = per_source.setdefault(src, {"label": SOURCE_LABEL.get(src, src), "types": {},
                                            "limitations": LIMITATIONS.get(src), "license": g["license"].iloc[0]})
        entry["types"][rtype] = {
            "rows": len(g),
            "missing": {f: _missing(g[f]) for f in fields},
            "languages": g["language"].fillna("unknown").value_counts().head(6).to_dict(),
            "departments": pd.Series([d for ds in g["departments"] for d in ds]).value_counts().to_dict(),
        }
    for src, info in source_info.items():
        per_source.setdefault(src, {"label": SOURCE_LABEL.get(src, src), "types": {},
                                    "limitations": LIMITATIONS.get(src)})["build"] = info

    eda_path = settings.p.reports_dir / "eda.json"
    behaviour = json.loads(eda_path.read_text(encoding="utf-8")) if eda_path.exists() else None
    analytics_path = settings.p.reports_dir / "oulad_analytics.json"
    oulad = json.loads(analytics_path.read_text(encoding="utf-8")).get("dataset") if analytics_path.exists() else None

    report = {
        "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "n_resources": len(cat),
        "by_type": {t: int(n) for t, n in cat["resource_type"].value_counts().items()},
        "type_labels": RESOURCE_TYPES,
        "duplicates_dropped": duplicates,
        "sources": per_source,
        "derived": {
            "technologies_tagged": int(cat["technologies"].map(len).gt(0).sum()),
            "technology_rule_count": len(TECH_PATTERNS),
            "prerequisite_edges": len(edges),
            "onet_requirements_rows": int(len(requirements)) if requirements is not None else 0,
        },
        "behaviour_subset": {k: behaviour[k] for k in ("n_users", "n_items_rated", "n_interactions", "time_range",
                                                       "adapter_info") if k in behaviour} if behaviour else None,
        "oulad": oulad,
        "university_catalog": university.status(settings.p.raw_dir),
        "identity_policy": "Student identifiers of MOOCCubeX and OULAD are separate namespaces and are never merged. "
                           "App users are local profiles, unrelated to dataset students.",
    }
    rd = settings.p.reports_dir
    rd.mkdir(parents=True, exist_ok=True)
    (rd / "dataset_report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False, default=str),
                                            encoding="utf-8")
    (rd / "dataset_report.md").write_text(dataset_report_markdown(report), encoding="utf-8")
    return report


def dataset_report_markdown(r: dict[str, Any]) -> str:
    lines = ["# Dataset hesabatı", "", "`recsys build-catalog` tərəfindən avtomatik yaradılır. Bütün rəqəmlər real "
             "mənbələrdən hesablanıb; heç bir resurs, reytinq və ya təsvir uydurulmayıb.", "",
             f"Cəmi resurs: **{r['n_resources']:,}** · təkrarlanan (silinən) id: {r['duplicates_dropped']}", "",
             "| Tip | Say |", "|---|---|", *[f"| {t} | {n:,} |" for t, n in r["by_type"].items()], ""]
    for s in r["sources"].values():
        lines += [f"## {s['label']}", ""]
        if s.get("license"):
            lines.append(f"Lisenziya: {s['license']}")
        build = s.get("build", {})
        if build.get("status") and build["status"] != "ok":
            lines.append(f"Status: **{build['status']}** {build.get('detail', '')}")
        lines.append("")
        for t, e in s.get("types", {}).items():
            lines += [f"**{t}** — {e['rows']:,} sətir", "", "| Sahə | Boş |", "|---|---|",
                      *[f"| {f} | {n:,} ({n / max(e['rows'], 1):.0%}) |" for f, n in e["missing"].items()], ""]
        fm = build.get("fetch_manifest") or {}
        rules = {k: v for k, v in fm.items() if k in ("subjects", "per_subject", "sort", "fiction_filter",
                                                     "subfields", "per_slice", "recent_from", "filters", "params",
                                                     "files", "version", "download_url", "url", "base_url")}
        if rules:
            lines += ["Yükləmə/seçim qaydaları:", "", "```json", json.dumps(rules, ensure_ascii=False, indent=1)[:1500],
                      "```", ""]
        if s.get("limitations"):
            lines += [f"Məhdudiyyət: {s['limitations']}", ""]
    if r.get("behaviour_subset"):
        b = r["behaviour_subset"]
        lines += ["## Davranış alt-dəsti (MOOCCubeX)", "", f"Tələbə: {b.get('n_users', 0):,} · kurs: "
                  f"{b.get('n_items_rated', 0):,} · qeydiyyat: {b.get('n_interactions', 0):,}", "",
                  "Filtrləmə addımları: bax `artifacts/reports/eda.md`.", ""]
    if r.get("oulad"):
        lines += ["## OULAD", "", "```json", json.dumps(r["oulad"], indent=1)[:1200], "```", ""]
    d = r["derived"]
    lines += ["## Layihənin hesabladığı sahələr", "",
              f"- `technologies`: {d['technologies_tagged']:,} resursda {d['technology_rule_count']} açar söz "
              "qaydasından biri tapılıb (mətn texnologiyanı *xatırladır*).",
              f"- MOOCCubeX prerequisite kənarları (insan etiketli konsept cütlərindən): {d['prerequisite_edges']:,}",
              f"- O*NET tələblər cədvəli: {d['onet_requirements_rows']:,} sətir", "",
              f"Universitet kataloqu: **{r['university_catalog']['status']}**", "", r["identity_policy"], ""]
    return "\n".join(lines)
