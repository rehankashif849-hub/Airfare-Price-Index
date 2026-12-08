"""Unit tests for Ignav API client configuration, request formation, errors, and timeouts."""

from __future__ import annotations

import json

import httpx
import pytest

from backend.config import PLACEHOLDER_API_KEY, Settings
from backend.services.ignav_client import (
    IgnavAPIError,
    IgnavClient,
    IgnavConfigError,
    IgnavResponseError,
)


def _settings_with_key(key: str, max_retries: int = 1) -> Settings:
    return Settings(
        ignav_api_key=key,
        ignav_base_url="https://ignav.com/api/fares/one-way",
        ignav_default_market="IN",
        ignav_timeout_seconds=5.0,
        ignav_max_retries=max_retries,
    )


def test_api_key_configuration_validation():
    assert _settings_with_key("").is_ignav_key_configured() is False
    assert _settings_with_key(PLACEHOLDER_API_KEY).is_ignav_key_configured() is False
    assert _settings_with_key("test-ignav-key-123").is_ignav_key_configured() is True


def test_missing_api_key_raises_before_network():
    called = False

    def handler(_request: httpx.Request) -> httpx.Response:
        nonlocal called
        called = True
        return httpx.Response(200, json={"itineraries": []})

    client = IgnavClient(
        settings=_settings_with_key(PLACEHOLDER_API_KEY),
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(IgnavConfigError, match="missing or still set to the placeholder"):
        client.search_one_way_fares(
            origin="DEL",
            destination="BOM",
            departure_date="2026-12-20",
        )
    assert called is False


def test_ignav_request_formation_and_success_response():
    captured: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        captured["method"] = request.method
        captured["url"] = str(request.url)
        captured["api_key"] = request.headers.get("X-Api-Key")
        captured["content_type"] = request.headers.get("Content-Type")
        captured["body"] = json.loads(request.content.decode("utf-8"))
        return httpx.Response(
            200,
            json={
                "origin": "DEL",
                "destination": "BOM",
                "departure_date": "2026-12-20",
                "observed_at": "2026-11-26T01:00:00Z",
                "itineraries": [
                    {
                        "price": {"amount": 5420, "currency": "INR", "status": "verified"},
                        "outbound": {
                            "carrier": "IndiGo",
                            "duration_minutes": 135,
                            "segments": [
                                {
                                    "marketing_carrier_code": "6E",
                                    "flight_number": "201",
                                    "operating_carrier_name": "IndiGo",
                                    "departure_airport": "DEL",
                                    "departure_time_local": "2026-12-20T07:15:00",
                                    "arrival_airport": "BOM",
                                    "arrival_time_local": "2026-12-20T09:30:00",
                                }
                            ],
                        },
                        "cabin_class": "economy",
                        "ignav_id": "ignav_offer_1",
                    }
                ],
            },
        )

    client = IgnavClient(
        settings=_settings_with_key("secret-mock-key"),
        transport=httpx.MockTransport(handler),
    )
    res = client.search_one_way_fares(
        origin="del",
        destination="bom",
        departure_date="2026-12-20",
        adults=2,
        cabin_class="economy",
    )

    assert captured["method"] == "POST"
    assert captured["url"] == "https://ignav.com/api/fares/one-way"
    assert captured["api_key"] == "secret-mock-key"
    assert captured["content_type"] == "application/json"
    assert captured["body"] == {
        "origin": "DEL",
        "destination": "BOM",
        "departure_date": "2026-12-20",
        "market": "IN",
        "adults": 2,
        "cabin_class": "economy",
    }
    assert len(res["itineraries"]) == 1


def test_ignav_invalid_response_structure_raises():
    def handler(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"unexpected": "schema"})

    client = IgnavClient(
        settings=_settings_with_key("secret-mock-key"),
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(IgnavResponseError, match="missing expected 'itineraries' list"):
        client.search_one_way_fares(
            origin="DEL", destination="BOM", departure_date="2026-12-20"
        )


def test_ignav_http_errors_401_and_429():
    def handler_401(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            401, json={"error": {"code": "invalid_api_key", "message": "Invalid key"}}
        )

    client_401 = IgnavClient(
        settings=_settings_with_key("bad-key"),
        transport=httpx.MockTransport(handler_401),
    )
    with pytest.raises(IgnavAPIError) as exc_401:
        client_401.search_one_way_fares(
            origin="DEL", destination="BOM", departure_date="2026-12-20"
        )
    assert exc_401.value.http_status == 401
    assert exc_401.value.error_code == "invalid_api_key"

    def handler_429(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            429,
            json={
                "error": {
                    "code": "monthly_spend_limit_reached",
                    "message": "Spend limit reached",
                }
            },
        )

    client_429 = IgnavClient(
        settings=_settings_with_key("valid-key"),
        transport=httpx.MockTransport(handler_429),
    )
    with pytest.raises(IgnavAPIError) as exc_429:
        client_429.search_one_way_fares(
            origin="DEL", destination="BOM", departure_date="2026-12-20"
        )
    assert exc_429.value.http_status == 429
    assert exc_429.value.error_code == "monthly_spend_limit_reached"


def test_ignav_retry_on_424_and_timeout_handling():
    attempts = 0

    def handler_424_then_ok(_request: httpx.Request) -> httpx.Response:
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            return httpx.Response(
                424,
                json={
                    "error": {
                        "code": "unable_to_complete_request",
                        "message": "Upstream timeout",
                    }
                },
            )
        return httpx.Response(200, json={"itineraries": []})

    client = IgnavClient(
        settings=_settings_with_key("valid-key", max_retries=1),
        transport=httpx.MockTransport(handler_424_then_ok),
    )
    res = client.search_one_way_fares(
        origin="DEL", destination="BOM", departure_date="2026-12-20"
    )
    assert attempts == 2
    assert res["itineraries"] == []

    def handler_timeout(_request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    client_timeout = IgnavClient(
        settings=_settings_with_key("valid-key", max_retries=1),
        transport=httpx.MockTransport(handler_timeout),
    )
    with pytest.raises(IgnavAPIError) as exc_t:
        client_timeout.search_one_way_fares(
            origin="DEL", destination="BOM", departure_date="2026-12-20"
        )
    assert exc_t.value.error_code == "timeout"
