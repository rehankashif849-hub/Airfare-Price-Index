"""Pydantic schemas for airfare price index, route analysis, outlier sensitivity, and dashboard."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

IndexSourceScopeType = Literal["live_api", "csv", "real_combined", "synthetic"]
OutlierFilterMode = Literal["none", "iqr", "mad"]


class IndexCalculateRequest(BaseModel):
    source_scope: IndexSourceScopeType = Field(default="real_combined")
    base_period: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    comparison_period: Optional[str] = Field(default=None, pattern=r"^\d{4}-\d{2}$")
    outlier_filter_mode: OutlierFilterMode = Field(default="none")
    save_record: bool = Field(default=True)


class RouteIndexBreakdown(BaseModel):
    route_code: str
    origin_city: Optional[str] = None
    destination_city: Optional[str] = None
    base_observations: int
    comparison_observations: int
    base_mean_fare: Optional[float] = None
    comparison_mean_fare: Optional[float] = None
    price_relative: Optional[float] = None
    route_index: Optional[float] = None
    percentage_change: Optional[float] = None
    contribution_pct_points: Optional[float] = None
    matched: bool


class MonthlyIndexPoint(BaseModel):
    period: str
    observations_count: int
    routes_covered: int
    mean_fare: float
    arithmetic_mean_index: Optional[float] = None
    jevons_index: Optional[float] = None
    matched_routes_count: int = 0


class IndexCalculationResponse(BaseModel):
    calculation_id: Optional[int] = None
    source_scope: str
    is_synthetic_benchmark: bool
    available_periods: List[str]
    base_period: Optional[str]
    comparison_period: Optional[str]
    outlier_filter_mode: str
    arithmetic_mean_index: Optional[float]
    jevons_index: Optional[float]
    base_mean_fare: Optional[float]
    comparison_mean_fare: Optional[float]
    percentage_change_mean: Optional[float]
    percentage_change_jevons: Optional[float]
    matched_routes_count: int
    unmatched_base_routes: List[str]
    unmatched_comparison_routes: List[str]
    total_base_observations: int
    total_comparison_observations: int
    sufficient_data: bool
    limitations_notes: List[str]
    route_breakdown: List[RouteIndexBreakdown]
    monthly_trend: List[MonthlyIndexPoint]
    calculated_at: datetime


class OutlierSensitivityModeResult(BaseModel):
    mode: str
    label: str
    observations_used: int
    excluded_outliers_count: int
    arithmetic_mean_index: Optional[float]
    jevons_index: Optional[float]
    base_mean_fare: Optional[float]
    comparison_mean_fare: Optional[float]


class OutlierSensitivityResponse(BaseModel):
    source_scope: str
    is_synthetic_benchmark: bool
    base_period: Optional[str]
    comparison_period: Optional[str]
    iqr_lower_bound: Optional[float]
    iqr_upper_bound: Optional[float]
    mad_median: Optional[float]
    mad_value: Optional[float]
    mad_lower_bound: Optional[float]
    mad_upper_bound: Optional[float]
    iqr_outliers_count: int
    mad_outliers_count: int
    comparisons: List[OutlierSensitivityModeResult]
    excluded_iqr_samples: List[Dict[str, Any]]
    excluded_mad_samples: List[Dict[str, Any]]
    notes: List[str]


class AirlineStat(BaseModel):
    airline: str
    observations_count: int
    average_fare: float
    min_fare: float
    max_fare: float


class RouteSummaryStat(BaseModel):
    route_code: str
    origin_city: Optional[str]
    destination_city: Optional[str]
    observations_count: int
    average_fare: float
    min_fare: float
    max_fare: float


class RouteTrendPoint(BaseModel):
    period: str
    observations_count: int
    average_fare: float
    min_fare: float
    max_fare: float


class RouteAnalysisResponse(BaseModel):
    source_scope: str
    is_synthetic_benchmark: bool
    selected_route: Optional[str]
    available_routes: List[str]
    route_summaries: List[RouteSummaryStat]
    airline_comparison: List[AirlineStat]
    route_trend: List[RouteTrendPoint]
    observations_count: int
    recent_observations: List[Dict[str, Any]]


class DashboardOverviewResponse(BaseModel):
    source_scope: str
    is_synthetic_benchmark: bool
    ignav_api_configured: bool
    ignav_market: str
    overall_arithmetic_index: Optional[float]
    overall_jevons_index: Optional[float]
    base_period: Optional[str]
    comparison_period: Optional[str]
    average_airfare: Optional[float]
    total_observations: int
    real_observations_count: int
    ignav_observations_count: int
    csv_observations_count: int
    synthetic_observations_count: int
    routes_covered: int
    active_routes_count: int
    collection_status_summary: Dict[str, int]
    monthly_trends: List[MonthlyIndexPoint]
    recent_activity: List[Dict[str, Any]]
    status_notes: List[str]
