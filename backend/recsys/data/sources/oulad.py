"""Open University Learning Analytics Dataset (Kuzilek, Hlosta & Zdrahal, 2017).

Official page: https://analyse.kmi.open.ac.uk/open_dataset · paper: https://doi.org/10.1038/sdata.2017.171
The official download endpoint did not respond during development, so the identical archive
published by the UCI Machine Learning Repository (dataset 349, same seven CSV tables, CC BY 4.0)
is used as the download mirror. The archive's file list and sizes are recorded in the manifest.

Tables and relations (all keyed by ``code_module`` + ``code_presentation`` = one module run):

    courses (22 runs) ─┬─ assessments ── studentAssessment (id_student, score, date_submitted)
                       ├─ vle (learning materials) ── studentVle (id_student, date, sum_click)
                       ├─ studentInfo (demographics, final_result)
                       └─ studentRegistration (date_registration, date_unregistration)

Limitation (stated in the report and UI): OULAD covers 7 modules of one UK distance-learning
university. It is used for learning-analytics research (engagement -> outcome), not as a course
catalogue and not for collaborative filtering. OULAD student ids are never linked to MOOCCubeX ids.
"""

from __future__ import annotations

import logging
import zipfile
from pathlib import Path
from typing import Any

import pandas as pd

from recsys.data.sources.base import http_client, stream_download, write_fetch_manifest

log = logging.getLogger(__name__)

NAME = "oulad"
OFFICIAL_URL = "https://analyse.kmi.open.ac.uk/open_dataset"
MIRROR_URL = "https://archive.ics.uci.edu/static/public/349/open+university+learning+analytics+dataset.zip"
LICENSE = "CC BY 4.0 (Kuzilek et al., Scientific Data 2017)"
TABLES = ("courses", "assessments", "vle", "studentInfo", "studentRegistration", "studentAssessment", "studentVle")


def source_dir(raw_dir: Path) -> Path:
    return raw_dir / NAME


def download(raw_dir: Path, force: bool = False) -> dict[str, Any]:
    dest = source_dir(raw_dir) / "oulad.zip"
    if force and dest.exists():
        dest.unlink()
    with http_client(timeout=600) as client:
        size = stream_download(client, MIRROR_URL, dest)
    with zipfile.ZipFile(dest) as zf:
        members = {i.filename: i.file_size for i in zf.infolist()}
    missing = [t for t in TABLES if f"{t}.csv" not in members]
    if missing:
        raise ValueError(f"OULAD archive is missing tables: {missing}")
    info = {"source": NAME, "official_page": OFFICIAL_URL, "download_url": MIRROR_URL, "bytes": size,
            "members": members, "license": LICENSE}
    write_fetch_manifest(source_dir(raw_dir), info)
    return info


def load_tables(raw_dir: Path, tables: tuple[str, ...] = TABLES) -> dict[str, pd.DataFrame]:
    path = source_dir(raw_dir) / "oulad.zip"
    if not path.exists():
        raise FileNotFoundError(f"{path} missing. Run `uv run recsys download --source oulad`.")
    out = {}
    with zipfile.ZipFile(path) as zf:
        for t in tables:
            with zf.open(f"{t}.csv") as fh:
                out[t] = pd.read_csv(fh, na_values=["?"], low_memory=False)
    return out
