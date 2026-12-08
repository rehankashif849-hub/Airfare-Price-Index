"""Indian domestic route management service."""

from __future__ import annotations

from typing import Dict, List, Optional

from sqlalchemy.orm import Session

from backend.models.tables import Route
from backend.schemas.routes import RouteCreate, RouteUpdate

INDIAN_AIRPORT_CITIES: Dict[str, str] = {
    "DEL": "New Delhi",
    "BOM": "Mumbai",
    "BLR": "Bengaluru",
    "HYD": "Hyderabad",
    "MAA": "Chennai",
    "CCU": "Kolkata",
    "GOA": "Goa",
    "GOI": "Goa (Dabolim)",
    "GOX": "Goa (Mopa)",
    "PNQ": "Pune",
    "AMD": "Ahmedabad",
    "COK": "Kochi",
    "JAI": "Jaipur",
    "LKO": "Lucknow",
    "GAU": "Guwahati",
    "PAT": "Patna",
    "IXC": "Chandigarh",
    "TRV": "Thiruvananthapuram",
    "BBI": "Bhubaneswar",
    "NAG": "Nagpur",
    "IDR": "Indore",
    "SXR": "Srinagar",
    "VNS": "Varanasi",
}


class RouteAlreadyExistsError(ValueError):
    """Raised when attempting to create a duplicate origin-destination route."""


class RouteNotFoundError(LookupError):
    """Raised when a requested route cannot be found."""


def resolve_city_name(iata_code: str, provided_name: Optional[str] = None) -> str:
    if provided_name and provided_name.strip():
        return provided_name.strip()
    return INDIAN_AIRPORT_CITIES.get(iata_code.upper(), iata_code.upper())


def list_routes(db: Session, active_only: bool = False) -> List[Route]:
    query = db.query(Route)
    if active_only:
        query = query.filter(Route.is_active.is_(True))
    return query.order_by(Route.route_code.asc()).all()


def get_route_by_id(db: Session, route_id: int) -> Route:
    route = db.query(Route).filter(Route.id == route_id).first()
    if not route:
        raise RouteNotFoundError(f"Route id={route_id} not found.")
    return route


def find_route_by_airports(db: Session, origin: str, destination: str) -> Optional[Route]:
    return (
        db.query(Route)
        .filter(
            Route.origin_airport == origin.upper(),
            Route.destination_airport == destination.upper(),
        )
        .first()
    )


def create_route(db: Session, payload: RouteCreate) -> Route:
    existing = find_route_by_airports(db, payload.origin_airport, payload.destination_airport)
    if existing:
        raise RouteAlreadyExistsError(
            f"Route {payload.origin_airport}-{payload.destination_airport} already exists."
        )

    route_code = f"{payload.origin_airport}-{payload.destination_airport}"
    route = Route(
        route_code=route_code,
        origin_airport=payload.origin_airport,
        destination_airport=payload.destination_airport,
        origin_city=resolve_city_name(payload.origin_airport, payload.origin_city),
        destination_city=resolve_city_name(payload.destination_airport, payload.destination_city),
        is_active=payload.is_active,
        notes=payload.notes,
    )
    db.add(route)
    db.commit()
    db.refresh(route)
    return route


def update_route(db: Session, route_id: int, payload: RouteUpdate) -> Route:
    route = get_route_by_id(db, route_id)
    if payload.origin_city is not None:
        route.origin_city = payload.origin_city.strip() or route.origin_city
    if payload.destination_city is not None:
        route.destination_city = payload.destination_city.strip() or route.destination_city
    if payload.is_active is not None:
        route.is_active = payload.is_active
    if payload.notes is not None:
        route.notes = payload.notes
    db.commit()
    db.refresh(route)
    return route


def toggle_route_active(db: Session, route_id: int, is_active: bool) -> Route:
    route = get_route_by_id(db, route_id)
    route.is_active = is_active
    db.commit()
    db.refresh(route)
    return route
