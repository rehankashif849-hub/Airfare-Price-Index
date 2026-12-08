"""Pydantic schemas for data collection (Ignav API, CSV, Synthetic Benchmark)."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

CabinClassType = Literal["economy", "premium_economy", "business", "first"]


class IgnavCollectRequest(BaseModel):
    origin_airport: str = Field(..., min_length=3, max_length=3, description="Origin IATA code")
    destination_airport: str = Field(
        ..., min_length=3, max_length=3, description="Destination IATA code"
    )
    departure_date: date = Field(..., description="Departure date (YYYY-MM-DD)")
    passengers: int = Field(default=1, ge=1, le=9, description="Adult passengers (1-9)")
    cabin_class: CabinClassType = Field(default="economy")
    market: str = Field(default="IN", min_length=2, max_length=2)

    @field_validator("origin_airport", "destination_airport")
    @classmethod
    def normalize_iata(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise ValueError("Airport code must be a valid 3-letter IATA code.")
        return cleaned

    @field_validator("market")
    @classmethod
    def normalize_market(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) != 2 or not cleaned.isalpha():
            raise ValueError("Market must be a 2-letter ISO country code (e.g., IN).")
        return cleaned

    @model_validator(mode="after")
    def check_airports_distinct(self) -> "IgnavCollectRequest":
        if self.origin_airport == self.destination_airport:
            raise ValueError("Origin and destination airports cannot be the same.")
        return self


class CollectionSummaryResponse(BaseModel):
    attempt_id: int
    source_name: str
    source_type: str
    route_code: str
    travel_date: Optional[date] = None
    status: str
    http_status: Optional[int] = None
    error_code: Optional[str] = None
    error_message: Optional[str] = None
    offers_found: int
    observations_saved: int
    duplicates_skipped: int
    invalid_skipped: int
    observed_at_utc: Optional[str] = None
    freshness_note: str
    started_at: datetime
    completed_at: datetime


class CollectionAttemptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    data_source_id: int
    route_id: Optional[int]
    origin_airport: Optional[str]
    destination_airport: Optional[str]
    travel_date: Optional[date]
    passengers: int
    cabin_class: str
    market: Optional[str]
    status: str
    http_status: Optional[int]
    error_code: Optional[str]
    error_message: Optional[str]
    offers_found: int
    observations_saved: int
    duplicates_skipped: int
    invalid_skipped: int
    observed_at_utc: Optional[str]
    started_at: datetime
    completed_at: datetime


class SyntheticGenerateRequest(BaseModel):
    base_month: str = Field(
        default="2026-09", pattern=r"^\d{4}-\d{2}$", description="Base month YYYY-MM"
    )
    months_count: int = Field(default=3, ge=2, le=12, description="Number of consecutive months")
    observations_per_route_month: int = Field(
        default=4, ge=2, le=15, description="Airlines/samples per route per month"
    )
    include_injected_anomalies: bool = Field(
        default=True,
        description="Include synthetic anomalies (outliers/invalid rows) to demonstrate cleaning pipeline",
    )
    seed: int = Field(default=276, ge=1, le=999999)
