"""Ignav airfare collection, parsing, duplicate detection, and persistence service."""

from __future__ import annotations

import hashlib
import json
import math
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from backend.models.tables import CollectionAttempt, DataSource, FareObservation, utc_now
from backend.schemas.collection import CollectionSummaryResponse, IgnavCollectRequest
from backend.services.ignav_client import IgnavAPIError, IgnavClient, IgnavConfigError, IgnavResponseError
from backend.services.route_service import find_route_by_airports, resolve_city_name

IGNAV_FRESHNESS_NOTE = (
    "Ignav API results may be cached/reused for up to 30 minutes per Ignav policy; "
    "see observed_at_utc for the upstream observation timestamp."
)


def compute_observation_fingerprint(
    *,
    source_type: str,
    route_code: str,
    travel_date: str,
    airline: Optional[str],
    flight_number: Optional[str],
    departure_time: Optional[str],
    fare_amount: float,
    currency: str,
    cabin_class: str,
    passengers: int,
) -> str:
    """Create a deterministic fingerprint for duplicate detection across collections."""
    canonical = "|".join(
        [
            source_type.strip().lower(),
            route_code.strip().upper(),
            travel_date.strip(),
            (airline or "").strip().lower(),
            (flight_number or "").strip().upper(),
            (departure_time or "").strip(),
            f"{float(fare_amount):.2f}",
            currency.strip().upper(),
            cabin_class.strip().lower(),
            str(int(passengers)),
        ]
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _format_flight_numbers(segments: list[Dict[str, Any]]) -> Optional[str]:
    """Extract flight number(s) from Ignav segments without fabricating missing values."""
    parts: list[str] = []
    for seg in segments:
        if not isinstance(seg, dict):
            continue
        raw_num = seg.get("flight_number")
        code = seg.get("marketing_carrier_code")
        if raw_num is None or str(raw_num).strip() == "":
            continue
        num_str = str(raw_num).strip()
        if code and str(code).strip():
            parts.append(f"{str(code).strip().upper()}-{num_str}")
        else:
            parts.append(num_str)
    return " / ".join(parts) if parts else None


def _parse_itinerary(
    itinerary: Dict[str, Any],
    *,
    request: IgnavCollectRequest,
    origin_city: str,
    destination_city: str,
) -> Optional[Dict[str, Any]]:
    """Parse a single Ignav itinerary strictly from returned fields. Returns None if fare invalid."""
    if not isinstance(itinerary, dict):
        return None

    price = itinerary.get("price")
    if not isinstance(price, dict):
        return None

    raw_amount = price.get("amount")
    raw_currency = price.get("currency")
    if raw_amount is None or isinstance(raw_amount, bool):
        return None
    try:
        fare_amount = float(raw_amount)
    except (TypeError, ValueError):
        return None

    if not math.isfinite(fare_amount) or fare_amount <= 0:
        return None

    if not raw_currency or not str(raw_currency).strip():
        return None
    currency = str(raw_currency).strip().upper()

    outbound = itinerary.get("outbound")
    if not isinstance(outbound, dict):
        outbound = {}

    raw_segments = outbound.get("segments")
    segments = [s for s in raw_segments if isinstance(s, dict)] if isinstance(raw_segments, list) else []

    stops: Optional[int] = len(segments) - 1 if segments else None
    first_seg = segments[0] if segments else {}
    last_seg = segments[-1] if segments else {}

    airline_val = (
        outbound.get("carrier")
        or first_seg.get("operating_carrier_name")
        or first_seg.get("marketing_carrier_code")
    )
    airline = str(airline_val).strip() if airline_val and str(airline_val).strip() else None

    flight_number = _format_flight_numbers(segments) if segments else None

    dep_time = first_seg.get("departure_time_local") or first_seg.get("departure_time_utc")
    arr_time = last_seg.get("arrival_time_local") or last_seg.get("arrival_time_utc")
    departure_time = str(dep_time).strip() if dep_time and str(dep_time).strip() else None
    arrival_time = str(arr_time).strip() if arr_time and str(arr_time).strip() else None

    cabin_raw = itinerary.get("cabin_class") or request.cabin_class
    cabin_class = str(cabin_raw).strip().lower() if cabin_raw else request.cabin_class

    external_offer_id = itinerary.get("ignav_id")
    route_code = f"{request.origin_airport}-{request.destination_airport}"

    return {
        "airline": airline,
        "flight_number": flight_number,
        "origin_airport": request.origin_airport,
        "destination_airport": request.destination_airport,
        "route_code": route_code,
        "origin_city": origin_city,
        "destination_city": destination_city,
        "travel_date": request.departure_date,
        "departure_time": departure_time,
        "arrival_time": arrival_time,
        "fare_amount": fare_amount,
        "currency": currency,
        "stops": stops,
        "cabin_class": cabin_class,
        "passengers": request.passengers,
        "external_offer_id": str(external_offer_id) if external_offer_id else None,
        "raw_api_response": json.dumps(itinerary, ensure_ascii=False),
    }


def _get_or_create_ignav_source(db: Session) -> DataSource:
    source = db.query(DataSource).filter(DataSource.code == "ignav_api").first()
    if source:
        return source
    source = DataSource(
        code="ignav_api",
        name="Ignav Flight Prices API",
        source_type="api",
        description="Ignav Flight Prices API (POST /api/fares/one-way)",
        is_active=True,
    )
    db.add(source)
    db.flush()
    return source


def collect_ignav_fares(
    db: Session,
    request: IgnavCollectRequest,
    *,
    client: Optional[IgnavClient] = None,
) -> CollectionSummaryResponse:
    """Execute one Ignav one-way fare search, persist raw + valid observations, and log attempt."""
    ignav_client = client or IgnavClient()
    source = _get_or_create_ignav_source(db)
    route = find_route_by_airports(db, request.origin_airport, request.destination_airport)
    route_code = f"{request.origin_airport}-{request.destination_airport}"
    origin_city = route.origin_city if route else resolve_city_name(request.origin_airport)
    destination_city = (
        route.destination_city if route else resolve_city_name(request.destination_airport)
    )

    started_at = utc_now()
    sanitized_request_payload = IgnavClient.build_one_way_payload(
        origin=request.origin_airport,
        destination=request.destination_airport,
        departure_date=request.departure_date.isoformat(),
        adults=request.passengers,
        cabin_class=request.cabin_class,
        market=request.market,
    )

    attempt = CollectionAttempt(
        data_source_id=source.id,
        route_id=route.id if route else None,
        origin_airport=request.origin_airport,
        destination_airport=request.destination_airport,
        travel_date=request.departure_date,
        passengers=request.passengers,
        cabin_class=request.cabin_class,
        market=request.market,
        status="error",
        request_payload_json=json.dumps(sanitized_request_payload),
        started_at=started_at,
        completed_at=started_at,
    )
    db.add(attempt)
    db.flush()

    try:
        response_data = ignav_client.search_one_way_fares(
            origin=request.origin_airport,
            destination=request.destination_airport,
            departure_date=request.departure_date.isoformat(),
            adults=request.passengers,
            cabin_class=request.cabin_class,
            market=request.market,
        )
    except IgnavConfigError as exc:
        attempt.status = "error"
        attempt.error_code = "missing_api_key"
        attempt.error_message = str(exc)
        attempt.completed_at = utc_now()
        db.commit()
        raise
    except IgnavAPIError as exc:
        attempt.status = "error"
        attempt.http_status = exc.http_status
        attempt.error_code = exc.error_code
        attempt.error_message = str(exc)
        attempt.completed_at = utc_now()
        db.commit()
        raise
    except IgnavResponseError as exc:
        attempt.status = "error"
        attempt.http_status = 200
        attempt.error_code = "invalid_response_structure"
        attempt.error_message = str(exc)
        attempt.completed_at = utc_now()
        db.commit()
        raise

    itineraries = response_data.get("itineraries", [])
    observed_at_utc = response_data.get("observed_at")
    attempt.http_status = 200
    attempt.observed_at_utc = str(observed_at_utc) if observed_at_utc else None
    attempt.raw_response_json = json.dumps(response_data, ensure_ascii=False)
    attempt.offers_found = len(itineraries)

    saved = 0
    duplicates = 0
    invalid = 0
    seen_in_batch: set[str] = set()

    for itinerary in itineraries:
        parsed = _parse_itinerary(
            itinerary,
            request=request,
            origin_city=origin_city,
            destination_city=destination_city,
        )
        if not parsed:
            invalid += 1
            continue

        fingerprint = compute_observation_fingerprint(
            source_type="api",
            route_code=parsed["route_code"],
            travel_date=parsed["travel_date"].isoformat(),
            airline=parsed["airline"],
            flight_number=parsed["flight_number"],
            departure_time=parsed["departure_time"],
            fare_amount=parsed["fare_amount"],
            currency=parsed["currency"],
            cabin_class=parsed["cabin_class"],
            passengers=parsed["passengers"],
        )

        if fingerprint in seen_in_batch:
            duplicates += 1
            continue

        existing = (
            db.query(FareObservation.id)
            .filter(
                FareObservation.fingerprint == fingerprint,
                FareObservation.travel_date == parsed["travel_date"],
                FareObservation.source_type == "api",
            )
            .first()
        )
        if existing:
            duplicates += 1
            continue

        seen_in_batch.add(fingerprint)
        obs = FareObservation(
            data_source_id=source.id,
            route_id=route.id if route else None,
            collection_attempt_id=attempt.id,
            airline=parsed["airline"],
            flight_number=parsed["flight_number"],
            origin_airport=parsed["origin_airport"],
            destination_airport=parsed["destination_airport"],
            route_code=parsed["route_code"],
            origin_city=parsed["origin_city"],
            destination_city=parsed["destination_city"],
            travel_date=parsed["travel_date"],
            departure_time=parsed["departure_time"],
            arrival_time=parsed["arrival_time"],
            fare_amount=parsed["fare_amount"],
            currency=parsed["currency"],
            stops=parsed["stops"],
            cabin_class=parsed["cabin_class"],
            passengers=parsed["passengers"],
            source_name=source.name,
            source_type="api",
            external_offer_id=parsed["external_offer_id"],
            observed_at_utc=attempt.observed_at_utc,
            retrieval_timestamp=utc_now(),
            raw_api_response=parsed["raw_api_response"],
            is_synthetic=False,
            validity_status="valid",
            cleaning_status="raw",
            fingerprint=fingerprint,
        )
        db.add(obs)
        saved += 1

    attempt.observations_saved = saved
    attempt.duplicates_skipped = duplicates
    attempt.invalid_skipped = invalid
    attempt.status = "success" if saved > 0 or len(itineraries) > 0 else "empty"
    if len(itineraries) == 0:
        attempt.status = "empty"
    attempt.completed_at = utc_now()
    db.commit()
    db.refresh(attempt)

    return CollectionSummaryResponse(
        attempt_id=attempt.id,
        source_name=source.name,
        source_type=source.source_type,
        route_code=route_code,
        travel_date=request.departure_date,
        status=attempt.status,
        http_status=attempt.http_status,
        error_code=attempt.error_code,
        error_message=attempt.error_message,
        offers_found=attempt.offers_found,
        observations_saved=attempt.observations_saved,
        duplicates_skipped=attempt.duplicates_skipped,
        invalid_skipped=attempt.invalid_skipped,
        observed_at_utc=attempt.observed_at_utc,
        freshness_note=IGNAV_FRESHNESS_NOTE,
        started_at=attempt.started_at,
        completed_at=attempt.completed_at,
    )
