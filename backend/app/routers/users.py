"""Local profiles, onboarding and feedback."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db import Event, User, UserResource
from app.deps import check_resource, get_db, get_rec, get_user, resource_out, user_out
from app.schemas import EventIn, FeedbackIn, FeedbackOut, ProfileIn, UserCreate, UserOut
from recsys.inference.academic import AcademicRecommender

router = APIRouter(tags=["users"])


@router.get("/users", response_model=list[UserOut])
def list_users(db: Session = Depends(get_db)) -> list[UserOut]:
    return [user_out(u) for u in db.scalars(select(User).order_by(User.id)).all()]


@router.post("/users", response_model=UserOut, status_code=201)
def create_user(body: UserCreate, db: Session = Depends(get_db)) -> UserOut:
    user = User(display_name=body.display_name.strip(), profile={})
    db.add(user)
    db.commit()
    db.refresh(user)
    return user_out(user)


@router.get("/users/{user_id}", response_model=UserOut)
def read_user(user: User = Depends(get_user)) -> UserOut:
    return user_out(user)


@router.delete("/users/{user_id}", status_code=204)
def delete_user(user: User = Depends(get_user), db: Session = Depends(get_db)) -> Response:
    db.delete(user)
    db.commit()
    return Response(status_code=204)


@router.put("/users/{user_id}/profile", response_model=UserOut)
def update_profile(body: ProfileIn, complete: bool = False, user: User = Depends(get_user),
                   db: Session = Depends(get_db), rec: AcademicRecommender = Depends(get_rec)) -> UserOut:
    """Save the onboarding answers. ``complete=true`` marks onboarding as finished."""
    unknown = [g for g in body.career_goals if g.startswith("onet:") and not rec.has(g)]
    if unknown:
        raise HTTPException(status_code=422, detail=f"Unknown career ids: {unknown}")
    user.profile = body.model_dump(mode="json")
    if complete:
        user.onboarding_done = True
    db.commit()
    db.refresh(user)
    return user_out(user)


# ------------------------------------------------------------------ feedback
@router.put("/users/{user_id}/feedback", response_model=FeedbackOut)
def put_feedback(body: FeedbackIn, user: User = Depends(get_user), db: Session = Depends(get_db),
                 rec: AcademicRecommender = Depends(get_rec)) -> FeedbackOut:
    """Accept / reject / complete / save a recommendation and/or rate it (1-5)."""
    check_resource(rec, body.resource_id)
    row = db.get(UserResource, (user.id, body.resource_id))
    if row is None:
        row = UserResource(user_id=user.id, resource_id=body.resource_id)
        db.add(row)
    row.status = body.status
    row.rating = body.rating
    db.add(Event(user_id=user.id, resource_id=body.resource_id, kind=body.status or "rate", value=body.rating))
    try:
        db.commit()
    except IntegrityError:  # concurrent first write for the same pair: retry as update
        db.rollback()
        row = db.get(UserResource, (user.id, body.resource_id))
        row.status, row.rating = body.status, body.rating
        db.commit()
    db.refresh(row)
    return FeedbackOut(resource=resource_out(rec, row.resource_id), status=row.status, rating=row.rating,
                       updated_at=row.updated_at)


@router.delete("/users/{user_id}/feedback", status_code=204)
def delete_feedback(resource_id: str, user: User = Depends(get_user), db: Session = Depends(get_db)) -> Response:
    row = db.get(UserResource, (user.id, resource_id))
    if row is not None:
        db.delete(row)
        db.add(Event(user_id=user.id, resource_id=resource_id, kind="clear"))
        db.commit()
    return Response(status_code=204)


@router.get("/users/{user_id}/feedback", response_model=list[FeedbackOut])
def list_feedback(user: User = Depends(get_user), rec: AcademicRecommender = Depends(get_rec)) -> list[FeedbackOut]:
    rows = sorted(user.feedback, key=lambda f: f.updated_at, reverse=True)
    return [FeedbackOut(resource=resource_out(rec, f.resource_id), status=f.status, rating=f.rating,
                        updated_at=f.updated_at) for f in rows if rec.has(f.resource_id)]


@router.post("/users/{user_id}/events", status_code=204)
def log_event(body: EventIn, user: User = Depends(get_user), db: Session = Depends(get_db)) -> Response:
    db.add(Event(user_id=user.id, resource_id=body.resource_id, kind=body.kind, query=body.query))
    db.commit()
    return Response(status_code=204)
