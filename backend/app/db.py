"""SQLite persistence for application data: local student profiles, feedback and activity events.

The resource catalogue itself lives in ``data/processed/catalog/catalog.parquet`` and is served by
the recommender (it is not duplicated here). Profiles are local to this machine: there is no
password and no account on any external service.
"""

from __future__ import annotations

import logging
from collections.abc import Iterator
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, String, create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

from recsys.config import Settings

log = logging.getLogger(__name__)


def _now() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    display_name: Mapped[str] = mapped_column(String(80))
    onboarding_done: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Academic learning profile (fields of recsys.inference.academic.Profile), extensible JSON.
    profile: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)

    feedback: Mapped[list[UserResource]] = relationship(cascade="all, delete-orphan")


class UserResource(Base):
    """Current state of a student's feedback on one resource."""

    __tablename__ = "user_resources"
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    resource_id: Mapped[str] = mapped_column(String(300), primary_key=True)
    status: Mapped[str | None] = mapped_column(String(20), nullable=True)  # accepted|rejected|completed|saved
    rating: Mapped[float | None] = mapped_column(Float, nullable=True)  # 1..5
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, onupdate=_now)


class Event(Base):
    """Append-only activity log (views, searches, feedback changes)."""

    __tablename__ = "events"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    resource_id: Mapped[str | None] = mapped_column(String(300), nullable=True)
    kind: Mapped[str] = mapped_column(String(20))
    query: Mapped[str | None] = mapped_column(String(300), nullable=True)
    value: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_now, index=True)


# ------------------------------------------------------------------ engine setup
_ENGINES: dict[str, Engine] = {}


def get_engine(settings: Settings) -> Engine:
    url = f"sqlite:///{settings.p.db_path.as_posix()}"
    if url not in _ENGINES:
        settings.p.db_path.parent.mkdir(parents=True, exist_ok=True)
        engine = create_engine(url, connect_args={"check_same_thread": False})

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _):  # noqa: ANN001
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys=ON")
            cur.execute("PRAGMA journal_mode=WAL")
            cur.close()

        _ENGINES[url] = engine
    return _ENGINES[url]


def session_factory(settings: Settings) -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(settings), expire_on_commit=False)


def init_db(settings: Settings) -> None:
    Base.metadata.create_all(get_engine(settings))


def iter_session(factory: sessionmaker[Session]) -> Iterator[Session]:
    with factory() as session:
        yield session
