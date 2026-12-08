"""Price index calculation, route analysis, and outlier sensitivity endpoints."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.analytics.index_calculator import (
    calculate_price_index,
    get_outlier_sensitivity_analysis,
    get_route_analysis,
)
from backend.database.session import get_db
from backend.schemas.analytics import (
    IndexCalculateRequest,
    IndexCalculationResponse,
    IndexSourceScopeType,
    OutlierFilterMode,
    OutlierSensitivityResponse,
    RouteAnalysisResponse,
)

router = APIRouter(prefix="/analytics", tags=["Index & Statistical Analytics"])


@router.post(
    "/index",
    response_model=IndexCalculationResponse,
    summary="Calculate Arithmetic Mean and Jevons Airfare Price Indices",
)
def compute_index(
    payload: IndexCalculateRequest,
    db: Session = Depends(get_db),
) -> IndexCalculationResponse:
    return calculate_price_index(db, payload)


@router.get(
    "/index",
    response_model=IndexCalculationResponse,
    summary="Query Airfare Price Index without persisting a calculation record",
)
def query_index(
    source_scope: IndexSourceScopeType = Query(default="real_combined"),
    base_period: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    comparison_period: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    outlier_filter_mode: OutlierFilterMode = Query(default="none"),
    db: Session = Depends(get_db),
) -> IndexCalculationResponse:
    return calculate_price_index(
        db,
        IndexCalculateRequest(
            source_scope=source_scope,
            base_period=base_period,
            comparison_period=comparison_period,
            outlier_filter_mode=outlier_filter_mode,
            save_record=False,
        ),
    )


@router.get(
    "/outlier-sensitivity",
    response_model=OutlierSensitivityResponse,
    summary="Compare index sensitivity under Unfiltered, IQR, and MAD outlier exclusion",
)
def outlier_sensitivity(
    source_scope: IndexSourceScopeType = Query(default="real_combined"),
    base_period: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    comparison_period: Optional[str] = Query(default=None, pattern=r"^\d{4}-\d{2}$"),
    db: Session = Depends(get_db),
) -> OutlierSensitivityResponse:
    return get_outlier_sensitivity_analysis(
        db,
        source_scope=source_scope,
        base_period=base_period,
        comparison_period=comparison_period,
    )


@router.get(
    "/routes",
    response_model=RouteAnalysisResponse,
    summary="Analyze route-wise average fares, airline comparison, and price trends",
)
def route_analysis(
    source_scope: IndexSourceScopeType = Query(default="real_combined"),
    route_code: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
) -> RouteAnalysisResponse:
    return get_route_analysis(db, source_scope=source_scope, route_code=route_code)
