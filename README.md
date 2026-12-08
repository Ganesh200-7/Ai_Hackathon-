# Mandi Mitra

**AI-Powered Agricultural Commodity Price Forecasting & Farmer Market Advisory**  
*Smart India Hackathon Internal Hackathon — PS-19 | Theme 5: Public Services, Agriculture & Sustainability*

Mandi Mitra helps farmers move beyond raw mandi price tables by comparing **estimated net financial realisation** across realistic selling choices:

1. **Sell Now** at the local/origin mandi today
2. **Sell at Another Mandi** today after estimated transport, loading/unloading, handling, transit loss, and mandi fees
3. **Wait** for a supported 7/14/21/28-day horizon (strictly gated by crop perishability, storage availability, moisture safety, and cash urgency)
4. **Partial Sell** (50% today + 50% stored) to balance cash flow and price upside

> **Core Product Principle:** Mandi Mitra never guarantees higher income or presents uncertain statistical forecasts as confirmed future prices.

---

## Key Features

- **Real External Data Connectors + Safe Fallbacks:**
  - **CEDA Agmarknet API** (`https://api.ceda.ashoka.edu.in/v1`, Bearer JWT auth) for historical mandi prices and arrival quantities.
  - **data.gov.in** (`9ef84268-d588-465a-a308-a864a43d0070` & `35985678-0d79-46b4-9ed6-6f13308a1d24`) with independent resource availability checks and CSV/XLSX fallback.
  - **NASA POWER Daily Agroclimatology API** (`https://power.larc.nasa.gov/api/temporal/daily/point`, no API key required) for cached historical rainfall, temperature, and humidity (never presented as future weather forecasts).
  - **CSV / XLSX Dataset Importer** with flexible column-name mapping and strict schema validation.
  - **Clearly Labelled Fallback Mode** (`SIMULATED_DEMO_DATA` vs `VERIFIED_SOURCE_DATA` vs `USER_UPLOADED_DATA`).
- **12-Step Data Processing Pipeline (`data_service.py`):**
  - Preserves raw files unchanged, keeps **Dry Chilli** and **Fresh Green Chilli** strictly separate, deduplicates records, flags price anomalies with a strictly past-only rolling Hampel/MAD filter, tracks missing reporting days, and imputes only short 1–2 day gaps (`is_imputed=True`, excluded from evaluation).
- **CPU-Compatible Forecasting Engine (`models/forecasting.py`):**
  - Direct multi-horizon forecasting (`7`, `14`, `21`, `28` days) with chronological train/validation/test splits and horizon gap (zero future leakage).
  - Compares baselines (`Persistence`, `MovingAverage_14d`, `SeasonalNaive`) and classical statistical models (`Statsmodels_ETS`, `Statsmodels_ARIMA`) against ML models (`Ridge`, `GradientBoosting` / optional `LightGBM`) and automatically keeps a baseline whenever ML does not beat validation baselines.
  - Ablation testing comparing **Model A (Price only)**, **Model B (Price + Weather)**, and **Model C (Price + Weather + Arrivals)**.
  - Empirical out-of-sample residual calibration for `P10 / P50 / P90` intervals and multi-factor confidence (`HIGH` / `MEDIUM` / `LOW` / `UNAVAILABLE`).
- **Perishability- & Moisture-Aware Farmer Decision Engine (`advisory_service.py`):**
  - Calculates net per quintal, complete lot value, and exact break-even price.
  - Blocks multi-week storage for highly perishable crops like **Tomato** and **Fresh Green Chilli**.
  - Enforces **Groundnut** moisture checks (`CHECK MOISTURE` when unknown, `DRY FIRST` when above safe 8% limit).
  - Generates farmer-friendly **Telugu & English SMS-style summaries** with one-click copy.

---

## Tech Stack

- **Frontend:** React 18, Vite, TypeScript, Tailwind CSS, Recharts, Lucide React, React Router
- **Backend:** Python 3.11, FastAPI, Pydantic, Pandas, NumPy, SciPy, Scikit-learn, Requests, OpenPyXL
- **Database & Storage:** SQLite (`backend/data/mandi_mitra.db`) + CSV/JSON datasets & reports

---

## Project Structure

