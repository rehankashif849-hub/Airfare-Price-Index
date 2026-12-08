"""End-to-end API endpoint tests using FastAPI TestClient and mocked Ignav HTTP responses."""

from __future__ import annotations

import io
from unittest.mock import patch


def test_health_and_routes_crud(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert "ignav_api_configured" in health.json()

    routes_res = client.get("/api/routes")
    assert routes_res.status_code == 200
    codes = {r["route_code"] for r in routes_res.json()}
    assert {"DEL-BOM", "BOM-BLR", "DEL-BLR"}.issubset(codes)

    create_res = client.post(
        "/api/routes",
        json={"origin_airport": "DEL", "destination_airport": "PNQ"},
    )
    assert create_res.status_code == 201
    new_id = create_res.json()["id"]
    assert create_res.json()["origin_city"] == "New Delhi"
    assert create_res.json()["destination_city"] == "Pune"

    dup_res = client.post(
        "/api/routes",
        json={"origin_airport": "DEL", "destination_airport": "PNQ"},
    )
    assert dup_res.status_code == 409

    deact = client.patch(f"/api/routes/{new_id}/deactivate")
    assert deact.status_code == 200
    assert deact.json()["is_active"] is False

    act = client.patch(f"/api/routes/{new_id}/activate")
    assert act.status_code == 200
    assert act.json()["is_active"] is True


def test_ignav_collect_endpoint_mocked_and_missing_key(client):
    # Missing API key returns structured 400 error without leaking credentials
    with patch(
        "backend.services.ignav_client.IgnavClient.validate_api_key",
        side_effect=__import__("backend.services.ignav_client", fromlist=["IgnavConfigError"]).IgnavConfigError(
            "Ignav API key is missing"
        ),
    ):
        err_res = client.post(
            "/api/collect/ignav",
            json={
                "origin_airport": "DEL",
                "destination_airport": "BOM",
                "departure_date": "2026-12-20",
                "passengers": 1,
                "cabin_class": "economy",
                "market": "IN",
            },
        )
        assert err_res.status_code == 400
        assert err_res.json()["detail"]["error_code"] == "missing_api_key"

    # Mocked successful Ignav API response
    mock_payload = {
        "origin": "DEL",
        "destination": "BOM",
        "departure_date": "2026-12-20",
        "observed_at": "2026-11-26T02:10:00Z",
        "itineraries": [
            {
                "price": {"amount": 5890, "currency": "INR", "status": "verified"},
                "outbound": {
                    "carrier": "Air India",
                    "segments": [
                        {
                            "marketing_carrier_code": "AI",
                            "flight_number": "865",
                            "departure_time_local": "2026-12-20T10:00:00",
                            "arrival_time_local": "2026-12-20T12:15:00",
                        }
                    ],
                },
                "cabin_class": "economy",
                "ignav_id": "mock_ignav_865",
            }
        ],
    }

    with patch(
        "backend.services.ignav_client.IgnavClient.search_one_way_fares",
        return_value=mock_payload,
    ):
        ok_res = client.post(
            "/api/collect/ignav",
            json={
                "origin_airport": "DEL",
                "destination_airport": "BOM",
                "departure_date": "2026-12-20",
                "passengers": 1,
                "cabin_class": "economy",
                "market": "IN",
            },
        )
        assert ok_res.status_code == 200
        body = ok_res.json()
        assert body["offers_found"] == 1
        assert body["observations_saved"] == 1

    obs_res = client.get("/api/observations?source_scope=live_api")
    assert obs_res.status_code == 200
    assert obs_res.json()["total"] == 1


def test_csv_synthetic_cleaning_and_analytics_endpoints(client):
    csv_bytes = (
        b"airline,flight_number,origin_airport,destination_airport,travel_date,fare_amount,currency,stops\n"
        b"IndiGo,6E-201,DEL,BOM,2026-09-15,5000,INR,0\n"
        b"IndiGo,6E-201,DEL,BOM,2026-10-15,5500,INR,0\n"
    )
    upload = client.post(
        "/api/collect/csv",
        files={"file": ("fares.csv", io.BytesIO(csv_bytes), "text/csv")},
    )
    assert upload.status_code == 200
    assert upload.json()["observations_saved"] == 2

    synth = client.post(
        "/api/collect/synthetic",
        json={
            "base_month": "2026-09",
            "months_count": 3,
            "observations_per_route_month": 3,
            "include_injected_anomalies": True,
        },
    )
    assert synth.status_code == 200
    assert synth.json()["observations_saved"] > 10

    clean = client.post("/api/cleaning/run", json={"source_scope": "synthetic"})
    assert clean.status_code == 200
    assert clean.json()["outlier_iqr_count"] >= 1

    quality = client.get("/api/cleaning/quality?source_scope=synthetic")
    assert quality.status_code == 200
    assert quality.json()["total_observations"] > 10

    idx = client.post("/api/analytics/index", json={"source_scope": "synthetic"})
    assert idx.status_code == 200
    assert idx.json()["is_synthetic_benchmark"] is True
    assert idx.json()["jevons_index"] is not None

    sens = client.get("/api/analytics/outlier-sensitivity?source_scope=synthetic")
    assert sens.status_code == 200
    assert len(sens.json()["comparisons"]) == 3

    route_ana = client.get("/api/analytics/routes?source_scope=synthetic")
    assert route_ana.status_code == 200
    assert len(route_ana.json()["available_routes"]) >= 1

    dash = client.get("/api/dashboard/overview?source_scope=real_combined")
    assert dash.status_code == 200
    assert dash.json()["csv_observations_count"] == 2
    assert dash.json()["synthetic_observations_count"] > 10
