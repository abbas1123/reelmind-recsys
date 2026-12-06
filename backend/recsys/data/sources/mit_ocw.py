"""MIT OpenCourseWare course metadata via the public MIT Learn API.

Source: https://ocw.mit.edu/ — metadata served by https://api.learn.mit.edu/api/v1/courses/?platform=ocw
(the search backend of MIT Learn / OCW). No key needed. The raw API pages are stored verbatim
(``data/raw/mit_ocw/courses.jsonl``) so the build is reproducible offline.

Licence: OCW content is published under CC BY-NC-SA 4.0. The platform only shows metadata,
links back to the course page and attributes MIT OpenCourseWare. An OCW course is *external
learning material*, never presented as an elective of the student's own university.

Fields the API does not provide (syllabus text, reading lists, explicit prerequisites) are not
invented: ``extra.prerequisites_text`` is filled only when the course description itself contains
an explicit "Prerequisite(s): ..." sentence.
"""

from __future__ import annotations

import html
import logging
import re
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
from recsys.data.sources.taxonomy import mit_departments

log = logging.getLogger(__name__)

NAME = "mit_ocw"
API_URL = "https://api.learn.mit.edu/api/v1/courses/"
LICENSE = "CC BY-NC-SA 4.0 (MIT OpenCourseWare)"

_TAG_RE = re.compile(r"<[^>]+>")
_PREREQ_RE = re.compile(r"(?:Prerequisites?|Prereq(?:uisite)?s?)\s*[:\-]\s*([^.\n]{3,200})", re.IGNORECASE)
_FEATURE_FORMAT = {
    "Lecture Videos": "video", "Video Materials": "video", "Lecture Notes": "lecture_notes",
    "Problem Sets": "exercises", "Problem Sets with Solutions": "exercises", "Exams": "exams",
    "Exams with Solutions": "exams", "Assignments": "exercises", "Projects": "projects",
    "Readings": "readings", "Online Textbook": "book", "Programming Assignments": "programming",
    "Simulations": "interactive", "Interactive Assessments": "interactive", "Lecture Audio": "audio",
}


def source_dir(raw_dir: Path) -> Path:
    return raw_dir / NAME


def download(raw_dir: Path, page_size: int = 100, force: bool = False) -> dict[str, Any]:
    out = source_dir(raw_dir) / "courses.jsonl"
    if out.exists() and not force:
        log.info("MIT OCW snapshot exists (%s); use --force to refresh", out)
        return read_fetch_manifest(source_dir(raw_dir))
    rows: list[dict[str, Any]] = []
    with http_client() as client:
        offset, total = 0, None
        while total is None or offset < total:
            page = get_json(client, API_URL, {"platform": "ocw", "limit": page_size, "offset": offset}, pause=0.3)
            total = int(page["count"])
            rows.extend(page["results"])
            offset += page_size
            log.info("MIT OCW: %d / %d courses", len(rows), total)
    write_jsonl(out, rows)
    info = {"source": NAME, "url": API_URL, "params": {"platform": "ocw", "limit": page_size},
            "api_count": total, "records": len(rows), "license": LICENSE}
    write_fetch_manifest(source_dir(raw_dir), info)
    return info


def clean_html(text: str | None) -> str:
    if not text:
        return ""
    return " ".join(html.unescape(_TAG_RE.sub(" ", text)).split())


def build(raw_dir: Path) -> pd.DataFrame:
    path = source_dir(raw_dir) / "courses.jsonl"
    if not path.exists():
        raise FileNotFoundError(f"{path} missing. Run `uv run recsys download --source mit_ocw`.")
    manifest = read_fetch_manifest(source_dir(raw_dir))
    version = f"MIT Learn API snapshot {manifest.get('fetched_at', 'unknown')}"
    rows = []
    for r in iter_jsonl(path):
        if not r.get("published", True):
            continue
        description = clean_html(r.get("description") or r.get("full_description"))
        runs = r.get("runs") or []
        best = next((x for x in runs if x.get("id") == r.get("best_run_id")), runs[0] if runs else {})
        levels = [lv.get("code") for lv in (best.get("level") or [])]
        level = "graduate" if levels == ["graduate"] else ("undergraduate" if "undergraduate" in levels else None)
        numbers = [n.get("value") for n in ((r.get("course") or {}).get("course_numbers") or [])]
        departments = [d.get("name") for d in (r.get("departments") or []) if d.get("name")]
        topics = sorted({t["name"] for t in (r.get("topics") or [])} | set(r.get("ocw_topics") or []))
        prereq = _PREREQ_RE.search(description)
        year = best.get("year")
        source_id = str(r.get("readable_id") or r["id"])
        rows.append(catalog_row(
            resource_id=f"{NAME}:{source_id}",
            resource_type="ocw_course",
            source=NAME,
            source_id=source_id,
            title=str(r.get("title") or "").strip(),
            description=description,
            language="en",  # OCW course pages are English; the API's `languages` field is empty
            subjects=topics,
            departments=mit_departments(departments, topics),
            level=level,
            formats=sorted({_FEATURE_FORMAT[f] for f in (r.get("course_feature") or []) if f in _FEATURE_FORMAT}),
            authors=[i.get("full_name") for i in (best.get("instructors") or []) if i.get("full_name")],
            year=int(year) if year else None,
            url=r.get("url"),
            license=LICENSE,
            popularity=float(r["views"]) if r.get("views") is not None else float("nan"),
            popularity_kind="views",
            extra={
                "course_numbers": numbers,
                "mit_departments": departments,
                "semester": best.get("semester"),
                "levels": levels,
                "course_features": r.get("course_feature") or [],
                "prerequisites_text": prereq.group(1).strip() if prereq else None,
                "image_url": (r.get("image") or {}).get("url"),
            },
            provenance=Provenance(NAME, source_id, r.get("url"), LICENSE, version,
                                  transformations=["html stripped from description",
                                                   "MIT departments/topics mapped to project departments (rules)",
                                                   "course features mapped to formats"]).as_dict(),
        ))
    df = pd.DataFrame(rows)
    df = df[df["title"].str.len() > 0].drop_duplicates("resource_id").reset_index(drop=True)
    log.info("MIT OCW catalog: %d courses (%d with explicit prerequisite text)", len(df),
             int(df["extra"].map(lambda e: bool(e.get("prerequisites_text"))).sum()))
    return df
