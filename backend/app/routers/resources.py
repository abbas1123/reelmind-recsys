"""Catalogue browsing, search, resource details, similar items and prerequisites."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db import User
from app.deps import (
    check_department,
    check_resource,
    feedback_map,
    get_db,
    get_rec,
    recs_out,
    resource_out,
    user_profile,
)
from app.schemas import RecommendationOut, ResourceOut, ResourceType, SearchOut
from recsys.data.sources.taxonomy import DEPARTMENTS
from recsys.inference.academic import AcademicRecommender

router = APIRouter(tags=["catalog"])


def _viewer(db: Session, user_id: int | None) -> User | None:
    return db.get(User, user_id) if user_id else None


@router.get("/meta/options")
def options(rec: AcademicRecommender = Depends(get_rec)) -> dict[str, Any]:
    """Choices for onboarding and filters, all derived from the loaded data."""
    cat = rec.catalog
    langs = cat["language"].fillna("unknown").value_counts()
    present = {d for ds in cat["departments"] for d in ds}
    return {
        "departments": [d for d in DEPARTMENTS if d in present],
        "resource_types": cat["resource_type"].value_counts().to_dict(),
        "languages": {k: int(v) for k, v in langs.items() if k != "unknown" and v >= 5},
        "formats": sorted({f for fs in cat["formats"] for f in fs}),
        "levels": sorted({lv for lv in cat["level"].dropna().unique()}),
        **rec.vocab,
    }


@router.get("/resources", response_model=list[ResourceOut])
def browse(rec: AcademicRecommender = Depends(get_rec), type: ResourceType | None = None,  # noqa: A002
           department: str | None = None, language: str | None = None, sort: Literal["popularity", "year",
                                                                                     "title"] = "popularity",
           offset: int = Query(0, ge=0), limit: int = Query(24, ge=1, le=100)) -> list[ResourceOut]:
    check_department(rec, department)
    cat = rec.catalog
    mask = np.ones(len(cat), dtype=bool)
    if type:
        mask &= rec.types == type
    if department:
        mask &= np.array([department in d for d in cat["departments"]])
    if language:
        mask &= (cat["language"] == language).to_numpy()
    sub = cat[mask]
    if sort == "popularity":
        sub = sub.assign(_p=sub["popularity"].fillna(-1)).sort_values("_p", ascending=False, kind="stable")
    elif sort == "year":
        sub = sub.sort_values("year", ascending=False, na_position="last", kind="stable")
    else:
        sub = sub.sort_values("title", kind="stable")
    return [resource_out(rec, rid) for rid in sub["resource_id"].iloc[offset:offset + limit]]


@router.get("/resource", response_model=ResourceOut)
def resource(id: str, user_id: int | None = None, rec: AcademicRecommender = Depends(get_rec),  # noqa: A002
             db: Session = Depends(get_db)) -> ResourceOut:
    check_resource(rec, id)
    return resource_out(rec, id, detail=True, feedback=feedback_map(_viewer(db, user_id)))


@router.get("/resource/similar", response_model=list[RecommendationOut])
def similar(id: str, k: int = Query(8, ge=1, le=30), type: ResourceType | None = None,  # noqa: A002
            rec: AcademicRecommender = Depends(get_rec)) -> list[RecommendationOut]:
    check_resource(rec, id)
    rows = [{"resource_id": rid, "score": round(s, 4),
             "reasons": ["Semantically similar" if rec.emb is not None else "Similar text"]}
            for rid, s in rec.similar(id, k, type)]
    return recs_out(rec, rows)


@router.get("/resource/prerequisites")
def prerequisites(id: str, rec: AcademicRecommender = Depends(get_rec)) -> dict[str, Any]:  # noqa: A002
    check_resource(rec, id)
    out = rec.prerequisites_for(id)
    for key in ("from_graph", "from_text"):
        out[key] = [{**e, "resource": resource_out(rec, e["resource_id"]).model_dump()} for e in out[key]]
    return out


@router.get("/resource/learning-paths")
def learning_paths(id: str, user_id: int | None = None, k: int = Query(4, ge=1, le=10),  # noqa: A002
                   rec: AcademicRecommender = Depends(get_rec), db: Session = Depends(get_db)) -> dict[str, Any]:
    """For a skill or technology: courses and books that teach it."""
    check_resource(rec, id)
    viewer = _viewer(db, user_id)
    profile = user_profile(viewer) if viewer else None
    from recsys.inference.academic import Profile

    rows = rec.resources_for_skill(rec.row(id)["title"], profile or Profile(), k=k)
    return {"resource_id": id, "items": [r.model_dump() for r in recs_out(rec, rows, feedback_map(viewer))]}


@router.get("/search", response_model=SearchOut)
def search(q: str = Query(..., min_length=1, max_length=200), mode: Literal["keyword", "semantic"] = "keyword",
           type: ResourceType | None = None, department: str | None = None,  # noqa: A002
           language: str | None = None, k: int = Query(30, ge=1, le=100), user_id: int | None = None,
           rec: AcademicRecommender = Depends(get_rec), db: Session = Depends(get_db)) -> SearchOut:
    check_department(rec, department)
    hits = rec.search(q, mode, type, k, department, language)
    label = "Semantic match" if mode == "semantic" else "Keyword match"
    rows = [{"resource_id": rid, "score": round(s, 4), "reasons": [label]} for rid, s in hits]
    return SearchOut(mode=mode, results=recs_out(rec, rows, feedback_map(_viewer(db, user_id))))
