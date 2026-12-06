"""Official university elective catalogue: import format (CSV / Excel) and validation.

The catalogue is the only source that can make a resource an *elective of the student's
university*. No such data ships with the project. ``template.csv`` contains the header row only;
fake courses are never generated. Until an official file is imported the feature is reported as
"awaiting official data" by the API and the UI.

Import: ``uv run recsys import-catalog path/to/catalog.xlsx`` (or the upload form in the UI).
Imported files are copied to ``data/raw/university/`` with a timestamp, validated, and every row
keeps ``source_reference`` plus the file name and row number as provenance.
"""

from __future__ import annotations

import json
import logging
import shutil
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd

from recsys.data.sources.base import Provenance, catalog_row

log = logging.getLogger(__name__)

NAME = "university"
REQUIRED = ["university_id", "course_code", "course_title"]
COLUMNS = [
    "university_id", "faculty", "department", "degree_program", "course_code", "course_title", "description",
    "credits", "semester", "academic_year", "prerequisites", "learning_outcomes", "skill_tags",
    "subject_categories", "language", "difficulty_level", "instructor", "availability_status", "syllabus_path",
    "source_reference",
]
LIST_COLUMNS = {"prerequisites", "learning_outcomes", "skill_tags", "subject_categories"}
DIFFICULTY = {"introductory", "intermediate", "advanced", "graduate"}
AVAILABILITY = {"available", "full", "not_offered", "unknown"}


def source_dir(raw_dir: Path) -> Path:
    return raw_dir / NAME


def write_template(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(columns=COLUMNS).to_csv(path, index=False)
    return path


def _split_list(value: Any) -> list[str]:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return []
    return [v.strip() for v in str(value).replace("\n", ";").split(";") if v.strip()]


def read_file(path: Path) -> pd.DataFrame:
    if path.suffix.lower() in (".xlsx", ".xls"):
        return pd.read_excel(path, dtype=str)
    return pd.read_csv(path, dtype=str, encoding="utf-8-sig")


def validate(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Normalise columns and report every problem; rows missing required fields are rejected."""
    df = df.rename(columns=lambda c: str(c).strip().lower())
    report: dict[str, Any] = {"input_rows": len(df), "missing_columns": [c for c in COLUMNS if c not in df.columns],
                              "unknown_columns": [c for c in df.columns if c not in COLUMNS], "row_errors": []}
    for c in COLUMNS:
        if c not in df.columns:
            df[c] = None
    df = df[COLUMNS].copy()
    for c in COLUMNS:
        df[c] = df[c].map(lambda v: (v.strip() or None) if isinstance(v, str) else (None if pd.isna(v) else v))
    keep = []
    for i, r in enumerate(df.itertuples(index=False), start=2):  # row 1 is the header
        errors = [f"missing {c}" for c in REQUIRED if not isinstance(getattr(r, c), str) or not getattr(r, c)]
        diff = (r.difficulty_level or "").lower() if isinstance(r.difficulty_level, str) else ""
        if diff and diff not in DIFFICULTY:
            errors.append(f"difficulty_level '{r.difficulty_level}' not in {sorted(DIFFICULTY)}")
        avail = (r.availability_status or "").lower() if isinstance(r.availability_status, str) else ""
        if avail and avail not in AVAILABILITY:
            errors.append(f"availability_status '{r.availability_status}' not in {sorted(AVAILABILITY)}")
        if isinstance(r.credits, str) and r.credits:
            try:
                float(r.credits)
            except ValueError:
                errors.append(f"credits '{r.credits}' is not a number")
        if errors:
            report["row_errors"].append({"row": i, "errors": errors})
        keep.append(not any(e.startswith("missing") for e in errors))
    out = df[keep].copy()
    dup = out.duplicated(["university_id", "course_code"], keep="first")
    report["duplicates_dropped"] = int(dup.sum())
    out = out[~dup].reset_index(drop=True)
    report["accepted_rows"] = len(out)
    return out, report


def import_file(src: Path, raw_dir: Path) -> dict[str, Any]:
    """Validate and store an official catalogue file; returns the validation report."""
    df, report = validate(read_file(src))
    if report["accepted_rows"] == 0:
        raise ValueError(f"No valid rows in {src.name}: {report}")
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    d = source_dir(raw_dir)
    d.mkdir(parents=True, exist_ok=True)
    stored = d / f"{stamp}_{src.name}"
    shutil.copy2(src, stored)
    (d / "current.json").write_text(json.dumps({"file": stored.name, "imported_at": stamp, "report": report},
                                               indent=2), encoding="utf-8")
    log.info("University catalogue imported: %d rows from %s", report["accepted_rows"], src.name)
    return {"file": stored.name, **report}


def status(raw_dir: Path) -> dict[str, Any]:
    current = source_dir(raw_dir) / "current.json"
    if not current.exists():
        return {"status": "awaiting_official_data", "file": None, "accepted_rows": 0}
    info = json.loads(current.read_text(encoding="utf-8"))
    return {"status": "imported", "file": info["file"], "imported_at": info["imported_at"],
            "accepted_rows": info["report"]["accepted_rows"], "report": info["report"]}


def build(raw_dir: Path) -> pd.DataFrame:
    st = status(raw_dir)
    if st["status"] != "imported":
        return pd.DataFrame()
    path = source_dir(raw_dir) / st["file"]
    df, _ = validate(read_file(path))
    rows = []
    for i, r in enumerate(df.itertuples(index=False), start=2):
        sid = f"{r.university_id}:{r.course_code}"
        prereq = _split_list(r.prerequisites)
        level = (r.difficulty_level or "").lower() if isinstance(r.difficulty_level, str) else None
        rows.append(catalog_row(
            resource_id=f"{NAME}:{sid}", resource_type="university_course", source=NAME, source_id=sid,
            title=r.course_title, description=r.description or "",
            language=(r.language or None) if isinstance(r.language, str) else None,
            subjects=_split_list(r.subject_categories) + _split_list(r.skill_tags),
            departments=[r.department] if isinstance(r.department, str) and r.department else ["Other"],
            level=level or None, formats=["university_course"],
            authors=[r.instructor] if isinstance(r.instructor, str) and r.instructor else [],
            url=r.syllabus_path if isinstance(r.syllabus_path, str) else None,
            license="Official university catalogue (imported by the institution)",
            extra={"university_id": r.university_id, "faculty": r.faculty, "degree_program": r.degree_program,
                   "course_code": r.course_code, "credits": float(r.credits) if isinstance(r.credits, str) and r.credits
                   else None, "semester": r.semester, "academic_year": r.academic_year, "prerequisites": prereq,
                   "learning_outcomes": _split_list(r.learning_outcomes), "skill_tags": _split_list(r.skill_tags),
                   "availability_status": r.availability_status, "source_reference": r.source_reference},
            provenance=Provenance(NAME, sid, r.source_reference if isinstance(r.source_reference, str) else None,
                                  "institutional data", st["imported_at"],
                                  transformations=[f"imported from {st['file']} row {i}"]).as_dict(),
        ))
    return pd.DataFrame(rows)
