"""SQLAlchemy ORM models for the Airfare Price Index system."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utc_now() -> datetime:
    """Return timezone-naive UTC datetime for consistent SQLite storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Base(DeclarativeBase):
    """Declarative base class for all ORM tables."""


class DataSource(Base):
    """Registered data sources (Ignav API, CSV Import, Synthetic Benchmark)."""

    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # 'api' | 'csv' | 'synthetic'
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    collection_attempts: Mapped[list["CollectionAttempt"]] = relationship(
        back_populates="data_source"
    )
    fare_observations: Mapped[list["FareObservation"]] = relationship(
        back_populates="data_source"
    )

    __table_args__ = (
        CheckConstraint(
            "source_type IN ('api', 'csv', 'synthetic')",
            name="ck_data_sources_source_type",
        ),
    )


class Route(Base):
    """Indian domestic airport routes tracked by the index."""

    __tablename__ = "routes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_code: Mapped[str] = mapped_column(String(16), unique=True, nullable=False, index=True)
    origin_airport: Mapped[str] = mapped_column(String(8), nullable=False)
    destination_airport: Mapped[str] = mapped_column(String(8), nullable=False)
    origin_city: Mapped[str] = mapped_column(String(80), nullable=False)
    destination_city: Mapped[str] = mapped_column(String(80), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False
    )

    collection_attempts: Mapped[list["CollectionAttempt"]] = relationship(back_populates="route")
    fare_observations: Mapped[list["FareObservation"]] = relationship(back_populates="route")

    __table_args__ = (
        UniqueConstraint("origin_airport", "destination_airport", name="uq_routes_origin_dest"),
        CheckConstraint("origin_airport <> destination_airport", name="ck_routes_distinct_airports"),
    )


class CollectionAttempt(Base):
    """Audit log of every Ignav API request, CSV import, or synthetic benchmark batch."""

    __tablename__ = "collection_attempts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    data_source_id: Mapped[int] = mapped_column(
        ForeignKey("data_sources.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    route_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    origin_airport: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    destination_airport: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    travel_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    passengers: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    cabin_class: Mapped[str] = mapped_column(String(32), default="economy", nullable=False)
    market: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), nullable=False
    )  # 'success' | 'empty' | 'error'
    http_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    error_code: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    offers_found: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    observations_saved: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    duplicates_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    invalid_skipped: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    observed_at_utc: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    request_payload_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_response_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    completed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)

    data_source: Mapped["DataSource"] = relationship(back_populates="collection_attempts")
    route: Mapped[Optional["Route"]] = relationship(back_populates="collection_attempts")
    fare_observations: Mapped[list["FareObservation"]] = relationship(
        back_populates="collection_attempt"
    )

    __table_args__ = (
        CheckConstraint(
            "status IN ('success', 'empty', 'error')",
            name="ck_collection_attempts_status",
        ),
    )


class FareObservation(Base):
    """Individual airfare observation preserved alongside raw payload and audit flags."""

    __tablename__ = "fare_observations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    data_source_id: Mapped[int] = mapped_column(
        ForeignKey("data_sources.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    route_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("routes.id", ondelete="SET NULL"), nullable=True, index=True
    )
    collection_attempt_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("collection_attempts.id", ondelete="SET NULL"), nullable=True, index=True
    )

    airline: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    flight_number: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    origin_airport: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    destination_airport: Mapped[str] = mapped_column(String(8), nullable=False, index=True)
    route_code: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    origin_city: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    destination_city: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    travel_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    departure_time: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    arrival_time: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    fare_amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    stops: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    cabin_class: Mapped[str] = mapped_column(String(32), nullable=False, default="economy")
    passengers: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    source_name: Mapped[str] = mapped_column(String(120), nullable=False)
    source_type: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # 'api' | 'csv' | 'synthetic'
    external_offer_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    observed_at_utc: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    retrieval_timestamp: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, nullable=False, index=True
    )
    raw_api_response: Mapped[str] = mapped_column(Text, nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False, index=True)

    validity_status: Mapped[str] = mapped_column(
        String(32), default="valid", nullable=False, index=True
    )  # 'valid' | 'invalid' | 'duplicate' | 'outlier_iqr' | 'outlier_mad' | 'outlier_both'
    cleaning_status: Mapped[str] = mapped_column(
        String(32), default="raw", nullable=False, index=True
    )  # 'raw' | 'cleaned' | 'excluded'
    exclusion_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    fingerprint: Mapped[str] = mapped_column(String(128), nullable=False, index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=utc_now, onupdate=utc_now, nullable=False
    )

    data_source: Mapped["DataSource"] = relationship(back_populates="fare_observations")
    route: Mapped[Optional["Route"]] = relationship(back_populates="fare_observations")
    collection_attempt: Mapped[Optional["CollectionAttempt"]] = relationship(
        back_populates="fare_observations"
    )

    __table_args__ = (
        CheckConstraint(
            "source_type IN ('api', 'csv', 'synthetic')",
            name="ck_fare_observations_source_type",
        ),
        Index("ix_fare_obs_route_date_synth", "route_code", "travel_date", "is_synthetic"),
        Index("ix_fare_obs_source_validity", "source_type", "validity_status"),
    )


class DataCleaningRun(Base):
    """Audit record for every preprocessing and outlier-detection execution."""

    __tablename__ = "data_cleaning_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_scope: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # 'live_api' | 'csv' | 'real_combined' | 'synthetic' | 'all'
    total_checked: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    valid_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    invalid_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    missing_value_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duplicate_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    outlier_iqr_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    outlier_mad_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    iqr_lower_bound: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    iqr_upper_bound: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mad_median: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mad_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mad_lower_bound: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    mad_upper_bound: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    exclusion_summary_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    run_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    executed_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)


class IndexCalculation(Base):
    """Persisted Airfare Price Index calculation results and parameters."""

    __tablename__ = "index_calculations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_scope: Mapped[str] = mapped_column(
        String(32), nullable=False, index=True
    )  # 'live_api' | 'csv' | 'real_combined' | 'synthetic'
    base_period: Mapped[str] = mapped_column(String(16), nullable=False)
    comparison_period: Mapped[str] = mapped_column(String(16), nullable=False)
    arithmetic_mean_index: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    jevons_index: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    base_mean_fare: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    comparison_mean_fare: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    percentage_change_mean: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    percentage_change_jevons: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    matched_routes_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_base_observations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_comparison_observations: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    outlier_filter_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="none")
    route_breakdown_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    monthly_trend_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    limitations_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    calculated_at: Mapped[datetime] = mapped_column(DateTime, default=utc_now, nullable=False)
