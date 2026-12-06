"""Pydantic request/response models of the public API."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

ResourceType = Literal["university_course", "ocw_course", "mooc_course", "book", "paper", "career", "technology",
                       "skill"]
FeedbackStatus = Literal["accepted", "rejected", "completed", "saved"]


class HealthOut(BaseModel):
    status: Literal["ok", "degraded"]
    engine_loaded: bool
    catalog_loaded: bool
    semantic_search: bool
    n_resources: int
    detail: str | None = None


class SkillLevel(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    level: int | None = Field(None, ge=1, le=5)


class ProfileIn(BaseModel):
    """Onboarding step 1 (academic background), step 2 (interests), step 3 (skills), step 4 (career),
    step 5 (learning preferences). Every field is optional so steps can be saved one by one."""

    university: str | None = Field(None, max_length=200)
    faculty: str | None = Field(None, max_length=200)
    department: str | None = Field(None, max_length=200)
    degree_program: str | None = Field(None, max_length=200)
    academic_year: int | None = Field(None, ge=1, le=8)
    semester: int | None = Field(None, ge=1, le=16)
    completed_courses: list[str] = Field(default_factory=list, max_length=100)
    current_courses: list[str] = Field(default_factory=list, max_length=50)
    academic_interests: list[str] = Field(default_factory=list, max_length=50)
    interests: list[str] = Field(default_factory=list, max_length=50)
    skills_have: list[SkillLevel] = Field(default_factory=list, max_length=100)
    skills_want: list[str] = Field(default_factory=list, max_length=50)
    career_goals: list[str] = Field(default_factory=list, max_length=10)
    preferred_formats: list[str] = Field(default_factory=list, max_length=20)
    languages: list[str] = Field(default_factory=list, max_length=10)
    weekly_hours: float | None = Field(None, ge=1, le=80)
    preferred_level: str | None = None

    @field_validator("completed_courses", "current_courses", "academic_interests", "interests", "skills_want",
                     "career_goals", "preferred_formats", "languages")
    @classmethod
    def _clean(cls, v: list[str]) -> list[str]:
        out: list[str] = []
        for x in v:
            x = " ".join(str(x).split())[:200]
            if x and x not in out:
                out.append(x)
        return out


class UserCreate(BaseModel):
    display_name: str = Field(min_length=1, max_length=80)

    @field_validator("display_name")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        v = " ".join(v.split())
        if not v:
            raise ValueError("display_name must not be blank")
        return v


class UserOut(BaseModel):
    id: int
    display_name: str
    onboarding_done: bool
    profile: dict[str, Any]
    created_at: datetime
    n_feedback: int


class ResourceOut(BaseModel):
    resource_id: str
    resource_type: str
    type_label: str
    source: str
    source_label: str
    title: str
    description: str
    language: str | None
    subjects: list[str]
    departments: list[str]
    level: str | None
    formats: list[str]
    authors: list[str]
    year: int | None
    url: str | None
    license: str | None
    popularity: float | None
    popularity_kind: str | None
    technologies: list[str]
    extra: dict[str, Any]
    provenance: dict[str, Any] | None = None
    user_status: str | None = None
    user_rating: float | None = None


class RecommendationOut(BaseModel):
    resource: ResourceOut
    score: float
    reasons: list[str]
    signals: dict[str, Any] = {}
    skill_match: dict[str, Any] | None = None


class FeedbackIn(BaseModel):
    resource_id: str = Field(min_length=3, max_length=300)
    status: FeedbackStatus | None = None
    rating: float | None = Field(None, ge=1, le=5)


class FeedbackOut(BaseModel):
    resource: ResourceOut
    status: str | None
    rating: float | None
    updated_at: datetime


class EventIn(BaseModel):
    kind: Literal["view", "click", "search", "open_link"]
    resource_id: str | None = Field(None, max_length=300)
    query: str | None = Field(None, max_length=300)


class SearchOut(BaseModel):
    mode: str
    results: list[RecommendationOut]
