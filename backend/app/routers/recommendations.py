"""Personalised recommendations, careers, skill gap and roadmap."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from app.db import User
from app.deps import (
    check_department,
    check_resource,
    feedback_map,
    get_rec,
    get_user,
    recs_out,
    resource_out,
    user_feedback,
    user_profile,
)
from app.schemas import RecommendationOut, ResourceType
from recsys.inference.academic import AcademicRecommender
from recsys.inference.roadmap import build_roadmap

router = APIRouter(tags=["recommendations"])

DASHBOARD_SECTIONS: list[tuple[str, str]] = [
    ("university_course", "University electives"),
    ("ocw_course", "Academic courses (MIT OpenCourseWare)"),
    ("mooc_course", "Online courses (MOOCCubeX / XuetangX)"),
    ("technology", "Programming languages & technologies"),
    ("skill", "Skills to develop"),
    ("book", "Books"),
    ("paper", "Academic papers"),
    ("career", "Career paths"),
]


@router.get("/users/{user_id}/recommendations", response_model=list[RecommendationOut])
def recommendations(user: User = Depends(get_user), rec: AcademicRecommender = Depends(get_rec),
                    type: ResourceType | None = None, k: int = Query(12, ge=1, le=50),  # noqa: A002
                    department: str | None = None, language: str | None = None) -> list[RecommendationOut]:
    check_department(rec, department)
    profile, fb = user_profile(user), user_feedback(user)
    if type == "career":
        rows = rec.recommend_careers(profile, fb, k=k, department=department)
    elif type == "technology" and not department and not language:
        rows = rec.recommend_technologies(profile, k=k)
    elif type == "skill" and not department and not language:
        rows = rec.recommend_skills(profile, k=k)
    else:
        rows = rec.recommend(profile, fb, type, k=k, department=department, language=language)
    return recs_out(rec, rows, feedback_map(user))


@router.get("/users/{user_id}/dashboard")
def dashboard(user: User = Depends(get_user), rec: AcademicRecommender = Depends(get_rec),
              k: int = Query(8, ge=1, le=20)) -> dict[str, Any]:
    """One section per resource type; the university section reports when official data is missing."""
    profile, fb, fmap = user_profile(user), user_feedback(user), feedback_map(user)
    sections = []
    for rtype, title in DASHBOARD_SECTIONS:
        available = bool((rec.types == rtype).any())
        if not available:
            sections.append({"type": rtype, "title": title, "status": "awaiting_official_data"
                             if rtype == "university_course" else "unavailable", "items": []})
            continue
        if rtype == "career":
            rows = rec.recommend_careers(profile, fb, k=k)
        elif rtype == "technology":
            rows = rec.recommend_technologies(profile, k=k)
        elif rtype == "skill":
            rows = rec.recommend_skills(profile, k=k)
        else:
            rows = rec.recommend(profile, fb, rtype, k=k)
        sections.append({"type": rtype, "title": title, "status": "ok",
                         "items": [r.model_dump() for r in recs_out(rec, rows, fmap)]})
    return {"user_id": user.id, "sections": sections}


@router.get("/users/{user_id}/skill-gap")
def skill_gap(career: str, user: User = Depends(get_user), rec: AcademicRecommender = Depends(get_rec),
              resources_per_skill: int = Query(3, ge=0, le=8)) -> dict[str, Any]:
    check_resource(rec, career)
    if rec.row(career)["resource_type"] != "career":
        raise HTTPException(status_code=422, detail=f"{career} is not a career resource")
    profile = user_profile(user)
    gap = rec.skill_gap(profile, career)
    if resources_per_skill:
        for g in gap["required"]:
            if not g["have"]:
                g["resources"] = [r.model_dump() for r in recs_out(
                    rec, rec.resources_for_skill(g["name"], profile, k=resources_per_skill))]
                if len([x for x in gap["required"] if "resources" in x]) >= 8:
                    break
    gap["career_resource"] = resource_out(rec, career).model_dump()
    return gap


@router.get("/users/{user_id}/roadmap")
def roadmap(user: User = Depends(get_user), rec: AcademicRecommender = Depends(get_rec), career: str | None = None,
            semesters: int | None = Query(None, ge=1, le=8),
            weekly_hours: float | None = Query(None, ge=1, le=80)) -> dict[str, Any]:
    if career:
        check_resource(rec, career)
    profile = user_profile(user)
    if not career and not any(rec.has(g) for g in profile.career_goals) and not profile.skills_want:
        raise HTTPException(status_code=422, detail="Choose a target career or add skills you want to learn first.")
    plan = build_roadmap(rec, profile, career, semesters, weekly_hours)

    def expand(entry: dict[str, Any] | None) -> dict[str, Any] | None:
        if not entry:
            return None
        return {**entry, "resource": resource_out(rec, entry["resource_id"]).model_dump()}

    for s in plan["semesters"]:
        s["courses"] = [expand(c) for c in s["courses"]]
        s["reading"] = expand(s["reading"])
    plan["later"] = [expand(x) for x in plan["later"]]
    if plan["career"]:
        plan["career_resource"] = resource_out(rec, plan["career"]).model_dump()
    return plan