```
Mandi Mitra/
├── frontend/                  # React + Vite + TypeScript dashboard (7 pages)
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI application entry point
│   │   ├── config.py          # Environment & path configuration
│   │   ├── api/routes.py      # REST API endpoints
│   │   ├── core/calculations.py
│   │   ├── database/db.py     # SQLite metadata, rate cards & logs
│   │   ├── models/            # Forecasting models & Pydantic schemas
│   │   └── services/          # Connectors, cleaning, weather, forecast, advisory
│   ├── data/
│   │   ├── crop_profiles/     # ICAR-cited crop storage profiles
│   │   ├── sample/            # Mandi coordinates, seeded transport cards, demo fallback
│   │   ├── raw/               # Cached weather & raw API/upload snapshots
│   │   └── processed/         # Cleaned prices, weather & forecast cache
│   ├── reports/               # JSON quality, model evaluation & backtest reports
│   ├── tests/                 # Automated pytest suite
│   ├── requirements.txt
│   └── run_update.py          # One-command refresh/retrain/backtest script
├── docs/                      # Architecture, Data Sources, API, Model & Test reports
├── .env.example
├── .gitignore
├── LICENSE
└── README.md
```

---

## Setup & Running Locally (Windows / CPU-Only)

### 1. Configure Environment Variables (Optional for Demo Mode)
Copy `.env.example` to `backend/.env` (or root `.env`) and fill in your registered API keys:
```env
CEDA_API_KEY=your_ceda_bearer_jwt_here
DATA_GOV_IN_API_KEY=your_data_gov_in_key_here
NASA_POWER_BASE_URL=https://power.larc.nasa.gov/api/temporal/daily/point
```
- **CEDA Registration:** https://api.ceda.ashoka.edu.in/ (Email + OTP -> Bearer JWT token)
- **data.gov.in Registration:** https://data.gov.in/
- **NASA POWER:** No API key required; connects automatically.

If `CEDA_API_KEY` and `DATA_GOV_IN_API_KEY` are empty, Mandi Mitra runs cleanly in labelled `SIMULATED_DEMO_DATA` fallback mode for market prices alongside live NASA POWER weather observations.

### Quick One-Click Launch (Windows)
Double-click `start_mandi_mitra.bat` in the project root to launch both the FastAPI backend (`127.0.0.1:8000`) and Vite frontend (`localhost:5173`).

### 2. Install & Initialize Backend
```powershell
cd backend
pip install -r requirements.txt
python run_update.py --retrain
```

### 3. Start Backend API Server
```powershell
cd backend
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
API docs available at http://127.0.0.1:8000/docs

### 4. Install & Start Frontend
*(In Windows PowerShell, use `npm.cmd` if script execution policy blocks `npm.ps1`.)*
```powershell
cd frontend
npm.cmd install
npm.cmd run dev -- --port 5173
```
Open http://localhost:5173 in your browser.

---

## One-Command Data Refresh
```powershell
cd backend
python run_update.py           # Refresh external APIs, weather, cleaning & forecasts
python run_update.py --retrain # Force full model retraining and economic backtest
```

---

## Running Automated Tests

```powershell
# Backend tests (pytest)
cd backend
python -m pytest -v

# Frontend tests (Vitest + production build check)
cd frontend
npm.cmd test
npm.cmd run build
```

---

## Known Limitations
1. **External Market Keys:** Live CEDA and data.gov.in feeds require personal API registration; without keys, market prices fall back to `SIMULATED_DEMO_DATA` (clearly badged in UI and capped at `MEDIUM` confidence).
2. **Transport Quotations & Road Distances:** Seeded route freight rates are simulated local estimates (`SIMULATED_LOCAL_RATE_CARD`) and unmapped pairs approximate road distance as `1.22 × Haversine`. Farmers should replace them with actual local transporter quotes in *Data Sources & Reports*.
3. **Storage Loss Assumptions:** While safe moisture thresholds and seasonal loss ranges cite ICAR-CIPHET / ICAR-DOGR / ICRIER benchmarks, per-day cold/ventilated storage costs and short-horizon loss fractions are local assumptions editable in *Crop & Storage*.
4. **Weather Observations Lag:** NASA POWER typically has a 2–3 day processing lag (filtered via `-999.0` sentinel check) and provides historical weather only, never future weather forecasts.
