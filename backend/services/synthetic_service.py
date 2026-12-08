"""Synthetic benchmark data generator (strictly isolated with is_synthetic=True)."""

from __future__ import annotations

import json
import random
from datetime import date
from typing import Dict, List

from sqlalchemy.orm import Session

from backend.models.tables import CollectionAttempt, DataSource, FareObservation, Route, utc_now
from backend.schemas.collection import CollectionSummaryResponse, SyntheticGenerateRequest
from backend.services.collection_service import compute_observation_fingerprint

ROUTE_BASE_FARES: Dict[str, float] = {
    "DEL-BOM": 5400.0,
    "BOM-BLR": 4300.0,
    "DEL-BLR": 6100.0,
    "BLR-HYD": 3300.0,
    "DEL-HYD": 5100.0,
    "BOM-GOA": 3600.0,
    "DEL-MAA": 6300.0,
    "CCU-DEL": 5700.0,
    "HYD-MAA": 3400.0,
    "BLR-MAA": 3100.0,
}

BENCHMARK_AIRLINES = [
    ("IndiGo", "6E", 0.96),
    ("Air India", "AI", 1.08),
    ("Akasa Air", "QP", 0.94),
    ("SpiceJet", "SG", 0.99),
]


def _add_months(year: int, month: int, offset: int) -> tuple[int, int]:
    total = (year * 12 + (month - 1)) + offset
    return total // 12, (total % 12) + 1


def _get_or_create_synthetic_source(db: Session) -> DataSource:
    source = db.query(DataSource).filter(DataSource.code == "synthetic_benchmark").first()
    if source:
        return source
    source = DataSource(
        code="synthetic_benchmark",
        name="Synthetic Benchmark Dataset",
        source_type="synthetic",
        description="Clearly labelled synthetic benchmark observations for testing and methodology validation.",
        is_active=True,
    )
    db.add(source)
    db.flush()
    return source


