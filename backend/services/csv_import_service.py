"""CSV airfare data import service (kept strictly separate from live Ignav API data)."""

from __future__ import annotations

import csv
import io
import json
import math
from datetime import date
from typing import Optional

from sqlalchemy.orm import Session

from backend.models.tables import CollectionAttempt, DataSource, FareObservation, utc_now
from backend.schemas.collection import CollectionSummaryResponse
from backend.services.collection_service import compute_observation_fingerprint
from backend.services.route_service import find_route_by_airports, resolve_city_name

REQUIRED_CSV_COLUMNS = {
    "origin_airport",
    "destination_airport",
    "travel_date",
    "fare_amount",
}


class CSVImportError(ValueError):
    """Raised when uploaded CSV fails structural validation."""


def _get_or_create_csv_source(db: Session) -> DataSource:
    source = db.query(DataSource).filter(DataSource.code == "csv_import").first()
    if source:
        return source
    source = DataSource(
        code="csv_import",
        name="CSV Historical / Manual Import",
        source_type="csv",
        description="Structured airfare records uploaded via CSV files.",
        is_active=True,
    )
    db.add(source)
    db.flush()
    return source


def import_csv_observations(
    db: Session,
    csv_text: str,
    *,
    filename: str = "upload.csv",
) -> CollectionSummaryResponse:
    """Parse and persist CSV fare observations under source_type='csv'."""
    if not csv_text or not csv_text.strip():
        raise CSVImportError("Uploaded CSV file is empty.")

    reader = csv.DictReader(io.StringIO(csv_text))
    if not reader.fieldnames:
        raise CSVImportError("CSV file is missing a header row.")

    normalized_headers = {col.strip() for col in reader.fieldnames if col}
    missing_cols = REQUIRED_CSV_COLUMNS - normalized_headers
    if missing_cols:
        raise CSVImportError(
            f"CSV is missing required columns: {', '.join(sorted(missing_cols))}"
        )

    source = _get_or_create_csv_source(db)
    started_at = utc_now()
    attempt = CollectionAttempt(
        data_source_id=source.id,
        status="success",
        request_payload_json=json.dumps({"filename": filename}),
        started_at=started_at,
        completed_at=started_at,
    )
    db.add(attempt)
    db.flush()

    rows = list(reader)
    offers_found = len(rows)
    saved = 0
    duplicates = 0
    invalid = 0
    seen_in_batch: set[str] = set()

    for raw_row in rows:
        row = {k.strip(): (v.strip() if isinstance(v, str) else v) for k, v in raw_row.items() if k}
        origin = str(row.get("origin_airport", "")).upper()
        destination = str(row.get("destination_airport", "")).upper()
        travel_date_str = str(row.get("travel_date", ""))
        fare_raw = row.get("fare_amount", "")

        if len(origin) != 3 or not origin.isalpha() or len(destination) != 3 or not destination.isalpha() or origin == destination:
            invalid += 1
            continue

        try:
            travel_dt = date.fromisoformat(travel_date_str)
        except ValueError:
            invalid += 1
            continue

        try:
            fare_amount = float(fare_raw)
        except (TypeError, ValueError):
            invalid += 1
            continue

        if not math.isfinite(fare_amount) or fare_amount <= 0:
            invalid += 1
            continue

        currency = str(row.get("currency") or "INR").upper()
        airline = row.get("airline") or None
        flight_number = row.get("flight_number") or None
        departure_time = row.get("departure_time") or None
        arrival_time = row.get("arrival_time") or None
        cabin_class = str(row.get("cabin_class") or "economy").lower()

        stops: Optional[int] = None
        if row.get("stops") not in (None, ""):
            try:
                stops = int(row["stops"])
            except ValueError:
                stops = None

        passengers = 1
        if row.get("passengers") not in (None, ""):
            try:
                passengers = max(1, int(row["passengers"]))
            except ValueError:
                passengers = 1

        route_code = f"{origin}-{destination}"
        route = find_route_by_airports(db, origin, destination)

        fingerprint = compute_observation_fingerprint(
            source_type="csv",
            route_code=route_code,
            travel_date=travel_dt.isoformat(),
            airline=airline,
            flight_number=flight_number,
            departure_time=departure_time,
            fare_amount=fare_amount,
            currency=currency,
            cabin_class=cabin_class,
            passengers=passengers,
        )

        if fingerprint in seen_in_batch:
            duplicates += 1
            continue

        existing = (
            db.query(FareObservation.id)
            .filter(
                FareObservation.fingerprint == fingerprint,
                FareObservation.source_type == "csv",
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
            airline=airline,
            flight_number=flight_number,
            origin_airport=origin,
            destination_airport=destination,
            route_code=route_code,
            origin_city=route.origin_city if route else resolve_city_name(origin),
            destination_city=route.destination_city if route else resolve_city_name(destination),
            travel_date=travel_dt,
            departure_time=departure_time,
            arrival_time=arrival_time,
            fare_amount=fare_amount,
            currency=currency,
            stops=stops,
            cabin_class=cabin_class,
            passengers=passengers,
            source_name=source.name,
            source_type="csv",
            retrieval_timestamp=utc_now(),
            raw_api_response=json.dumps(row, ensure_ascii=False),
            is_synthetic=False,
            validity_status="valid",
            cleaning_status="raw",
            fingerprint=fingerprint,
        )
        db.add(obs)
        saved += 1

    attempt.offers_found = offers_found
    attempt.observations_saved = saved
    attempt.duplicates_skipped = duplicates
    attempt.invalid_skipped = invalid
    attempt.status = "success" if saved > 0 or offers_found > 0 else "empty"
    attempt.completed_at = utc_now()
    db.commit()
    db.refresh(attempt)

    return CollectionSummaryResponse(
        attempt_id=attempt.id,
        source_name=source.name,
        source_type=source.source_type,
        route_code="CSV_BATCH",
        travel_date=None,
        status=attempt.status,
        http_status=None,
        error_code=None,
        error_message=None,
        offers_found=offers_found,
        observations_saved=saved,
        duplicates_skipped=duplicates,
        invalid_skipped=invalid,
        observed_at_utc=None,
        freshness_note="Imported from CSV file. Kept strictly separate from live Ignav API observations.",
        started_at=attempt.started_at,
        completed_at=attempt.completed_at,
    )
