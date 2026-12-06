"""Dependency providers and serializers shared by the routers."""

from __future__ import annotations

import math
from collections.abc import Iterator
from typing import Any

import pandas as pd
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.db import User
from app.schemas import RecommendationOut, ResourceOut, UserOut
from recsys.config import Settings
from recsys.data.catalog import SOURCE_LABEL
from recsys.data.sources.base import RESOURCE_TYPES
from recsys.inference.academic import AcademicRecommender, Feedback, Profile


def get_settings_dep(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session


def get_rec(request: Request) -> AcademicRecommender:
    rec = request.app.state.academic
    if rec is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=request.app.state.engine_error or "Recommender not loaded. Run `uv run recsys pipeline`.",
        )
    return rec


def get_user(user_id: int, db: Session = Depends(get_db)) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=404, detail=f"User {user_id} not found")
    return user


def check_resource(rec: AcademicRecommender, rid: str) -> None:
    if not rec.has(rid):
        raise HTTPException(status_code=404, detail=f"Resource {rid!r} not found")


def check_department(rec: AcademicRecommender, department: str | None) -> None:
    if department is None:
        return
    known = {d for ds in rec.catalog["departments"] for d in ds}
    if department not in known:
        raise HTTPException(status_code=422, detail=f"Unknown department {department!r}. Valid: {sorted(known)}")


# ----------------------------------------------------------------- serializers
def _clean(v: Any) -> Any:
    if isinstance(v, float) and (math.isnan(v) or math.isinf(v)):
        return None
    return v


def _str(v: Any) -> str | None:
    """Optional catalogue string: NaN/None/empty -> None (NaN is truthy, so `v or None` is not enough)."""
    if v is None or (isinstance(v, float) and math.isnan(v)):
        return None
    return str(v) or None


_EXTRA_KEYS_LIST = {"course_numbers", "semester", "levels", "image_url", "fields_zh", "field_source", "n_videos",
                    "n_exercises", "schools", "platform", "isbn", "edition_count", "pages_median", "ratings_average",
                    "ratings_count", "venue", "doi", "open_access", "oa_url", "soc_code", "job_zone", "job_zone_name",
                    "hot_technology", "in_demand", "n_occupations", "element_kind", "course_code", "credits",
                    "availability_status", "university_id", "attribution"}


def resource_out(rec: AcademicRecommender, rid: str, detail: bool = False,
                 feedback: dict[str, tuple[str | None, float | None]] | None = None) -> ResourceOut:
    r = rec.row(rid)
    extra = dict(r["extra"]) if detail else {k: v for k, v in r["extra"].items() if k in _EXTRA_KEYS_LIST}
    desc = _str(r["description"]) or ""
    status_, rating = (feedback or {}).get(rid, (None, None))
    return ResourceOut(
        resource_id=rid, resource_type=r["resource_type"], type_label=RESOURCE_TYPES.get(r["resource_type"], ""),
        source=r["source"], source_label=SOURCE_LABEL.get(r["source"], r["source"]), title=str(r["title"]),
        description=desc if detail else (desc[:400] + ("…" if len(desc) > 400 else "")),
        language=_str(r["language"]), subjects=list(r["subjects"])[:15], departments=list(r["departments"]),
        level=_str(r["level"]), formats=list(r["formats"]), authors=list(r["authors"])[:6],
        year=int(r["year"]) if pd.notna(r["year"]) else None, url=_str(r["url"]), license=_str(r["license"]),
        popularity=_clean(float(r["popularity"])) if pd.notna(r["popularity"]) else None,
        popularity_kind=_str(r["popularity_kind"]), technologies=list(r["technologies"]),
        extra={k: _clean(v) for k, v in extra.items()}, provenance=dict(r["provenance"]) if detail else None,
        user_status=status_, user_rating=rating,
    )


def recs_out(rec: AcademicRecommender, rows: list[dict[str, Any]],
             feedback: dict[str, tuple[str | None, float | None]] | None = None) -> list[RecommendationOut]:
    return [RecommendationOut(resource=resource_out(rec, r["resource_id"], feedback=feedback), score=r["score"],
                              reasons=r.get("reasons", []), signals=r.get("signals", {}),
                              skill_match=r.get("skill_match")) for r in rows if rec.has(r["resource_id"])]


def user_out(user: User) -> UserOut:
    return UserOut(id=user.id, display_name=user.display_name, onboarding_done=user.onboarding_done,
                   profile=user.profile or {}, created_at=user.created_at, n_feedback=len(user.feedback))


def user_profile(user: User) -> Profile:
    return Profile.from_dict(user.profile or {})


def user_feedback(user: User) -> list[Feedback]:
    out: list[Feedback] = []
    for f in user.feedback:
        if f.status:
            out.append(Feedback(f.resource_id, f.status))
        if f.rating is not None:
            out.append(Feedback(f.resource_id, "rated", f.rating))
    return out


def feedback_map(user: User | None) -> dict[str, tuple[str | None, float | None]]:
    return {f.resource_id: (f.status, f.rating) for f in user.feedback} if user else {}
