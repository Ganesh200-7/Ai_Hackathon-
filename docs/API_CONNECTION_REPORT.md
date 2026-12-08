# Mandi Mitra — External API Connection Test Report

## Summary

| Provider | Key Env Variable | Auth Method (Verified) | Endpoint Tested | Result |
| :--- | :--- | :--- | :--- | :--- |
| **NASA POWER** | *(None required)* | Public GET | `GET /api/temporal/daily/point` | **CONNECTED (HTTP 200)** — 13 mandis synced |
| **CEDA Agmarknet** | `CEDA_API_KEY` | `Authorization: Bearer <JWT>` | `GET /v1/agmarknet/commodities`, `/geographies`, `POST /markets`, `/prices`, `/quantities` | **CONFIGURED & VERIFIED (HTTP 200)**; currently in `RATE_LIMITED` (`40;w=3600`) cooldown with graceful fallback |
| **data.gov.in** | `DATA_GOV_IN_API_KEY` | Query `?api-key=<KEY>` + browser `User-Agent` | `GET /resource/9ef84268-...` & `/resource/35985678-...` | **CONNECTED (HTTP 200)** — `16,662` daily (`2026-12-08`), `83.57M` archive rows |

---

## Detailed Provider Results

### 1. CEDA Agri-Market Data API
- **Official Docs:** https://api.ceda.ashoka.edu.in/documentation/
- **Registration URL:** https://api.ceda.ashoka.edu.in/
- **Key Variable:** `CEDA_API_KEY` (configured locally inside gitignored `backend/.env`)
- **Authentication Method Verified:** Inspected `swagger-ui-init.js` directly (`Authorization: Bearer <CEDA_API_KEY>`).
- **Live Schema & Data Verification Date:** 2026-12-08
- **Endpoints Tested & Live Schema Verified:**
  - `GET /v1/agmarknet/commodities` -> HTTP `200 OK` (`453` commodities inside `output.data`)
  - `GET /v1/agmarknet/geographies` -> HTTP `200 OK` (flat district list inside `output.data`)
  - `POST /v1/agmarknet/prices` & `POST /v1/agmarknet/quantities` -> HTTP `200 OK` (observed `Tomato` 1,953 AP pilot rows and `Onion` 580 AP pilot rows across `2024-01-02` to `2025-10-30`; quantities converted from metric tonnes `× 10.0` to quintals).
- **Rate-Limit Discovery & Handling:** CEDA response headers returned `RateLimit-Policy: 40;w=3600` (`40 requests/hour`). Full multi-year district probes triggered HTTP `429 Too Many Requests` (`Retry-After: 2924`). `CEDAConnector` now caches metadata (`ceda_meta_cache.json`), batches district IDs per query (~14 requests for full pilot refresh), checks `Retry-After` without stalling, and fails gracefully to local/fallback data during cooldown.

### 2. data.gov.in AGMARKNET Resources
- **Official Site:** https://data.gov.in/
- **Key Variable:** `DATA_GOV_IN_API_KEY` (configured locally inside gitignored `backend/.env`)
- **Authentication Method:** Query parameter `api-key` plus standard browser `Accept: application/json` & `User-Agent` headers (required so `api.data.gov.in` does not drop/timeout default `python-requests` User-Agent requests).
- **Endpoints Verified Live (`2026-12-08`):**
  - `https://api.data.gov.in/resource/9ef84268-d588-465a-a308-a864a43d0070` -> **HTTP `200 OK`** (`16,662` live daily records dated `08/12/2026`; `2,551` in Andhra Pradesh, `1,154` in Maharashtra; `266` deduplicated `VERIFIED_SOURCE_DATA` supported crop rows ingested into `cleaned_mandi_prices.csv` including `Guntur Dry Chilli ₹24,500`, `Nashik Onion ₹3,000`, `Pune Onion ₹2,750`, `Pune Potato ₹1,300`, `Pune Tomato ₹1,000`).
  - `https://api.data.gov.in/resource/35985678-0d79-46b4-9ed6-6f13308a1d24` -> **HTTP `200 OK`** (`83,578,179` historical archive records; `1,552,701` in Andhra Pradesh, `520,552` in Maharashtra; connector maps TitleCase `Min_Price`/`Max_Price`/`Modal_Price`).
- **Status:** **CONNECTED** (`data.gov.in` daily prices verified and consolidated cleanly alongside historical files).

### 3. NASA POWER Agroclimatology API
- **Official Docs:** https://power.larc.nasa.gov/docs/services/api/temporal/daily/
- **Key Variable:** None required (`NASA_POWER_BASE_URL` defaults to `https://power.larc.nasa.gov/api/temporal/daily/point`)
- **Parameters Verified:** `PRECTOTCORR`, `T2M`, `T2M_MAX`, `T2M_MIN`, `RH2M` with `community=AG&format=JSON`
- **Test Date:** 2026-12-08
- **Observed HTTP Status:** `200 OK`
- **Observation Lag Behaviour Verified:** Recent 2–3 days prior to current UTC date return `-999.0` sentinel fill values; connector filters all values `<= -900.0` automatically.
- **Data Cached Locally:** All **13 mandis** (9 Andhra Pradesh + 4 Maharashtra: `Ahmednagar`, `Nashik`, `Pune`, `Satara`) synced via NASA POWER in `backend/data/raw/weather/*.json` and consolidated with user `weather_rainfall.csv` into `backend/data/processed/weather_daily.csv` (**9,682** total daily records through `2026-12-05`).
- **Known Limitations:** Historical observations only — never used or displayed as future weather forecasts.
