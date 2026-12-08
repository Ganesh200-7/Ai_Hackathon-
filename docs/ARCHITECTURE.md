# Mandi Mitra — System Architecture

## Overview

Mandi Mitra is a single-backend, single-frontend agricultural decision-support system built for CPU-only local Windows/Linux environments (Smart India Hackathon PS-19). It avoids microservices, paid APIs, and unnecessary cloud infrastructure while keeping ingestion, data cleaning, forecasting, financial math, and farmer advisory modular and explainable.

```
┌───────────────────────────────────────────────────────────────────────────┐
│                         React + Vite + TypeScript UI                      │
│  Overview · Explorer · Forecast · Smart Advisory · Crops · Weather · Data │
└─────────────────────────────────────┬─────────────────────────────────────┘
                                      │ HTTP/JSON (/api/* proxy)
                                      ▼
┌───────────────────────────────────────────────────────────────────────────┐
│                          FastAPI Application (routes.py)                  │
├─────────────────┬───────────────────┬──────────────────┬──────────────────┤
│  Data Service   │ Forecasting Engine│ Advisory Engine  │ Weather Service  │
│  data_service.py│ forecasting.py    │ advisory_service │ weather_service  │
│                 │ forecast_service  │ calculations.py  │                  │
└────────┬────────┴─────────┬─────────┴────────┬─────────┴────────┬─────────┘
         │                  │                  │                  │
         ▼                  ▼                  ▼                  ▼
┌─────────────────┐ ┌─────────────────┐ ┌──────────────┐ ┌──────────────────┐
│ Raw / Cleaned   │ │ Forecast Cache  │ │ SQLite DB    │ │ NASA POWER Cache │
│ CSV Datasets    │ │ & Eval Metrics  │ │ Rate Cards & │ │ (JSON per Mandi) │
│ & Uploads       │ │ (JSON Reports)  │ │ Status Logs  │ │                  │
└────────┬────────┘ └─────────────────┘ └──────────────┘ └────────┬─────────┘
         │                                                        │
         ▼                                                        ▼
   CEDA / data.gov.in / CSV Upload                         NASA POWER Daily API
```

## Module Responsibilities

### Backend (`backend/app/`)
- `config.py`: Loads `.env` safely via `python-dotenv`, resolves project paths, enforces `LOKY_MAX_CPU_COUNT`, and never exposes credentials to routes or logs.
- `database/db.py`: SQLite schema (`data_source_status`, `dataset_uploads`, `transport_rates`, `advisory_history`) and automatic seeding of editable transport rate cards.
- `services/connectors.py`:
  - `CEDAConnector` (`https://api.ceda.ashoka.edu.in/v1`, Bearer JWT auth verified against OpenAPI spec)
  - `DataGovInConnector` (independently checks resources `9ef84268-d588-465a-a308-a864a43d0070` and `35985678-0d79-46b4-9ed6-6f13308a1d24`)
  - `NASAPowerConnector` (`https://power.larc.nasa.gov/api/temporal/daily/point`, Agroclimatology `AG` community, no API key required, filters `-999` lag sentinels)
- `services/data_service.py`: 12-step cleaning pipeline preserving raw files untouched, mapping flexible CSV/XLSX headers, keeping Dry Chilli and Fresh Green Chilli strictly separate, detecting duplicates, flagging outliers with a strictly past-only rolling Hampel/MAD filter, tracking missing calendar days, imputing only short 1–2 day gaps (`is_imputed=True`), and generating `reports/data_quality_report.json`.
- `models/forecasting.py` & `services/forecast_service.py`: Direct forecasting at `7`, `14`, `21`, `28`-day horizons with chronological train/val/test splits and horizon gap, baseline comparisons (`Persistence`, `MovingAverage_14d`, `SeasonalNaive`, `DampedETS`), ML models (`Ridge`, `HistGradientBoosting` / optional `LightGBM`), signal ablation (`Model A/B/C`), empirical residual quantile calibration (`P10/P50/P90`), and multi-factor confidence scoring.
- `core/calculations.py`: Haversine distance (`1.22x` configurable road multiplier, marked estimated), vehicle load freight math, `compute_sell_today_net`, `compute_wait_net`, and exact algebraic `compute_break_even_future_price`.
- `services/advisory_service.py`: Dynamic decision engine comparing `SELL NOW`, `SELL AT ANOTHER MANDI`, `WAIT`, `PARTIAL SELL`, plus safety gates (`CHECK MOISTURE`, `DRY FIRST`, `INSUFFICIENT DATA`), bilingual English + Telugu SMS summaries, and chronological economic backtesting with `±30%` sensitivity analysis.
- `run_update.py`: Single-command pipeline executing all 11 refresh/retrain/evaluation steps idempotently.

### Frontend (`frontend/src/`)
- React 18 + Vite + TypeScript + Tailwind CSS + Recharts + Lucide React + React Router.
- 7 dedicated pages matching all functional requirements, responsive mobile drawer, clear source classification badges (`VERIFIED SOURCE DATA`, `SIMULATED DEMO DATA`, `USER UPLOADED DATA`), and interactive charts.
