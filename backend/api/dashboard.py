"""Overview Dashboard aggregation endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.analytics.index_calculator import get_dashboard_overview
from backend.database.session import get_db
from backend.schemas.analytics import DashboardOverviewResponse, IndexSourceScopeType

router = APIRouter(prefix="/dashboard", tags=["Dashboard Overview"])


@router.get(
    "/overview",
    response_model=DashboardOverviewResponse,
    summary="Get Overview Dashboard metrics and recent collection activity",
)
def dashboard_overview(
    source_scope: IndexSourceScopeType = Query(default="real_combined"),
    db: Session = Depends(get_db),
) -> DashboardOverviewResponse:
    return get_dashboard_overview(db, source_scope=source_scope)
