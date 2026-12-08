"""Pydantic schemas for fare observations."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict


class FareObservationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    data_source_id: int
    route_id: Optional[int]
    collection_attempt_id: Optional[int]
    airline: Optional[str]
    flight_number: Optional[str]
    origin_airport: str
    destination_airport: str
    route_code: str
    origin_city: Optional[str]
    destination_city: Optional[str]
    travel_date: date
    departure_time: Optional[str]
    arrival_time: Optional[str]
    fare_amount: float
    currency: str
    stops: Optional[int]
    cabin_class: str
    passengers: int
    source_name: str
    source_type: str
    external_offer_id: Optional[str]
    observed_at_utc: Optional[str]
    retrieval_timestamp: datetime
    is_synthetic: bool
    validity_status: str
    cleaning_status: str
    exclusion_reason: Optional[str]


class FareObservationListResponse(BaseModel):
    total: int
    items: List[FareObservationResponse]
