"""Domestic route management REST endpoints."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from backend.database.session import get_db
from backend.schemas.routes import RouteCreate, RouteResponse, RouteUpdate
from backend.services.route_service import (
    RouteAlreadyExistsError,
    RouteNotFoundError,
    create_route,
    list_routes,
    toggle_route_active,
    update_route,
)

router = APIRouter(prefix="/routes", tags=["Route Management"])


@router.get("", response_model=List[RouteResponse], summary="List Indian domestic routes")
def get_routes(
    active_only: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> List[RouteResponse]:
    return list_routes(db, active_only=active_only)


@router.post(
    "",
    response_model=RouteResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Add a new Indian domestic route",
)
def add_route(payload: RouteCreate, db: Session = Depends(get_db)) -> RouteResponse:
    try:
        return create_route(db, payload)
    except RouteAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.put("/{route_id}", response_model=RouteResponse, summary="Edit route metadata or status")
def edit_route(
    route_id: int,
    payload: RouteUpdate,
    db: Session = Depends(get_db),
) -> RouteResponse:
    try:
        return update_route(db, route_id, payload)
    except RouteNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/{route_id}/activate",
    response_model=RouteResponse,
    summary="Activate a domestic route",
)
def activate_route(route_id: int, db: Session = Depends(get_db)) -> RouteResponse:
    try:
        return toggle_route_active(db, route_id, True)
    except RouteNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.patch(
    "/{route_id}/deactivate",
    response_model=RouteResponse,
    summary="Deactivate a domestic route",
)
def deactivate_route(route_id: int, db: Session = Depends(get_db)) -> RouteResponse:
    try:
        return toggle_route_active(db, route_id, False)
    except RouteNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
