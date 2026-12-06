"""FastAPI application factory.

The behavioural engine (MOOCCubeX collaborative models) and the academic recommender (catalogue,
embeddings, O*NET requirements) are loaded once at startup. If artifacts are missing the API still
starts (health reports ``degraded``) and model-dependent endpoints return 503 with the fixing command.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.db import init_db, session_factory
from app.routers import recommendations, reports, resources, users
from app.schemas import HealthOut
from recsys.config import Settings, get_settings
from recsys.inference.academic import AcademicRecommender
from recsys.inference.engine import ArtifactsMissing, RecommendationEngine
from recsys.logging_utils import setup_logging

log = logging.getLogger("app")


def create_app(settings: Settings | None = None, load_engine: bool = True) -> FastAPI:
    settings = settings or get_settings()
    setup_logging()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.settings = settings
        app.state.session_factory = session_factory(settings)
        app.state.engine = None
        app.state.academic = None
        app.state.engine_error = None
        init_db(settings)
        if load_engine:
            try:
                app.state.engine = RecommendationEngine.load(settings)
            except (ArtifactsMissing, FileNotFoundError) as exc:
                app.state.engine_error = str(exc)
                log.warning("Behaviour engine not loaded: %s", exc)
            try:
                app.state.academic = AcademicRecommender.load(settings, app.state.engine)
                # Load the embedding model now, not on the first request (it takes several seconds on CPU).
                app.state.academic.embed_query("warm-up")
            except (ArtifactsMissing, FileNotFoundError) as exc:
                app.state.engine_error = str(exc)
                log.warning("Academic recommender not loaded: %s", exc)
        yield

    app = FastAPI(
        title="Academic & Career Recommendation System",
        version="1.0.0",
        description="Recommendations of electives, courses, books, papers, skills, technologies and careers "
                    "computed on this machine from real datasets (MOOCCubeX, OULAD, MIT OCW, Open Library, OpenAlex, "
                    "O*NET). Metrics come unchanged from `artifacts/reports/`.",
        lifespan=lifespan,
    )
    app.add_middleware(CORSMiddleware, allow_origins=settings.api.cors_origins, allow_credentials=False,
                       allow_methods=["*"], allow_headers=["*"])

    @app.exception_handler(ArtifactsMissing)
    async def _missing(_: Request, exc: ArtifactsMissing) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.get("/api/health", response_model=HealthOut, tags=["health"])
    def health(request: Request) -> HealthOut:
        engine, rec = request.app.state.engine, request.app.state.academic
        return HealthOut(
            status="ok" if engine is not None and rec is not None else "degraded",
            engine_loaded=engine is not None,
            catalog_loaded=rec is not None,
            semantic_search=bool(rec and rec.semantic_available),
            n_resources=len(rec.catalog) if rec is not None else 0,
            detail=request.app.state.engine_error,
        )

    for router in (users.router, recommendations.router, resources.router, reports.router):
        app.include_router(router, prefix="/api")
    return app


app = create_app()
