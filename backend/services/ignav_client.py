"""Ignav Flight Prices API client (https://ignav.com/docs)."""

from __future__ import annotations

import logging
import time
from typing import Any, Dict, Optional

import httpx

from backend.config import Settings, get_settings

logger = logging.getLogger("airfare_index.ignav_client")


class IgnavConfigError(RuntimeError):
    """Raised when IGNAV_API_KEY is missing or still set to the placeholder."""


class IgnavAPIError(RuntimeError):
    """Raised when the Ignav API returns an HTTP error or transport failure."""

    def __init__(
        self,
        message: str,
        *,
        http_status: Optional[int] = None,
        error_code: Optional[str] = None,
    ) -> None:
        super().__init__(message)
        self.http_status = http_status
        self.error_code = error_code


class IgnavResponseError(RuntimeError):
    """Raised when the Ignav API returns malformed JSON or an unexpected schema."""


def _extract_error_details(response: httpx.Response) -> tuple[str, Optional[str]]:
    """Extract Ignav standardized error payload {error: {code, message}} safely."""
    try:
        data = response.json()
        if isinstance(data, dict):
            err_obj = data.get("error")
            if isinstance(err_obj, dict):
                code = err_obj.get("code")
                msg = err_obj.get("message")
                if msg:
                    return str(msg), str(code) if code else None
            if "message" in data:
                return str(data["message"]), str(data.get("code")) if data.get("code") else None
    except Exception:
        pass
    return f"Ignav API returned HTTP {response.status_code}.", None


class IgnavClient:
    """HTTP client for Ignav POST /api/fares/one-way endpoint."""

    RETRYABLE_STATUS_CODES = {424, 500, 502, 503, 504}
    NON_RETRYABLE_STATUS_CODES = {400, 401, 402, 403, 404, 422, 429}

    def __init__(
        self,
        settings: Optional[Settings] = None,
        transport: Optional[httpx.BaseTransport] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.transport = transport

    def validate_api_key(self) -> str:
        """Ensure IGNAV_API_KEY is present and not the placeholder string."""
        if not self.settings.is_ignav_key_configured():
            raise IgnavConfigError(
                "Ignav API key is missing or still set to the placeholder. "
                "Please set IGNAV_API_KEY in your root .env file before collecting live data."
            )
        return self.settings.ignav_api_key.strip()

    @staticmethod
    def build_one_way_payload(
        *,
        origin: str,
        destination: str,
        departure_date: str,
        adults: int = 1,
        cabin_class: str = "economy",
        market: str = "IN",
    ) -> Dict[str, Any]:
        """Construct request payload matching official Ignav one-way endpoint docs."""
        return {
            "origin": origin.strip().upper(),
            "destination": destination.strip().upper(),
            "departure_date": departure_date,
            "market": market.strip().upper(),
            "adults": int(adults),
            "cabin_class": cabin_class,
        }

    def search_one_way_fares(
        self,
        *,
        origin: str,
        destination: str,
        departure_date: str,
        adults: int = 1,
        cabin_class: str = "economy",
        market: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Send POST request to Ignav one-way flight prices API with limited retries."""
        api_key = self.validate_api_key()
        selected_market = (market or self.settings.ignav_default_market or "IN").strip().upper()
        payload = self.build_one_way_payload(
            origin=origin,
            destination=destination,
            departure_date=departure_date,
            adults=adults,
            cabin_class=cabin_class,
            market=selected_market,
        )

        headers = {
            "X-Api-Key": api_key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        }

        max_attempts = max(1, 1 + int(self.settings.ignav_max_retries))
        last_error: Optional[Exception] = None

        with httpx.Client(
            timeout=self.settings.ignav_timeout_seconds,
            transport=self.transport,
        ) as client:
            for attempt in range(1, max_attempts + 1):
                try:
                    logger.info(
                        "Requesting Ignav one-way fares route=%s-%s date=%s market=%s attempt=%d/%d",
                        payload["origin"],
                        payload["destination"],
                        payload["departure_date"],
                        payload["market"],
                        attempt,
                        max_attempts,
                    )
                    response = client.post(
                        self.settings.ignav_base_url,
                        headers=headers,
                        json=payload,
                    )
                except httpx.TimeoutException as exc:
                    last_error = IgnavAPIError(
                        f"Ignav API request timed out after {self.settings.ignav_timeout_seconds}s.",
                        http_status=None,
                        error_code="timeout",
                    )
                    logger.warning("Ignav request timeout on attempt %d: %s", attempt, type(exc).__name__)
                    if attempt < max_attempts:
                        time.sleep(0.4 * attempt)
                        continue
                    raise last_error from exc
                except httpx.RequestError as exc:
                    last_error = IgnavAPIError(
                        "Network error while contacting Ignav API.",
                        http_status=None,
                        error_code="network_error",
                    )
                    logger.warning("Ignav transport error on attempt %d: %s", attempt, type(exc).__name__)
                    if attempt < max_attempts:
                        time.sleep(0.4 * attempt)
                        continue
                    raise last_error from exc

                if response.status_code == 200:
                    try:
                        body = response.json()
                    except ValueError as exc:
                        raise IgnavResponseError(
                            "Ignav API returned invalid JSON payload."
                        ) from exc

                    if not isinstance(body, dict) or not isinstance(body.get("itineraries"), list):
                        raise IgnavResponseError(
                            "Ignav API response is missing expected 'itineraries' list."
                        )
                    return body

                err_message, err_code = _extract_error_details(response)

                if response.status_code in (401, 403):
                    raise IgnavAPIError(
                        f"Ignav authentication failed: {err_message}",
                        http_status=response.status_code,
                        error_code=err_code or "authentication_error",
                    )
                if response.status_code == 402:
                    raise IgnavAPIError(
                        f"Ignav billing/credit required: {err_message}",
                        http_status=402,
                        error_code=err_code or "billing_required",
                    )
                if response.status_code == 429:
                    # Respect Ignav guidance: do not blindly retry monthly_spend_limit_reached
                    raise IgnavAPIError(
                        f"Ignav rate or spend limit reached: {err_message}",
                        http_status=429,
                        error_code=err_code or "rate_limit_exceeded",
                    )
                if response.status_code in self.NON_RETRYABLE_STATUS_CODES:
                    raise IgnavAPIError(
                        err_message,
                        http_status=response.status_code,
                        error_code=err_code or f"http_{response.status_code}",
                    )
                if response.status_code in self.RETRYABLE_STATUS_CODES:
                    last_error = IgnavAPIError(
                        err_message,
                        http_status=response.status_code,
                        error_code=err_code or f"http_{response.status_code}",
                    )
                    if attempt < max_attempts:
                        time.sleep(0.5 * attempt)
                        continue
                    raise last_error

                raise IgnavAPIError(
                    err_message,
                    http_status=response.status_code,
                    error_code=err_code or f"http_{response.status_code}",
                )

        if last_error:
            raise last_error
        raise IgnavAPIError("Ignav API request failed unexpectedly.")
