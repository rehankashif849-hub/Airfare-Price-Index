# Database Schema Documentation

The relational SQLite database (`data/airfare_index.db`) enforces foreign keys (`PRAGMA foreign_keys=ON`) and models six core tables:

## 1. `data_sources`
Tracks registered data origins:
- `ignav_api` (`source_type='api'`)
- `csv_import` (`source_type='csv'`)
- `synthetic_benchmark` (`source_type='synthetic'`)

## 2. `routes`
Stores Indian domestic airport corridors (seeded with 10 standard routes including `DEL-BOM`, `BOM-BLR`, `DEL-BLR`, `BLR-HYD`, `DEL-HYD`, `BOM-GOA`, `DEL-MAA`, `CCU-DEL`, `HYD-MAA`, `BLR-MAA`).
- Unique constraints on `route_code` and `(origin_airport, destination_airport)`
- Check constraint preventing identical origin and destination airports
- Supports `is_active` toggling

## 3. `collection_attempts`
Audit log of every Ignav API request, CSV import batch, or synthetic generation run:
- `data_source_id` (FK → `data_sources.id`)
- `route_id` (FK → `routes.id`, nullable for batch imports)
- Request metadata (`origin_airport`, `destination_airport`, `travel_date`, `passengers`, `cabin_class`, `market`)
- Outcome (`status`: `success` | `empty` | `error`, `http_status`, `error_code`, `error_message`)
- Counts (`offers_found`, `observations_saved`, `duplicates_skipped`, `invalid_skipped`)
- `observed_at_utc`, `request_payload_json`, `raw_response_json`, timestamps

## 4. `fare_observations`
Individual airfare records with full provenance and cleaning state:
- Foreign keys: `data_source_id`, `route_id`, `collection_attempt_id`
- Flight & Route: `airline`, `flight_number`, `origin_airport`, `destination_airport`, `route_code`, `origin_city`, `destination_city`, `travel_date`, `departure_time`, `arrival_time`
- Pricing: `fare_amount`, `currency`, `stops`, `cabin_class`, `passengers`
- Provenance: `source_name`, `source_type`, `external_offer_id`, `observed_at_utc`, `retrieval_timestamp`, `raw_api_response`, `is_synthetic`
- Cleaning & Audit: `validity_status`, `cleaning_status`, `exclusion_reason`, `fingerprint` (SHA-256 index)

## 5. `data_cleaning_runs`
Historical record of each execution of the preprocessing & IQR/MAD outlier pipeline:
- `source_scope`, `total_checked`, `valid_count`, `invalid_count`, `missing_value_count`, `duplicate_count`
- `outlier_iqr_count`, `outlier_mad_count`, `iqr_lower_bound`, `iqr_upper_bound`, `mad_median`, `mad_value`, `mad_lower_bound`, `mad_upper_bound`
- `exclusion_summary_json`, `run_notes`, `executed_at`

## 6. `index_calculations`
Persisted index snapshots:
- `source_scope`, `base_period`, `comparison_period`, `outlier_filter_mode`
- `arithmetic_mean_index`, `jevons_index`, `base_mean_fare`, `comparison_mean_fare`
- `percentage_change_mean`, `percentage_change_jevons`, `matched_routes_count`
- `route_breakdown_json`, `monthly_trend_json`, `limitations_notes`, `calculated_at`
