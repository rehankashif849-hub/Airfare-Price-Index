"""FastAPI application entrypoint for the India Real-Time Airfare Price Index (SIH26056)."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import analytics, cleaning, collection, dashboard, health, observations, routes
from backend.config import configure_logging, get_settings
from backend.database.session import init_db

configure_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    """Initialize SQLite tables and seed default sources and Indian domestic routes on startup."""
    init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=(
            "CSE-276 CA1 / Smart India Hackathon 2026 (SIH26056 — MoSPI). "
            "Collects Indian domestic airfare observations via Ignav Flight Prices API "
            "(with separate CSV import and Synthetic Benchmark testing paths), performs "
            "auditable data cleaning (IQR & MAD), and computes Arithmetic Mean and Jevons Price Indices."
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix="/api")
    app.include_router(routes.router, prefix="/api")
    app.include_router(collection.router, prefix="/api")
    app.include_router(observations.router, prefix="/api")
    app.include_router(cleaning.router, prefix="/api")
    app.include_router(analytics.router, prefix="/api")
    app.include_router(dashboard.router, prefix="/api")

    @app.get("/", tags=["Root"])
    def root() -> dict:
        return {
            "project": settings.app_name,
            "problem_statement": "SIH26056",
            "organization": "Ministry of Statistics and Programme Implementation (MoSPI)",
            "docs_url": "/docs",
            "health_url": "/api/health",
        }

    return app


app = create_app()
