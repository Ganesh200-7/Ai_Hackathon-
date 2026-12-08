# Mandi Mitra — Model Evaluation & Economic Backtest Report

> **Dataset Disclosure:** This evaluation spans two cleanly segregated dataset layers in `backend/data/processed/cleaned_mandi_prices.csv` (`24,855` actual observations, `27,821` total rows after `<=2`-day gap imputation):
> 1. **Maharashtra User Dataset (`DOWNLOADED_SOURCE_DATA`, `16,934` rows):** `mandi_prices.csv` across `Pune`, `Nashik`, `Satara`, and `Ahmednagar` for `Onion`, `Potato`, and `Tomato` (`2023-01-01` to `2026-11-30`), paired with `weather_rainfall.csv` + live `NASA POWER` (`VERIFIED_SOURCE_DATA`).
> 2. **Andhra Pradesh Pilot (`SIMULATED_DEMO_DATA`, `10,887` rows):** Fallback during CEDA's `40 req/hour` rate-limit cooldown, covering `Tomato`, `Onion`, `Groundnut`, `Dry Chilli`, `Fresh Green Chilli`, and `Paddy` (`2025-10-13` to `2026-12-05`) paired with live `NASA POWER`.
>
> All reported accuracy metrics are computed strictly on non-imputed actual observations. Demo-mode series remain capped at `MEDIUM` confidence.

---

## 1. Chronological Validation & Zero-Leakage Protocol

- **No random splits:** All series are ordered chronologically and split into Train (first 62% minus horizon gap), Validation (middle ~18% minus horizon gap), and Test (final ~20%).
- **Evaluation target integrity:** Accuracy metrics (`MAE`, `RMSE`, `MAPE`, `sMAPE`, `WAPE`, `Direction Accuracy`) are computed strictly on observed trading days (`is_imputed == False`), never on imputed short-gap rows.
- **Explicit 3-class Direction Accuracy:** Classifies movement as `UP` (> +2.5%), `DOWN` (< -2.5%), or `STABLE` (within ±2.5%).
- **Seasonal Naive Baseline Selection Rule:** Selects the comparable day 1 year prior (`t + horizon - 365` ± 2 days) when `>= 380` days of causal history exist at origin `t`; otherwise uses the prior 28-day / 7-day seasonal cycle observation (`lag_cycle_seasonal` strictly `<= t`).
- **Models Evaluated:** `Persistence`, `MovingAverage_14d`, `SeasonalNaive`, `Statsmodels_ETS` (`ExponentialSmoothing`), `Statsmodels_ARIMA` (`ARIMA(1,1,1)`), `Ridge_Price`, and `GradientBoosting` (across Price-only `Model A`, Price + Weather `Model B`, and Price + Weather + Arrivals `Model C`).

---

## 2. Out-of-Sample Horizon Evaluation Summary (vs. Seasonal Naive Baseline)

Observed out-of-sample test metrics from `backend/reports/model_evaluation_summary.json` (`114` rows across `38` eligible series; `Fresh Green Chilli` in `Dhone` properly returned `INSUFFICIENT_DATA`):

### A. Maharashtra Series (`DOWNLOADED_SOURCE_DATA` — Real Multi-Year Sample)

| Crop | Mandi | Horizon | Model | MAPE | Direction Accuracy | SeasonalNaive MAPE | Improvement |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| **Onion** | Pune | 14d | `Ridge_Price` | 6.63% | 68.3% | 15.86% | +58.2% |
| **Onion** | Pune | 21d | `Ridge_Price` | 6.05% | 80.2% | 14.17% | +57.3% |
| **Onion** | Pune | 28d | `GradientBoosting_A_Price` | 9.30% | 80.9% | 15.80% | +41.1% |
| **Onion** | Nashik | 28d | `Ridge_Price` | 11.01% | 87.6% | 17.08% | +35.5% |
| **Onion** | Satara | 14d | `GradientBoosting_C_WeatherArrivals` | 6.45% | 65.5% | 16.11% | +60.0% |
| **Potato** | Nashik | 28d | `SeasonalNaive` | 4.61% | 68.8% | 4.61% | 0.0% (Baseline kept) |
| **Potato** | Pune | 14d | `GradientBoosting_C_WeatherArrivals` | 11.07% | 53.7% | 9.83% | -12.6% |
| **Potato** | Satara | 14d | `Ridge_Price` | 6.63% | 51.9% | 7.19% | +7.8% |
| **Tomato** | Pune | 14d | `Ridge_Price` | 17.33% | 58.6% | 25.43% | +31.9% |
| **Tomato** | Nashik | 14d | `Ridge_Price` | 13.61% | 62.9% | 23.40% | +41.8% |
| **Tomato** | Satara | 14d | `GradientBoosting_C_WeatherArrivals` | 21.71% | 59.1% | 26.46% | +18.0% |

