# System Architecture

**Project:** Real-Time Airfare Price Index for India (SIH26056 — MoSPI)  
**Course:** CSE-276 CA1

## High-Level Component Architecture

```text
┌─────────────────────────────────────────────────────────────────────────┐
│                     Frontend (React + TypeScript + Vite)                │
│  Overview | Route Analysis | Index Analysis | Data Collection | Quality │
│  Outlier Sensitivity | Methodology  (Recharts + Tailwind + Lucide)      │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ HTTP/JSON (/api/*)
┌───────────────────────────────────▼─────────────────────────────────────┐
│                        FastAPI REST Backend                             │
│  Routers: health, routes, collection, observations, cleaning, analytics │
├───────────────────────────────┬─────────────────────────────────────────┤
│  Data Collection Services     │  Statistical & Analytics Engine         │
│  • IgnavClient (HTTPX)        │  • Cleaning Pipeline (Pandas/NumPy)     │
│  • CSV Import Service         │  • IQR & MAD Outlier Detection          │
│  • Synthetic Benchmark Gen.   │  • Arithmetic Mean & Jevons Index       │
├───────────────────────────────┴─────────────────────────────────────────┤
│                     SQLAlchemy ORM + SQLite Database                    │
│  data_sources | routes | collection_attempts | fare_observations        │
│  data_cleaning_runs | index_calculations                                │
└───────────────────────────────────┬─────────────────────────────────────┘
                                    │ HTTPS POST (X-Api-Key from .env)
┌───────────────────────────────────▼─────────────────────────────────────┐
│               External Provider: Ignav Flight Prices API                │
│               https://ignav.com/api/fares/one-way (market=IN)           │
└─────────────────────────────────────────────────────────────────────────┘
```

## Key Architectural Principles

1. **Strict Source Isolation:** Observations from the Ignav API (`source_type='api'`), CSV imports (`source_type='csv'`), and Synthetic Benchmarks (`source_type='synthetic'`, `is_synthetic=True`) are never silently combined.
2. **Auditability:** Raw API JSON payloads and CSV rows are preserved in `fare_observations.raw_api_response` and `collection_attempts.raw_response_json`. Data cleaning never deletes raw observations; it tags `validity_status` and `exclusion_reason`.
3. **Credential Security:** `IGNAV_API_KEY` is read strictly from `.env` / environment variables via `pydantic-settings` and never returned in API responses, frontend code, or logs.
4. **Quota Protection:** Ignav calls are executed strictly on-demand via user-triggered requests, with SHA-256 duplicate detection and limited backoff retries only on transient errors (`424`, `5xx`, timeouts).