def generate_synthetic_benchmark(
    db: Session,
    request: SyntheticGenerateRequest,
    *,
    clear_existing_synthetic: bool = True,
) -> CollectionSummaryResponse:
    """Generate clearly flagged synthetic benchmark observations (never mixed with real data)."""
    source = _get_or_create_synthetic_source(db)

    if clear_existing_synthetic:
        db.query(FareObservation).filter(FareObservation.is_synthetic.is_(True)).delete(
            synchronize_session=False
        )
        db.flush()

    routes: List[Route] = (
        db.query(Route).filter(Route.is_active.is_(True)).order_by(Route.route_code.asc()).all()
    )
    rng = random.Random(request.seed)
    start_year, start_month = map(int, request.base_month.split("-"))

    started_at = utc_now()
    attempt = CollectionAttempt(
        data_source_id=source.id,
        status="success",
        request_payload_json=json.dumps(request.model_dump()),
        started_at=started_at,
        completed_at=started_at,
    )
    db.add(attempt)
    db.flush()

    saved = 0
    seen_fingerprints: set[str] = set()

    for m_idx in range(request.months_count):
        yr, mo = _add_months(start_year, start_month, m_idx)
        # Controlled synthetic inflation drift (~3.8% per month) for predictable CPI benchmark testing
        month_multiplier = 1.0 + (0.038 * m_idx)

        for route in routes:
            base_fare = ROUTE_BASE_FARES.get(route.route_code, 4800.0)
            for s_idx in range(request.observations_per_route_month):
                airline_name, carrier_code, airline_factor = BENCHMARK_AIRLINES[
                    s_idx % len(BENCHMARK_AIRLINES)
                ]
                day_of_month = min(28, 5 + (s_idx * 5) + (m_idx % 3))
                travel_dt = date(yr, mo, day_of_month)
                jitter = rng.uniform(-0.04, 0.05)
                fare_val = round(base_fare * month_multiplier * airline_factor * (1.0 + jitter), 2)
                flight_num = f"{carrier_code}-{200 + (route.id * 7 + s_idx * 13 + m_idx) % 700}"
                dep_hour = 6 + ((s_idx * 3 + route.id) % 14)
                dep_time = f"{travel_dt.isoformat()}T{dep_hour:02d}:15:00"
                arr_time = f"{travel_dt.isoformat()}T{(dep_hour + 2):02d}:20:00"

                fp = compute_observation_fingerprint(
                    source_type="synthetic",
                    route_code=route.route_code,
                    travel_date=travel_dt.isoformat(),
                    airline=airline_name,
                    flight_number=flight_num,
                    departure_time=dep_time,
                    fare_amount=fare_val,
                    currency="INR",
                    cabin_class="economy",
                    passengers=1,
                )
                if fp in seen_fingerprints:
                    continue
                seen_fingerprints.add(fp)

                raw_payload = {
                    "synthetic_benchmark": True,
                    "note": "Generated for CSE-276 CA1 benchmark validation only — not real airfare data",
                    "route_code": route.route_code,
                    "airline": airline_name,
                    "fare_amount": fare_val,
                    "month_index": m_idx,
                }

                db.add(
                    FareObservation(
                        data_source_id=source.id,
                        route_id=route.id,
                        collection_attempt_id=attempt.id,
                        airline=airline_name,
                        flight_number=flight_num,
                        origin_airport=route.origin_airport,
                        destination_airport=route.destination_airport,
                        route_code=route.route_code,
                        origin_city=route.origin_city,
                        destination_city=route.destination_city,
                        travel_date=travel_dt,
                        departure_time=dep_time,
                        arrival_time=arr_time,
                        fare_amount=fare_val,
                        currency="INR",
                        stops=0,
                        cabin_class="economy",
                        passengers=1,
                        source_name=source.name,
                        source_type="synthetic",
                        retrieval_timestamp=utc_now(),
                        raw_api_response=json.dumps(raw_payload),
                        is_synthetic=True,
                        validity_status="valid",
                        cleaning_status="raw",
                        fingerprint=fp,
                    )
                )
                saved += 1

    # Optional controlled synthetic anomalies to test cleaning + IQR/MAD sensitivity
    if request.include_injected_anomalies and routes:
        sample_route = routes[0]
        anomaly_date = date(start_year, start_month, 18)
        anomalies = [
            # 1. Extreme high fare outlier (e.g. surge/data-entry spike)
            (
                "IndiGo",
                "6E-999",
                29500.0,
                "INR",
                f"{anomaly_date.isoformat()}T21:00:00",
                "synthetic_outlier_spike",
            ),
            # 2. Invalid zero/negative fare
            (
                "Air India",
                "AI-998",
                -150.0,
                "INR",
                f"{anomaly_date.isoformat()}T22:00:00",
                "synthetic_negative_fare",
            ),
            # 3. Missing airline + non-INR currency anomaly
            (
                None,
                "SG-997",
                4900.0,
                "XXX",
                f"{anomaly_date.isoformat()}T23:00:00",
                "synthetic_missing_airline_invalid_currency",
            ),
        ]
        for idx, (airline_name, fnum, fare_val, curr, dep_t, tag) in enumerate(anomalies):
            fp = compute_observation_fingerprint(
                source_type="synthetic",
                route_code=sample_route.route_code,
                travel_date=anomaly_date.isoformat(),
                airline=airline_name,
                flight_number=fnum,
                departure_time=dep_t,
                fare_amount=fare_val,
                currency=curr,
                cabin_class="economy",
                passengers=1,
            )
            db.add(
                FareObservation(
                    data_source_id=source.id,
                    route_id=sample_route.id,
                    collection_attempt_id=attempt.id,
                    airline=airline_name,
                    flight_number=fnum,
                    origin_airport=sample_route.origin_airport,
                    destination_airport=sample_route.destination_airport,
                    route_code=sample_route.route_code,
                    origin_city=sample_route.origin_city,
                    destination_city=sample_route.destination_city,
                    travel_date=anomaly_date,
                    departure_time=dep_t,
                    arrival_time=None,
                    fare_amount=fare_val,
                    currency=curr,
                    stops=0,
                    cabin_class="economy",
                    passengers=1,
                    source_name=source.name,
                    source_type="synthetic",
                    retrieval_timestamp=utc_now(),
                    raw_api_response=json.dumps({"synthetic_anomaly_tag": tag, "index": idx}),
                    is_synthetic=True,
                    validity_status="valid",
                    cleaning_status="raw",
                    fingerprint=fp,
                )
            )
            saved += 1

    attempt.offers_found = saved
    attempt.observations_saved = saved
    attempt.status = "success" if saved > 0 else "empty"
    attempt.completed_at = utc_now()
    db.commit()
    db.refresh(attempt)

    return CollectionSummaryResponse(
        attempt_id=attempt.id,
        source_name=source.name,
        source_type=source.source_type,
        route_code="SYNTHETIC_BENCHMARK",
        travel_date=None,
        status=attempt.status,
        http_status=None,
        error_code=None,
        error_message=None,
        offers_found=saved,
        observations_saved=saved,
        duplicates_skipped=0,
        invalid_skipped=0,
        observed_at_utc=None,
        freshness_note=(
            "SYNTHETIC BENCHMARK DATA ONLY (is_synthetic=True). "
            "Never combined with real Ignav API or CSV observations."
        ),
        started_at=attempt.started_at,
        completed_at=attempt.completed_at,
    )
