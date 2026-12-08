"""Fare observations query endpoint with strict source-scope filtering."""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.analytics.cleaning import apply_scope_filter
from backend.database.session import get_db
from backend.models.tables import FareObservation
from backend.schemas.cleaning import SourceScopeType
from backend.schemas.observations import FareObservationListResponse

router = APIRouter(prefix="/observations", tags=["Fare Observations"])


@router.get(
    "",
    response_model=FareObservationListResponse,
    summary="List fare observations with source, route, and validity filters",
)
def list_observations(
    source_scope: SourceScopeType = Query(default="real_combined"),
    route_code: Optional[str] = Query(default=None),
    validity_status: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> FareObservationListResponse:
    query = apply_scope_filter(db.query(FareObservation), source_scope)
    if route_code:
        query = query.filter(FareObservation.route_code == route_code.strip().upper())
    if validity_status:
        query = query.filter(FareObservation.validity_status == validity_status.strip().lower())

    total = query.count()
    items = (
        query.order_by(FareObservation.travel_date.desc(), FareObservation.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )
    return FareObservationListResponse(total=total, items=items)
