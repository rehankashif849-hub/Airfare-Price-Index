"""Tests for Ignav collection persistence, invalid fares, duplicates, CSV import, and synthetic isolation."""

from __future__ import annotations

from datetime import date

import httpx

from backend.config import Settings
from backend.models.tables import CollectionAttempt, FareObservation
from backend.schemas.collection import IgnavCollectRequest, SyntheticGenerateRequest
from backend.services.collection_service import collect_ignav_fares
from backend.services.csv_import_service import import_csv_observations
from backend.services.ignav_client import IgnavClient
from backend.services.synthetic_service import generate_synthetic_benchmark


def _mock_client(response_json: dict, status_code: int = 200) -> IgnavClient:
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(status_code, json=response_json)

    return IgnavClient(
        settings=Settings(ignav_api_key="test-key-xyz"),
        transport=httpx.MockTransport(handler),
    )


def test_collect_ignav_persists_valid_and_skips_invalid_and_duplicates(db_session):
    payload = {
        "origin": "DEL",
        "destination": "BOM",
        "departure_date": "2026-12-20",
        "observed_at": "2026-11-26T02:00:00Z",
        "itineraries": [
            {
                "price": {"amount": 5400, "currency": "INR", "status": "verified"},
                "outbound": {
                    "carrier": "IndiGo",
                    "segments": [
                        {
                            "marketing_carrier_code": "6E",
                            "flight_number": "201",
                            "departure_time_local": "2026-12-20T07:15:00",
                            "arrival_time_local": "2026-12-20T09:30:00",
                        }
                    ],
                },
                "cabin_class": "economy",
                "ignav_id": "id_1",
            },
            # Duplicate of first itinerary in same batch
            {
                "price": {"amount": 5400, "currency": "INR", "status": "verified"},
                "outbound": {
                    "carrier": "IndiGo",
                    "segments": [
                        {
                            "marketing_carrier_code": "6E",
                            "flight_number": "201",
                            "departure_time_local": "2026-12-20T07:15:00",
                            "arrival_time_local": "2026-12-20T09:30:00",
                        }
                    ],
                },
                "cabin_class": "economy",
                "ignav_id": "id_1_dup",
            },
            # Invalid negative/zero fare -> must NOT be saved
            {
                "price": {"amount": 0, "currency": "INR"},
                "outbound": {"carrier": "SpiceJet", "segments": []},
            },
            # Missing price -> must NOT be saved
            {
                "outbound": {"carrier": "Air India", "segments": []},
            },
        ],
    }

    req = IgnavCollectRequest(
        origin_airport="DEL",
        destination_airport="BOM",
        departure_date=date(2026, 12, 20),
        passengers=1,
        cabin_class="economy",
        market="IN",
    )
    summary = collect_ignav_fares(db_session, req, client=_mock_client(payload))

    assert summary.status == "success"
    assert summary.offers_found == 4
    assert summary.observations_saved == 1
    assert summary.duplicates_skipped == 1
    assert summary.invalid_skipped == 2
    assert summary.observed_at_utc == "2026-11-26T02:00:00Z"

    obs = db_session.query(FareObservation).all()
    assert len(obs) == 1
    assert obs[0].airline == "IndiGo"
    assert obs[0].flight_number == "6E-201"
    assert obs[0].stops == 0
    assert obs[0].is_synthetic is False
    assert obs[0].source_type == "api"
    assert "ignav_offer" in obs[0].raw_api_response or "id_1" in obs[0].raw_api_response

    # Second identical API call must detect database duplicate
    summary2 = collect_ignav_fares(db_session, req, client=_mock_client(payload))
    assert summary2.observations_saved == 0
    assert summary2.duplicates_skipped == 2


def test_collect_ignav_empty_itineraries_creates_zero_observations(db_session):
    req = IgnavCollectRequest(
        origin_airport="BOM",
        destination_airport="GOA",
        departure_date=date(2026, 12, 22),
    )
    summary = collect_ignav_fares(
        db_session,
        req,
        client=_mock_client({"origin": "BOM", "destination": "GOA", "itineraries": []}),
    )
    assert summary.status == "empty"
    assert summary.offers_found == 0
    assert summary.observations_saved == 0
    assert db_session.query(FareObservation).count() == 0
    assert db_session.query(CollectionAttempt).count() == 1


def test_csv_import_and_synthetic_separation(db_session):
    csv_data = (
        "airline,flight_number,origin_airport,destination_airport,travel_date,fare_amount,currency,stops\n"
        "IndiGo,6E-101,DEL,BOM,2026-09-10,5100,INR,0\n"
        "IndiGo,6E-101,DEL,BOM,2026-09-10,5100,INR,0\n"
        "Air India,AI-505,DEL,BOM,2026-09-10,-200,INR,0\n"
    )
    csv_summary = import_csv_observations(db_session, csv_data, filename="test.csv")
    assert csv_summary.offers_found == 3
    assert csv_summary.observations_saved == 1
    assert csv_summary.duplicates_skipped == 1
    assert csv_summary.invalid_skipped == 1

    synth_summary = generate_synthetic_benchmark(
        db_session,
        SyntheticGenerateRequest(base_month="2026-09", months_count=2, observations_per_route_month=2),
    )
    assert synth_summary.observations_saved > 0

    real_rows = db_session.query(FareObservation).filter(FareObservation.is_synthetic.is_(False)).all()
    synth_rows = db_session.query(FareObservation).filter(FareObservation.is_synthetic.is_(True)).all()
    assert len(real_rows) == 1
    assert real_rows[0].source_type == "csv"
    assert len(synth_rows) == synth_summary.observations_saved
    assert all(r.source_type == "synthetic" for r in synth_rows)
