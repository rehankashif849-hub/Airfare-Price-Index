"""Data preprocessing, cleaning, and data quality audit endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.analytics.cleaning import get_data_quality_summary, run_cleaning_pipeline
from backend.database.session import get_db
from backend.schemas.cleaning import (
    CleaningRunRequest,
    CleaningRunResponse,
    DataQualitySummaryResponse,
    SourceScopeType,
)

router = APIRouter(prefix="/cleaning", tags=["Data Cleaning & Quality"])


@router.post(
    "/run",
    response_model=CleaningRunResponse,
    summary="Execute auditable data cleaning and IQR/MAD outlier detection",
)
def trigger_cleaning_run(
    payload: CleaningRunRequest,
    db: Session = Depends(get_db),
) -> CleaningRunResponse:
    return run_cleaning_pipeline(db, payload)


@router.get(
    "/quality",
    response_model=DataQualitySummaryResponse,
    summary="Get data quality metrics, cleaning history, and excluded observations log",
)
def get_quality_metrics(
    source_scope: SourceScopeType = Query(default="real_combined"),
    db: Session = Depends(get_db),
) -> DataQualitySummaryResponse:
    return get_data_quality_summary(db, source_scope=source_scope)
