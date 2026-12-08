# Mandi Mitra — Automated Test & Verification Report

## 1. Backend Automated Tests (`pytest`)

**Command:** `python -m pytest -v` (executed in `backend/`)  
**Observed Result:** **13 passed in 16.73s** (0 failed, 0 skipped)

| Test Case | Scope Covered | Status |
| :--- | :--- | :---: |
| `test_standardize_columns_mapping_and_missing` | Flexible CSV/XLSX header mapping, Tonnes-to-Quintals unit conversion, missing required column detection | PASSED |
| `test_cleaning_duplicates_invalid_prices_outliers_dates_and_gaps` | Duplicate removal, bad date rejection, negative price rejection, negative arrival nulling, past-only Hampel/MAD & crop-bound outlier flagging, Sunday vs weekday missing classification, short 1-day gap imputation (`is_imputed=True`), long 4-day gap non-fabrication | PASSED |
| `test_csv_import_validation_failure` | Rejects missing required columns and unsupported file extensions with clear `ValueError` | PASSED |
| `test_api_timeout_and_failure_handling` | Verifies `CEDAConnector`, `DataGovInConnector`, and `NASAPowerConnector` degrade gracefully on HTTP timeouts without crashing | PASSED |
| `test_no_future_data_leakage_in_features` | Perturbs future observations `t > 139` and verifies all engineered features at `t <= 139` remain bit-for-bit identical | PASSED |
| `test_forecasting_horizons_baselines_and_insufficient_history` | Evaluates 7/14/21/28-day horizons, checks `P10 <= P50 <= P90`, checks `UP/DOWN/STABLE` direction (`±2.5%`), checks `Persistence`, `SeasonalNaive`, `Statsmodels_ETS`, `Statsmodels_ARIMA`, `signals_used`, and verifies <60 obs returns `INSUFFICIENT_DATA` | PASSED |
| `test_financial_formulas_and_break_even_exactness` | Verifies transport cost per quintal, `compute_sell_today_net`, `compute_wait_net`, and exact algebraic consistency of `compute_break_even_future_price` | PASSED |
| `test_tomato_perishability_invariant_even_with_bullish_forecast` | Ensures Tomato never recommends multi-week waiting/storage even when 14–28d forecast is strongly bullish | PASSED |
| `test_urgency_immediate_never_recommends_wait` | Ensures immediate cash urgency strictly prevents recommending `WAIT` | PASSED |
| `test_onion_wait_and_partial_sell_calculation` | Verifies `WAIT` / `PARTIAL SELL`, `option_differences`, and exact 50/50 split arithmetic when storage & upside support it | PASSED |
| `test_groundnut_moisture_safety_invariants` | Verifies `unknown` moisture triggers `CHECK MOISTURE` and excess moisture (`12.5%`) triggers `DRY FIRST` | PASSED |
| `test_haversine_sanity` | Verifies Kurnool–Adoni great-circle distance sanity (`75–95 km`) | PASSED |
| `test_fastapi_endpoints` | End-to-end FastAPI `TestClient` checks on `/api/health`, `/api/market/filters`, `/api/market/prices`, `/api/forecast` sparse series, `/api/advisory/scenarios`, and `/api/data/upload` | PASSED |

---

## 2. Frontend Automated Tests & Production Build (`vitest` & `vite build`)

**Commands:** `npm.cmd test` and `npm.cmd run build` (executed in `frontend/`)  
**Observed Result:** **7 passed (7)** in Vitest (`2.62s` test execution) and TypeScript + Vite production bundle built cleanly (`✓ built in 3.63s`).

| Test Case | Scope Covered | Status |
| :--- | :--- | :---: |
| `renders farmer-friendly Home dashboard, 5 key questions, and Telugu switcher` | Farmer 5-question Home cards, chart legends, global `English` / `తెలుగు` UI translation toggle | PASSED |
| `renders Best Mandi Finder page and ranks net return over raw rate` | `/compare` Net Return ranking, cost comparison breakdown, mobile/desktop table logic | PASSED |
| `renders Sell or Wait Advisory form, validation, and Telugu/English SMS toggle` | Plain-English farmer inputs, `<=0` quantity validation error, Telugu/English SMS toggle | PASSED |
| `navigates to Reports page and displays connected sources` | Reports page rendering and API connection status badges (`CONNECTED`) | PASSED |
| `renders Price Forecast 14/21/28-day cards and handles insufficient data state` | 14/21/28-day Simple Farmer View, Technical Accuracy tab (`SeasonalNaive`), sparse data guard | PASSED |
| `handles API errors gracefully on Home Dashboard` | Actionable error banner with retry button on HTTP 500 | PASSED |
| `renders Today's Market Price, Crop & Storage, and Weather & Arrivals routes cleanly` | `/explorer`, `/crops`, and `/weather` rendering and state/crop data flows | PASSED |

---

## 3. One-Command Update Pipeline & Latest Recommendations

- **Update Pipeline (`python run_update.py --retrain`):** Exit code `0`, `warnings: []` (`3m05s` update + retrain).
  - `data.gov.in`: **CONNECTED** (`16,662` live daily API records dated `2026-12-08` + `83.57M` historical archive HTTP 200; `266` deduplicated `VERIFIED_SOURCE_DATA` rows across AP & MH ingested into `cleaned_mandi_prices.csv`).
  - NASA POWER: **CONNECTED** (**9,682** total daily weather records across **13 mandis** in Andhra Pradesh & Maharashtra up to `2026-12-05`, merged with `weather_rainfall.csv`).
  - CEDA Agmarknet: Configured (`backend/.env` Bearer JWT verified HTTP 200 on live schema); `RATE_LIMITED` (`40 req/hour` cooldown) during automated refresh and handled gracefully without crashing or blocking the pipeline.
  - Cleaning Pipeline: `25,420` raw rows -> `25,121` actual observations + `2,968` short-gap imputed rows = `28,089` total cleaned rows (`DOWNLOADED_SOURCE_DATA`: `16,934`; `SIMULATED_DEMO_DATA`: `10,889`; `VERIFIED_SOURCE_DATA`: `266`), `283` duplicates removed, `178` outliers flagged, data quality score `95.4%`.
  - Forecasting & Recommendations: `298` series processed (`114` evaluation rows across `38` eligible pairs; single-day `data.gov.in` APMCs properly guarded as `INSUFFICIENT_DATA`), `45` economic backtest cases evaluated (`+₹145.46/q` mean gain over origin).

---

## 4. Browser Verification Status

- Automated Chrome DevTools MCP verification could not attach in this environment because Chrome remote debugging (`DevToolsActivePort` in `C:\Users\ujwal\AppData\Local\Google\Chrome\User Data\DevToolsActivePort`) was not enabled on the host browser. Frontend behavior was verified through Vitest component/integration tests (mocked `fetch`) and a full TypeScript + Vite production build (`tsc -b && vite build`).
