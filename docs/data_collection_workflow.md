# Data Collection Workflow (Ignav Flight Prices API)

## Overview
Rather than brittle HTML scraping of airline websites, this system integrates with the **Ignav Flight Prices API** (`https://ignav.com/docs`) as its primary structured airfare data source.

## Step-by-Step Request Lifecycle

1. **User Input Validation:** The Data Collection page validates `origin_airport` (3-letter IATA), `destination_airport` (distinct 3-letter IATA), `departure_date` (`YYYY-MM-DD`), `passengers` (`1–9`), and `cabin_class` (`economy`, `premium_economy`, `business`, `first`).
2. **Credential Verification:** `IgnavClient.validate_api_key()` reads `IGNAV_API_KEY` from `.env`. If missing or still equal to `PASTE_YOUR_IGNAV_API_KEY_HERE`, an `IgnavConfigError` is raised before any network call.
3. **API Request:** Sends `POST https://ignav.com/api/fares/one-way` with headers `X-Api-Key` and `Content-Type: application/json`, and `market: "IN"` for localized INR pricing.
4. **Error & Retry Policy:**
   - `401`/`403` (Authentication), `402` (`billing_required`), `429` (`monthly_spend_limit_reached`), and `4xx` (`unsupported_search`) fail immediately without wasting retries.
   - `424` (`unable_to_complete_request`), `5xx`, and network timeouts use limited exponential backoff retries (up to `IGNAV_MAX_RETRIES`).
5. **Strict Parsing (No Fabrication):**
   - Extracts `price.amount` and `price.currency`. Offers missing a positive finite fare or currency are counted as `invalid_skipped` and not persisted.
   - Extracts `outbound.carrier`, segment `marketing_carrier_code` + `flight_number`, `departure_time_local`/`utc`, `arrival_time_local`/`utc`, and computes `stops = len(segments) - 1` when segments are present. Missing fields remain `NULL`.
6. **Freshness & 30-Minute Reuse Caveat:** Ignav documents that fare search responses may be cached/reused upstream for up to 30 minutes. The API's `observed_at` UTC timestamp is preserved in `observed_at_utc`.
7. **Duplicate Detection & Raw Preservation:** Computes a SHA-256 fingerprint over canonical fare attributes to avoid duplicate inserts, and stores the full raw itinerary JSON alongside the `CollectionAttempt` record.
