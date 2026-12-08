"""Pydantic schemas for data preprocessing, cleaning, and outlier sensitivity."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

SourceScopeType = Literal["live_api", "csv", "real_combined", "synthetic", "all"]


class CleaningRunRequest(BaseModel):
    source_scope: SourceScopeType = Field(default="real_combined")
    expected_currency: str = Field(default="INR", min_length=3, max_length=3)
    iqr_multiplier: float = Field(default=1.5, gt=0.5, le=5.0)
    mad_z_threshold: float = Field(default=3.5, gt=1.0, le=10.0)


class ExcludedObservationItem(BaseModel):
    observation_id: int
    route_code: str
    airline: Optional[str]
    travel_date: str
    fare_amount: float
    currency: str
    source_type: str
    is_synthetic: bool
    validity_status: str
    exclusion_reason: str


class CleaningRunResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    source_scope: str
    total_checked: int
    valid_count: int
    invalid_count: int
    missing_value_count: int
    duplicate_count: int
    outlier_iqr_count: int
    outlier_mad_count: int
    iqr_lower_bound: Optional[float]
    iqr_upper_bound: Optional[float]
    mad_median: Optional[float]
    mad_value: Optional[float]
    mad_lower_bound: Optional[float]
    mad_upper_bound: Optional[float]
    exclusion_breakdown: Dict[str, int]
    excluded_samples: List[ExcludedObservationItem]
    run_notes: Optional[str]
    executed_at: datetime


class DataQualitySummaryResponse(BaseModel):
    source_scope: str
    total_observations: int
    valid_observations: int
    invalid_observations: int
    missing_value_observations: int
    duplicate_observations: int
    outlier_iqr_observations: int
    outlier_mad_observations: int
    latest_run: Optional[CleaningRunResponse]
    cleaning_history: List[CleaningRunResponse]
    excluded_observations: List[ExcludedObservationItem]