#### Signal Ablation Example — Onion in Pune (`14d`, `n_eval = 259`)
- **Model A (Price Features Only):** `MAE = 215.46`, `MAPE = 8.83%`, `Direction Accuracy = 61.8%`
- **Model B (+ Rainfall / Weather):** `MAE = 201.26`, `MAPE = 8.09%`, `Direction Accuracy = 63.3%`
- **Model C (+ Weather + Arrivals):** `MAE = 196.83`, `MAPE = 7.83%`, `Direction Accuracy = 66.4%`

### B. Andhra Pradesh Pilot Series (`SIMULATED_DEMO_DATA`)

| Crop | Mandi | Horizon | Model | MAPE | Direction Accuracy | SeasonalNaive MAPE | Improvement |
| :--- | :--- | :---: | :--- | :---: | :---: | :---: | :---: |
| **Tomato** | Kurnool | 14d | `Ridge_Price` | 6.67% | 89.4% | 25.97% | +74.3% |
| **Tomato** | Kurnool | 21d | `Ridge_Price` | 6.41% | 86.2% | 26.20% | +75.5% |
| **Tomato** | Kurnool | 28d | `Ridge_Price` | 5.75% | 92.2% | 28.22% | +79.6% |
| **Onion** | Kurnool | 14d | `Ridge_Price` | 5.12% | 61.5% | 23.32% | +78.0% |
| **Onion** | Adoni | 14d | `Statsmodels_ETS` | 8.89% | 47.8% | 20.53% | +56.7% |
| **Onion** | Adoni | 21d | `Statsmodels_ETS` | 12.83% | 50.0% | 20.87% | +38.5% |
| **Groundnut** | Kurnool | 14d | `Ridge_Price` | 1.94% | 68.7% | 4.13% | +53.0% |
| **Groundnut** | Kurnool | 28d | `Ridge_Price` | 1.52% | 73.8% | 4.36% | +65.1% |
| **Dry Chilli** | Guntur | 14d | `Ridge_Price` | 1.90% | 68.7% | 5.33% | +64.4% |

- **Honest Baseline Retention:** On `Potato / Nashik` (21d, 28d) and `Potato / Pune` (28d), `SeasonalNaive` outperformed candidate ML models on validation and was selected cleanly rather than forcing ML. On `Onion / Adoni` (14d, 21d), `Statsmodels_ETS` won on validation MAE.
- **Insufficient Data Guard:** `Fresh Green Chilli` in `Dhone` (`25` actual observations < `60`) returned `INSUFFICIENT_DATA` (`"Insufficient verified historical data for reliable forecasting."`).

---

## 3. Simulated Farmer Income Gain & ±30% Sensitivity Analysis

Evaluated chronologically across **45 historical decision cases** (`2026-01-30` to `2026-10-13`, origin `Kurnool`, `25 quintals` lot) in `backend/reports/economic_backtest_report.json`:

| Strategy / Metric | Baseline Costs | -30% Transport & Spoilage | +30% Transport & Spoilage |
| :--- | :---: | :---: | :---: |
| **A. Sell Origin Today (Mean ₹/q)** | ₹3,451.46 | ₹3,465.66 | ₹3,437.27 |
| **B. Best Mandi Today (Mean ₹/q)** | ₹3,596.92 | ₹3,689.25 | ₹3,524.59 |
| **C. Mandi Mitra Advisory (Mean ₹/q)** | ₹3,596.92 | ₹3,689.25 | ₹3,524.59 |
| **C Median Outcome (₹/q)** | ₹2,640.08 | ₹2,661.96 | ₹2,536.31 |
| **C 10th-Percentile Outcome (P10 ₹/q)** | ₹1,773.71 | ₹1,847.16 | ₹1,755.17 |
| **Mean Gain of C vs Origin A (₹/q \| 25q lot)** | **+₹145.46/q** (`+₹3,636.38`) | **+₹223.59/q** (`+₹5,589.76`) | **+₹87.32/q** (`+₹2,183.10`) |
| **Mean Gain of C vs Best Today B (₹/q \| 25q lot)** | **₹0.00/q** (`₹0.00`) | **₹0.00/q** (`₹0.00`) | **₹0.00/q** (`₹0.00`) |
| **Cases C Better / Worse Than A** | 23 / 0 (of 45) | 28 / 0 (of 45) | 15 / 0 (of 45) |
| **Cases C Better / Worse Than B** | 0 / 0 (of 45) | 0 / 0 (of 45) | 0 / 0 (of 45) |

> **Honest Interpretation:** Simulated income improvement is not proof of actual farmer income improvement. Across the 45 chronological test dates, selecting the best nearby mandi after transport & handling expenses (**Strategy B & C**) gained **+₹145.46/quintal** (`+₹3,636.38` per 25q lot) over selling at the origin mandi alone (**Strategy A**) with **0** cases worse than Origin A, while storage-hurdle and perishability constraints kept **Strategy C** aligned with **Strategy B** (`0` worse cases) instead of taking uncompensated holding risks.
