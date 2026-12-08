"""Database engine, session factory, and initial seed data."""

from __future__ import annotations

from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from backend.config import get_settings
from backend.models.tables import Base, DataSource, Route

DEFAULT_DATA_SOURCES = [
    {
        "code": "ignav_api",
        "name": "Ignav Flight Prices API",
        "source_type": "api",
        "description": (
            "Primary external airfare data provider via POST https://ignav.com/api/fares/one-way "
            "(market=IN). Note: Ignav documents up to 30-minute cached fare reuse via observed_at."
        ),
    },
    {
        "code": "csv_import",
        "name": "CSV Historical / Manual Import",
        "source_type": "csv",
        "description": (
            "Structured airfare records uploaded via CSV files. Kept strictly separate from live Ignav API observations."
        ),
    },
    {
        "code": "synthetic_benchmark",
        "name": "Synthetic Benchmark Dataset",
        "source_type": "synthetic",
        "description": (
            "Clearly labelled synthetic benchmark data generated solely for algorithm verification, "
            "CPI formula testing, and UI demonstration without consuming Ignav API quota."
        ),
    },
]

DEFAULT_INDIAN_ROUTES = [
    ("DEL-BOM", "DEL", "BOM", "New Delhi", "Mumbai"),
    ("BOM-BLR", "BOM", "BLR", "Mumbai", "Bengaluru"),
    ("DEL-BLR", "DEL", "BLR", "New Delhi", "Bengaluru"),
    ("BLR-HYD", "BLR", "HYD", "Bengaluru", "Hyderabad"),
    ("DEL-HYD", "DEL", "HYD", "New Delhi", "Hyderabad"),
    ("BOM-GOA", "BOM", "GOA", "Mumbai", "Goa"),
    ("DEL-MAA", "DEL", "MAA", "New Delhi", "Chennai"),
    ("CCU-DEL", "CCU", "DEL", "Kolkata", "New Delhi"),
    ("HYD-MAA", "HYD", "MAA", "Hyderabad", "Chennai"),
    ("BLR-MAA", "BLR", "MAA", "Bengaluru", "Chennai"),
]


def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


def create_db_engine(database_url: str | None = None) -> Engine:
    """Create SQLAlchemy engine with SQLite foreign-key enforcement."""
    url = database_url or get_settings().database_url
    if url.startswith("sqlite:///"):
        db_path = url.replace("sqlite:///", "", 1)
        if db_path != ":memory:":
            Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    connect_args = {"check_same_thread": False} if url.startswith("sqlite") else {}
    engine = create_engine(url, connect_args=connect_args, future=True)
    if url.startswith("sqlite"):
        event.listen(engine, "connect", _set_sqlite_pragma)
    return engine


engine = create_db_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def seed_initial_data(db: Session) -> None:
    """Seed required data sources and default Indian domestic routes idempotently."""
    for src in DEFAULT_DATA_SOURCES:
        existing = db.query(DataSource).filter(DataSource.code == src["code"]).first()
        if not existing:
            db.add(DataSource(**src, is_active=True))

    for route_code, origin, dest, origin_city, dest_city in DEFAULT_INDIAN_ROUTES:
        existing_route = (
            db.query(Route)
            .filter(Route.origin_airport == origin, Route.destination_airport == dest)
            .first()
        )
        if not existing_route:
            db.add(
                Route(
                    route_code=route_code,
                    origin_airport=origin,
                    destination_airport=dest,
                    origin_city=origin_city,
                    destination_city=dest_city,
                    is_active=True,
                )
            )
    db.commit()


def init_db(target_engine: Engine | None = None) -> None:
    """Create database tables and seed default lookup records."""
    eng = target_engine or engine
    Base.metadata.create_all(bind=eng)
    LocalSession = sessionmaker(bind=eng, autoflush=False, autocommit=False, expire_on_commit=False)
    with LocalSession() as session:
        seed_initial_data(session)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a database session with rollback protection."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
