# Real-Time Airfare Price Index for India (SIH26056 — MoSPI)

**Course:** CSE-276 CA1  
**Problem Statement ID:** SIH26056  
**Organization:** Ministry of Statistics and Programme Implementation (MoSPI)  
**External Airfare Provider:** Ignav Flight Prices API (`https://ignav.com/docs`)

---

## 1. Project Overview & Problem Statement

Airfares exhibit high short-term volatility across booking horizons, routes, and carriers, making manual price collection impractical for official Consumer Price Index (CPI) compilation. This project implements an end-to-end prototype that collects Indian domestic airfare quotes on demand via the **Ignav Flight Prices API** (with isolated CSV import and Synthetic Benchmark support), audits and cleans fare observations using **IQR** and **MAD** statistical methods, computes **Arithmetic Mean** and **Jevons** price indices, and visualizes results in an interactive analytics dashboard.

> **Academic Integrity Notice:** This prototype queries the structured Ignav Flight Prices API rather than scraping airline websites directly. Live API data, CSV imports, and Synthetic Benchmark datasets are strictly isolated in both the database and analytics engine.

---

## 2. Key Features

- **Ignav Flight Prices API Integration (`POST https://ignav.com/api/fares/one-way`):**
  - Authenticated via `X-Api-Key` loaded securely from `.env`
  - Uses India market (`market="IN"`) for INR pricing
  - Respects Ignav's 30-minute upstream caching policy (`observed_at` UTC tracking)
  - Input validation, timeout handling, duplicate SHA-256 fingerprint detection, and limited exponential backoff retries on transient errors (`424`, `5xx`, timeouts)
- **Strict Source Separation:** Live API (`api`), CSV (`csv`), and Synthetic Benchmark (`synthetic`, `is_synthetic=True`) are never silently combined.
- **Indian Domestic Route Management:** Pre-seeded with 10 major Indian routes (`DEL-BOM`, `BOM-BLR`, `DEL-BLR`, `BLR-HYD`, `DEL-HYD`, `BOM-GOA`, `DEL-MAA`, `CCU-DEL`, `HYD-MAA`, `BLR-MAA`); supports adding, editing, activating, and deactivating routes without duplicates.
- **Auditable Data Cleaning Pipeline:** Preserves all raw rows while flagging missing values, invalid fares, currency mismatches, duplicates, Tukey **IQR** outliers, and **MAD** outliers.
- **CPI Price Index Engine:** Computes **Arithmetic Mean Index**, matched-route **Jevons Index**, monthly trends, percentage changes, route contributions, and **IQR vs. MAD Outlier Sensitivity**.
- **7-Page Interactive React Dashboard:** Overview Dashboard, Route Analysis, Index Analysis, Data Collection, Data Quality, Outlier Sensitivity, and Methodology.

---

## 3. Technology Stack

- **Backend:** Python 3.13, FastAPI, SQLAlchemy 2.x, SQLite, Pydantic v2, Pandas, NumPy, HTTPX
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons
- **Testing:** Pytest, `httpx.MockTransport` (no live API quota consumed during tests), Vitest, React Testing Library

---

## 4. Architecture & Database Design

Detailed documentation is available in [`docs/`](docs/):
- [`docs/architecture.md`](docs/architecture.md) — System architecture & component boundaries
- [`docs/database_schema.md`](docs/database_schema.md) — 6 relational SQLite tables (`data_sources`, `routes`, `collection_attempts`, `fare_observations`, `data_cleaning_runs`, `index_calculations`)
- [`docs/api_reference.md`](docs/api_reference.md) — REST endpoints and Swagger docs (`/docs`)
- [`docs/data_collection_workflow.md`](docs/data_collection_workflow.md) — Ignav request lifecycle, error handling, and 30-minute reuse caveats
- [`docs/methodology.md`](docs/methodology.md) — IQR, MAD, Arithmetic Mean Index, and Jevons Index formulas

---

## 5. Installation & Configuration

### Step 1: Configure Your Ignav API Key in `.env`
A root-level `.env` file has been created with a placeholder:
```env
IGNAV_API_KEY=PASTE_YOUR_IGNAV_API_KEY_HERE
```
Open `.env` in a text editor and replace `PASTE_YOUR_IGNAV_API_KEY_HERE` with your personal Ignav API key. Never commit `.env` to version control (it is listed in `.gitignore`).

### Step 2: Install Backend Dependencies
```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Step 3: Install Frontend Dependencies
```powershell
cd frontend
npm.cmd install
```

---

## 6. Running the Application

### Start Backend (FastAPI + Swagger UI)
From the project root:
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload --port 8000
```
- API Root: `http://127.0.0.1:8000/`
- Swagger UI: `http://127.0.0.1:8000/docs`

### Start Frontend (Vite Dev Server)
From `frontend/`:
```powershell
npm.cmd run dev
```
- Dashboard URL: `http://localhost:5173/` (Vite proxies `/api/*` to `http://127.0.0.1:8000`).

---

## 7. Data Collection & Analysis Workflows

1. **Collect Live Ignav Data:** Open **Data Collection**, select Origin (e.g., `DEL`), Destination (e.g., `BOM`), Departure Date, Passengers, and Cabin Class, then click **Collect Flights**. Queries are strictly on-demand to preserve your free request allowance.
2. **Import CSV Data:** Upload a UTF-8 `.csv` matching `data/sample/sample_indian_airfares.csv`. Stored under `source_type="csv"`.
3. **Generate Synthetic Benchmark Data:** Use the **Synthetic Benchmark Generator** card to test multi-month CPI formulas and outlier cleaning without consuming Ignav API requests. Switch the header **Data Scope** selector to **Synthetic Benchmark** to inspect isolated synthetic metrics.

---

## 8. Running Automated Tests

All backend tests use mocked HTTP responses (`httpx.MockTransport` / `unittest.mock`) and temporary SQLite databases, so **zero real Ignav API requests are consumed during testing**.

### Backend Tests (Pytest)
```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

### Frontend Tests & Production Build
From `frontend/`:
```powershell
npm.cmd test
npm.cmd run build
```

---

## 9. Known Limitations

- **Upstream 30-Minute Fare Reuse:** Ignav documents that returned fares may be reused/cached for up to 30 minutes; `observed_at_utc` records the upstream observation time.
- **Carrier & Route Coverage:** Ignav does not guarantee full coverage of every Indian domestic airline or regional airport on every travel date.
- **Single-Query On-Demand Design:** No background scheduler polls Ignav continuously, avoiding unintended consumption of free API quota.
- **Insufficient Multi-Month Real Data:** Until observations span at least two distinct calendar months with overlapping routes, the system transparently reports `N/A` and lists the data gap rather than fabricating index values.
