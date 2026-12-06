"""Books from Open Library (https://openlibrary.org).

Why the Search API and not the monthly dumps: the works dump alone is several GB compressed
(see https://openlibrary.org/developers/dumps) and must be streamed and filtered to be usable on a
laptop. For this project a reproducible *subject-driven subset* is enough: for every subject in
``SUBJECTS`` we take the works with the most editions (a real, source-provided popularity signal)
from the Search API, store the raw responses, and optionally fetch each work record for its
description. The subset rules (subjects, page size, fiction filter) are recorded in the fetch
manifest and in the dataset report. A dump-based importer can replace ``download`` without
changing ``build``, because both produce the same raw record shape.

Licence: Open Library metadata is CC0 (public domain dedication).
Nothing is invented: descriptions, ISBNs, years and ratings are kept only when Open Library has them.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import pandas as pd

from recsys.data.sources.base import (
    Provenance,
    catalog_row,
    get_json,
    http_client,
    iter_jsonl,
    read_fetch_manifest,
    write_fetch_manifest,
    write_jsonl,
)

log = logging.getLogger(__name__)

NAME = "openlibrary"
SEARCH_URL = "https://openlibrary.org/search.json"
LICENSE = "CC0 1.0 (Open Library metadata)"
FIELDS = ("key,title,subtitle,author_name,first_publish_year,isbn,subject,language,edition_count,"
          "number_of_pages_median,ratings_average,ratings_count,publisher")

#: Open Library subject -> project departments (rule-based, editable).
SUBJECTS: dict[str, list[str]] = {
    "computer programming": ["Software Engineering", "Computer Science"],
    "computer science": ["Computer Science"],
    "algorithms": ["Computer Science"],
    "data structures (computer science)": ["Computer Science"],
    "artificial intelligence": ["Computer Science", "Data Science"],
    "machine learning": ["Data Science", "Computer Science"],
    "data mining": ["Data Science"],
    "database management": ["Information Systems", "Information Technology"],
    "software engineering": ["Software Engineering"],
    "computer networks": ["Information Technology"],
    "computer security": ["Information Technology"],
    "operating systems (computers)": ["Computer Science", "Information Technology"],
    "python (computer program language)": ["Software Engineering", "Data Science"],
    "java (computer program language)": ["Software Engineering"],
    "javascript (computer program language)": ["Software Engineering"],
    "c (computer program language)": ["Software Engineering", "Computer Science"],
    "web site development": ["Software Engineering", "Information Technology"],
    "management information systems": ["Information Systems", "Business Administration"],
    "information technology": ["Information Technology"],
    "statistics": ["Data Science", "Mathematics"],
    "probabilities": ["Mathematics", "Data Science"],
    "linear algebra": ["Mathematics"],
    "calculus": ["Mathematics"],
    "discrete mathematics": ["Mathematics", "Computer Science"],
    "economics": ["Economics"],
    "microeconomics": ["Economics"],
    "macroeconomics": ["Economics"],
    "econometrics": ["Economics", "Data Science"],
    "management": ["Business Administration"],
    "marketing": ["Business Administration"],
    "entrepreneurship": ["Business Administration"],
    "accounting": ["Business Administration"],
    "finance": ["Economics", "Business Administration"],
    "project management": ["Business Administration", "Information Systems"],
    "electrical engineering": ["Engineering"],
    "mechanical engineering": ["Engineering"],
    "engineering mathematics": ["Engineering", "Mathematics"],
}
#: Works carrying any of these subjects are dropped (popular novels are tagged "Computers" etc.).
FICTION_MARKERS = ("fiction", "novel", "juvenile literature", "comic books", "science fiction", "fantasy")

_LANG = {"eng": "en", "rus": "ru", "tur": "tr", "aze": "az", "ger": "de", "fre": "fr", "spa": "es", "chi": "zh",
         "jpn": "ja", "ita": "it", "por": "pt", "ara": "ar", "per": "fa", "kor": "ko", "pol": "pl"}


def source_dir(raw_dir: Path) -> Path:
    return raw_dir / NAME


def is_fiction(subjects: list[str]) -> bool:
    low = [s.lower() for s in subjects]
    return any(m in s for s in low for m in FICTION_MARKERS)


def download(raw_dir: Path, per_subject: int = 80, descriptions: bool = True, force: bool = False) -> dict[str, Any]:
    d = source_dir(raw_dir)
    search_path, works_path = d / "search.jsonl", d / "works.jsonl"
    with http_client() as client:
        if force or not search_path.exists():
            rows: list[dict[str, Any]] = []
            for subject in SUBJECTS:
                page = get_json(client, SEARCH_URL, {"subject": subject, "sort": "editions", "limit": per_subject,
                                                     "fields": FIELDS}, pause=0.5)
                for doc in page.get("docs", []):
                    rows.append({"query_subject": subject, **doc})
                log.info("Open Library: %-40s %d docs (numFound=%s)", subject, len(page.get("docs", [])),
                         page.get("numFound"))
            write_jsonl(search_path, rows)
        works_done: dict[str, dict[str, Any]] = {}
        if works_path.exists():
            works_done = {w["key"]: w for w in iter_jsonl(works_path)}
        if descriptions:
            keys = sorted({r["key"] for r in iter_jsonl(search_path)
                           if not is_fiction(r.get("subject") or [])} - set(works_done))
            log.info("Open Library: fetching %d work records for descriptions", len(keys))
            with works_path.open("a", encoding="utf-8") as fh:
                import json

                for n, key in enumerate(keys, 1):
                    try:
                        w = get_json(client, f"https://openlibrary.org{key}.json", pause=0.35)
                    except Exception as exc:  # keep going; a missing description stays missing
                        log.warning("work %s: %s", key, exc)
                        continue
                    fh.write(json.dumps({"key": key, "description": w.get("description"),
                                         "subjects": w.get("subjects"), "revision": w.get("revision"),
                                         "last_modified": (w.get("last_modified") or {}).get("value")},
                                        ensure_ascii=False) + "\n")
                    if n % 100 == 0:
                        log.info("  %d / %d work records", n, len(keys))
    info = {"source": NAME, "url": SEARCH_URL, "subjects": list(SUBJECTS), "per_subject": per_subject,
            "sort": "editions", "fiction_filter": list(FICTION_MARKERS), "descriptions": descriptions,
            "license": LICENSE, "search_records": sum(1 for _ in iter_jsonl(search_path)),
            "work_records": sum(1 for _ in iter_jsonl(works_path)) if works_path.exists() else 0}
    write_fetch_manifest(d, info)
    return info


def _description(value: Any) -> str:
    if isinstance(value, dict):
        value = value.get("value")
    return " ".join(str(value).split()) if value else ""


def build(raw_dir: Path) -> pd.DataFrame:
    d = source_dir(raw_dir)
    search_path = d / "search.jsonl"
    if not search_path.exists():
        raise FileNotFoundError(f"{search_path} missing. Run `uv run recsys download --source openlibrary`.")
    manifest = read_fetch_manifest(d)
    version = f"Open Library Search API snapshot {manifest.get('fetched_at', 'unknown')}"
    works = {w["key"]: w for w in iter_jsonl(d / "works.jsonl")} if (d / "works.jsonl").exists() else {}

    merged: dict[str, dict[str, Any]] = {}
    for r in iter_jsonl(search_path):
        key = r["key"]
        if key in merged:
            merged[key]["query_subjects"].add(r["query_subject"])
            continue
        merged[key] = {**r, "query_subjects": {r["query_subject"]}}

    rows = []
    dropped_fiction = 0
    for key, r in merged.items():
        subjects = list(r.get("subject") or [])
        if is_fiction(subjects):
            dropped_fiction += 1
            continue
        work_id = key.rsplit("/", 1)[-1]
        url = f"https://openlibrary.org{key}"
        langs = r.get("language") or []
        language = "en" if "eng" in langs else (_LANG.get(langs[0]) if len(langs) == 1 else None)
        departments = sorted({dep for s in r["query_subjects"] for dep in SUBJECTS.get(s, [])})
        title = str(r.get("title") or "").strip()
        if r.get("subtitle"):
            title = f"{title}: {r['subtitle']}"
        transformations = ["subjects truncated to the first 25", "departments from the query subject (rules)"]
        if key in works and works[key].get("description"):
            transformations.append("description from the work record")
        rows.append(catalog_row(
            resource_id=f"{NAME}:{work_id}",
            resource_type="book",
            source=NAME,
            source_id=work_id,
            title=title,
            description=_description(works.get(key, {}).get("description")),
            language=language,
            subjects=subjects[:25],
            departments=departments or ["Other"],
            formats=["book"],
            authors=list(r.get("author_name") or [])[:6],
            year=int(r["first_publish_year"]) if r.get("first_publish_year") else None,
            url=url,
            license=LICENSE,
            popularity=float(r.get("edition_count") or 0),
            popularity_kind="editions",
            extra={
                "isbn": list(r.get("isbn") or [])[:5],
                "edition_count": r.get("edition_count"),
                "languages": langs,
                "pages_median": r.get("number_of_pages_median"),
                "ratings_average": r.get("ratings_average"),
                "ratings_count": r.get("ratings_count"),
                "publishers": list(r.get("publisher") or [])[:3],
                "query_subjects": sorted(r["query_subjects"]),
            },
            provenance=Provenance(NAME, work_id, url, LICENSE, version, transformations=transformations).as_dict(),
        ))
    df = pd.DataFrame(rows)
    log.info("Open Library catalog: %d books (%d dropped as fiction, %d with description)", len(df), dropped_fiction,
             int((df["description"].str.len() > 0).sum()))
    df.attrs["dropped_fiction"] = dropped_fiction
    return df
