"""Evaluation and data reports (served unchanged from artifacts/reports) and the university catalogue import."""

from __future__ import annotations

import json
import re
import tempfile
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, PlainTextResponse

from app.deps import get_settings_dep
from recsys.config import Settings
from recsys.data.sources import university

router = APIRouter(tags=["reports"])


def _read(settings: Settings, name: str, hint: str) -> dict[str, Any]:
    path = settings.p.reports_dir / name
    if not path.exists():
        raise HTTPException(status_code=404, detail=f"{name} not found. Run `{hint}`.")
    return json.loads(path.read_text(encoding="utf-8"))


@router.get("/model/evaluation")
def evaluation(settings: Settings = Depends(get_settings_dep)) -> dict[str, Any]:
    """The model comparison written by `recsys train`, returned unchanged."""
    return _read(settings, "model_comparison.json", "uv run recsys train")


@router.get("/model/eda")
def eda(settings: Settings = Depends(get_settings_dep)) -> dict[str, Any]:
    return _read(settings, "eda.json", "uv run recsys preprocess")


@router.get("/model/eda/charts/{name}.png", response_class=FileResponse)
def eda_chart(name: str, settings: Settings = Depends(get_settings_dep)) -> FileResponse:
    if not re.fullmatch(r"[a-z0-9_]{1,60}", name):
        raise HTTPException(status_code=404, detail="Unknown chart")
    path = settings.p.reports_dir / "eda" / f"{name}.png"
    if not path.exists():
        raise HTTPException(status_code=404, detail="Unknown chart")
    return FileResponse(path, media_type="image/png")


@router.get("/model/info")
def info(request: Request) -> dict[str, Any]:
    engine = request.app.state.engine
    rec = request.app.state.academic
    return {
        "behaviour_engine": engine.manifest if engine is not None else None,
        "catalog": {"n_resources": len(rec.catalog), "semantic": rec.semantic_available,
                    "embedding_model": request.app.state.settings.embeddings.model_name} if rec is not None else None,
        "academic_weights": request.app.state.settings.academic.model_dump(),
    }


@router.get("/analytics/oulad")
def oulad(settings: Settings = Depends(get_settings_dep)) -> dict[str, Any]:
    return _read(settings, "oulad_analytics.json", "uv run recsys analytics")


@router.get("/datasets/report")
def dataset_report(settings: Settings = Depends(get_settings_dep)) -> dict[str, Any]:
    return _read(settings, "dataset_report.json", "uv run recsys build-catalog")


@router.get("/university/status")
def university_status(settings: Settings = Depends(get_settings_dep)) -> dict[str, Any]:
    return {**university.status(settings.p.raw_dir), "columns": university.COLUMNS, "required": university.REQUIRED}


@router.get("/university/template", response_class=PlainTextResponse)
def university_template() -> PlainTextResponse:
    return PlainTextResponse(",".join(university.COLUMNS) + "\n", media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=university_catalog_template.csv"})


@router.post("/university/import")
async def university_import(request: Request, file: UploadFile = File(...)) -> dict[str, Any]:
    """Validate and import an official catalogue (CSV/XLSX), rebuild the catalogue and reload the recommender."""
    settings: Settings = request.app.state.settings
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in (".csv", ".xlsx", ".xls"):
        raise HTTPException(status_code=422, detail="Upload a .csv or .xlsx file")
    data = await file.read()
    if len(data) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File larger than 20 MB")
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / Path(file.filename or f"catalog{suffix}").name
        path.write_bytes(data)
        try:
            report = university.import_file(path, settings.p.raw_dir)
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
    from recsys.data.catalog import build_catalog
    from recsys.inference.academic import AcademicRecommender, build_catalog_index

    build_catalog(settings)
    build_catalog_index(settings)
    request.app.state.academic = AcademicRecommender.load(settings, request.app.state.engine)
    return report
