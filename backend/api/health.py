"""Health check endpoint."""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database.session import get_db

router = APIRouter(prefix="/health", tags=["Health"])


@router.get("", summary="Check API, database, and Ignav configuration status")
def health_check(db: Session = Depends(get_db)) -> dict:
    settings = get_settings()
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    return {
        "status": "ok" if db_ok else "degraded",
        "database": "connected" if db_ok else "error",
        "ignav_api_configured": settings.is_ignav_key_configured(),
        "ignav_market": settings.ignav_default_market,
        "provider": "Ignav Flight Prices API",
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
    }
