"""Pydantic schemas for route management."""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class RouteBase(BaseModel):
    origin_airport: str = Field(..., min_length=3, max_length=3, description="3-letter IATA origin code")
    destination_airport: str = Field(
        ..., min_length=3, max_length=3, description="3-letter IATA destination code"
    )
    origin_city: Optional[str] = Field(default=None, max_length=80)
    destination_city: Optional[str] = Field(default=None, max_length=80)
    is_active: bool = True
    notes: Optional[str] = Field(default=None, max_length=500)

    @field_validator("origin_airport", "destination_airport")
    @classmethod
    def validate_iata(cls, value: str) -> str:
        cleaned = value.strip().upper()
        if len(cleaned) != 3 or not cleaned.isalpha():
            raise ValueError("Airport code must be exactly 3 alphabetic characters (e.g., DEL, BOM).")
        return cleaned

    @model_validator(mode="after")
    def validate_distinct_airports(self) -> "RouteBase":
        if self.origin_airport == self.destination_airport:
            raise ValueError("Origin and destination airports must be different.")
        return self


class RouteCreate(RouteBase):
    pass


class RouteUpdate(BaseModel):
    origin_city: Optional[str] = Field(default=None, max_length=80)
    destination_city: Optional[str] = Field(default=None, max_length=80)
    is_active: Optional[bool] = None
    notes: Optional[str] = Field(default=None, max_length=500)


class RouteResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    route_code: str
    origin_airport: str
    destination_airport: str
    origin_city: str
    destination_city: str
    is_active: bool
    notes: Optional[str]
    created_at: datetime
    updated_at: datetime
