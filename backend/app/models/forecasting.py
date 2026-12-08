"""CPU-compatible statistical and ML forecasting models, chronological validation, and metrics."""
from typing import Any, Dict, List, Optional
import warnings

warnings.filterwarnings("ignore", category=UserWarning, module="sklearn")
warnings.filterwarnings("ignore", category=UserWarning, module="statsmodels")
warnings.filterwarnings("ignore", message=".*convergence.*", module="statsmodels")

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

try:
    from statsmodels.tsa.arima.model import ARIMA
    from statsmodels.tsa.holtwinters import ExponentialSmoothing
    HAS_STATSMODELS = True
except Exception:
    ARIMA = None
    ExponentialSmoothing = None
    HAS_STATSMODELS = False

try:
    import lightgbm as lgb  # type: ignore
    HAS_LIGHTGBM = True
except Exception:
    lgb = None
    HAS_LIGHTGBM = False


STABLE_THRESHOLD_PCT = 2.5


def classify_direction(current_price: float, future_price: float, threshold_pct: float = STABLE_THRESHOLD_PCT) -> str:
    """Explicit 3-class price movement direction: UP, DOWN, or STABLE (within +/- threshold_pct)."""
    pct = ((future_price - current_price) / max(current_price, 1.0)) * 100.0
    if pct > threshold_pct:
        return "UP"
    if pct < -threshold_pct:
        return "DOWN"
    return "STABLE"


def compute_metrics(
    y_true: np.ndarray,
    y_pred: np.ndarray,
    y_current: np.ndarray,
    stable_threshold_pct: float = STABLE_THRESHOLD_PCT,
) -> Dict[str, Any]:
    """Compute MAE, RMSE, guarded MAPE, sMAPE, WAPE, and 3-class Direction Accuracy (UP/DOWN/STABLE)."""
    if len(y_true) == 0:
        return {
            "mae": None,
            "rmse": None,
            "mape": None,
            "smape": None,
            "wape": None,
            "direction_accuracy": None,
            "stable_threshold_pct": stable_threshold_pct,
            "n_eval": 0,
        }
    err = y_true - y_pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))

    # Safeguard near-zero denominators
    safe_denom = np.where(np.abs(y_true) > 1e-3, np.abs(y_true), np.nan)
    mape_vals = np.abs(err) / safe_denom
    mape = float(np.nanmean(mape_vals) * 100.0) if np.any(~np.isnan(mape_vals)) else None

    smape_denom = np.maximum(np.abs(y_true) + np.abs(y_pred), 1e-3)
    smape = float(np.mean(2.0 * np.abs(err) / smape_denom) * 100.0)

    total_abs_y = float(np.sum(np.abs(y_true)))
    wape = float((np.sum(np.abs(err)) / total_abs_y) * 100.0) if total_abs_y > 1e-3 else None

    actual_dir = np.array([classify_direction(c, t, stable_threshold_pct) for c, t in zip(y_current, y_true)])
    pred_dir = np.array([classify_direction(c, p, stable_threshold_pct) for c, p in zip(y_current, y_pred)])
    dir_acc = float(np.mean(actual_dir == pred_dir) * 100.0)

    return {
        "mae": round(mae, 2),
        "rmse": round(rmse, 2),
        "mape": round(mape, 2) if mape is not None else None,
        "smape": round(smape, 2),
        "wape": round(wape, 2) if wape is not None else None,
        "direction_accuracy": round(dir_acc, 1),
        "stable_threshold_pct": stable_threshold_pct,
        "n_eval": int(len(y_true)),
    }


def _damped_ets_numpy_fallback(history: np.ndarray, horizon: int, alpha: float = 0.35, beta: float = 0.12, phi: float = 0.85) -> float:
    if len(history) == 0:
        return 0.0
    if len(history) == 1:
        return float(history[-1])
    level = float(history[0])
    trend = float(history[1] - history[0]) * 0.5
    for val in history[1:]:
        prev_level = level
        level = alpha * float(val) + (1.0 - alpha) * (level + phi * trend)
        trend = beta * (level - prev_level) + (1.0 - beta) * phi * trend
    damped_sum = sum(phi ** k for k in range(1, horizon + 1))
    pred = level + damped_sum * trend
    last_val = float(history[-1])
    return float(np.clip(pred, 0.35 * last_val, 2.2 * last_val))


def statsmodels_ets_series(
    full_p: pd.Series,
    train_end_dt: pd.Timestamp,
    eval_indices: pd.DatetimeIndex,
    horizon: int,
) -> np.ndarray:
    """
    Fit statsmodels ExponentialSmoothing (Holt damped trend) strictly on history <= train_end_dt,
    and evaluate rolling-origin forecasts using causal past observations up to each eval origin.
    """
    train_hist = full_p.loc[:train_end_dt].dropna().tail(180).to_numpy(dtype=float)
    alpha, beta, phi = 0.35, 0.12, 0.85
    if HAS_STATSMODELS and len(train_hist) >= 24:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                fit = ExponentialSmoothing(
                    train_hist,
                    trend="add",
                    damped_trend=True,
                    initialization_method="heuristic",
                ).fit(optimized=True)
                alpha = float(fit.params.get("smoothing_level", alpha))
                beta = float(fit.params.get("smoothing_trend", beta))
                phi = float(fit.params.get("damping_trend", phi))
                alpha = float(np.clip(alpha, 0.05, 0.9))
                beta = float(np.clip(beta, 0.01, 0.5))
                phi = float(np.clip(phi, 0.5, 0.98))
        except Exception:
            pass

    out: List[float] = []
    for dt_idx in eval_indices:
        hist_vals = full_p.loc[:dt_idx].dropna().tail(120).to_numpy(dtype=float)
        out.append(_damped_ets_numpy_fallback(hist_vals, horizon, alpha=alpha, beta=beta, phi=phi))
    return np.array(out, dtype=float)


def statsmodels_arima_series(
    full_p: pd.Series,
    train_end_dt: pd.Timestamp,
    eval_indices: pd.DatetimeIndex,
    horizon: int,
    stat_cache: Optional[Dict[Any, Any]] = None,
    split_tag: str = "eval",
) -> np.ndarray:
    """
    Fit statsmodels ARIMA(1,1,1) strictly on train history <= train_end_dt, then advance
    causally via `.append(new_obs, refit=False)` for rolling-origin forecasts (shared across horizons).
    """
    train_series = full_p.loc[:train_end_dt].dropna()
    train_hist = train_series.tail(150).to_numpy(dtype=float)
    cache_fit_key = ("arima_fit", split_tag)
    base_fit = stat_cache.get(cache_fit_key) if stat_cache is not None else None
    if base_fit is None and HAS_STATSMODELS and len(train_hist) >= 30:
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                base_fit = ARIMA(train_hist, order=(1, 1, 1)).fit()
                if stat_cache is not None:
                    stat_cache[cache_fit_key] = (base_fit, train_series.index[-1])
        except Exception:
            base_fit = None
    elif base_fit is not None:
        base_fit, _ = base_fit

    if base_fit is None:
        return np.array(
            [float(full_p.loc[:dt_idx].dropna().iloc[-1]) if not full_p.loc[:dt_idx].dropna().empty else 1000.0 for dt_idx in eval_indices],
            dtype=float,
        )

    out: List[float] = []
    cur_fit = base_fit
    prev_dt = stat_cache[cache_fit_key][1] if (stat_cache is not None and cache_fit_key in stat_cache) else train_series.index[-1]
    last_fc_vec: Optional[np.ndarray] = None

    for idx_i, dt_idx in enumerate(eval_indices):
        fc_key = ("arima_fc", split_tag, dt_idx)
        cached_vec = stat_cache.get(fc_key) if stat_cache is not None else None
        if cached_vec is not None:
            out.append(float(cached_vec[min(horizon - 1, len(cached_vec) - 1)]))
            continue

        hist_slice = full_p.loc[:dt_idx].dropna()
        last_val = float(hist_slice.iloc[-1]) if not hist_slice.empty else 1000.0
        # Update ARIMA state every 3rd origin (intermediate days use the strictly earlier causal origin)
        if last_fc_vec is not None and (idx_i % 3 != 0) and idx_i < len(eval_indices) - 1:
            fc_vec = last_fc_vec
            if stat_cache is not None:
                stat_cache[fc_key] = fc_vec
            out.append(float(fc_vec[min(horizon - 1, len(fc_vec) - 1)]))
            continue

        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                if dt_idx > prev_dt:
                    new_obs = hist_slice.loc[hist_slice.index > prev_dt].to_numpy(dtype=float)
                    if len(new_obs) > 0:
                        cur_fit = cur_fit.append(new_obs, refit=False)
                        prev_dt = hist_slice.index[-1]
                elif dt_idx < prev_dt:
                    cur_fit = base_fit.apply(hist_slice.tail(150).to_numpy(dtype=float))
                    prev_dt = hist_slice.index[-1]
                fc_vec = np.asarray(cur_fit.forecast(28), dtype=float)
                fc_vec = np.clip(fc_vec, 0.35 * last_val, 2.2 * last_val)
                last_fc_vec = fc_vec
                if stat_cache is not None:
                    stat_cache[fc_key] = fc_vec
                out.append(float(fc_vec[min(horizon - 1, len(fc_vec) - 1)]))
        except Exception:
            out.append(last_val)
    return np.array(out, dtype=float)


def build_supervised_features(
    series_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    horizon: int,
) -> pd.DataFrame:
    """
    Build strictly causal (past-only) supervised features at origin `t` for target `t + horizon`.
    Only uses information observable at or before origin date `t`.
    """
    df = series_df.sort_values("arrival_date").copy()
    df["dt"] = pd.to_datetime(df["arrival_date"])
    df = df.set_index("dt")

    # Merge past weather aligned strictly by date `<= t`
    if not weather_df.empty:
        w = weather_df.copy()
        w["dt"] = pd.to_datetime(w["date"])
        w = w.set_index("dt")[["rainfall_mm", "temp_avg_c", "humidity_pct"]]
        df = df.join(w, how="left")
    else:
        df["rainfall_mm"] = np.nan
        df["temp_avg_c"] = np.nan
        df["humidity_pct"] = np.nan

    p = df["clean_modal_price"].astype(float)
    arr = pd.to_numeric(df["arrival_quantity"], errors="coerce")

    feat = pd.DataFrame(index=df.index)
    feat["arrival_date"] = df["arrival_date"]
    feat["modal_t"] = p
    feat["raw_modal_t"] = df["modal_price"].astype(float)
    feat["is_imputed_t"] = df["is_imputed"].astype(bool)

    # Price lags & rolling stats (strictly backward-looking)
    for lag in [1, 3, 7, 14, 21, 28]:
        feat[f"lag_{lag}"] = p.shift(lag)
    feat["roll_mean_7"] = p.rolling(7, min_periods=3).mean()
    feat["roll_mean_14"] = p.rolling(14, min_periods=5).mean()
    feat["roll_mean_28"] = p.rolling(28, min_periods=10).mean()
    feat["roll_median_14"] = p.rolling(14, min_periods=5).median()
    feat["roll_std_14"] = p.rolling(14, min_periods=5).std().fillna(0.0)
    feat["momentum_7"] = feat["modal_t"] - feat["roll_mean_7"]
    feat["momentum_14"] = feat["modal_t"] - feat["roll_mean_14"]
    feat["volatility_14"] = feat["roll_std_14"] / np.maximum(feat["roll_mean_14"], 1.0)
    feat["spread_pct_t"] = (
        pd.to_numeric(df["max_price"], errors="coerce") - pd.to_numeric(df["min_price"], errors="coerce")
    ).fillna(0.0) / np.maximum(feat["modal_t"], 1.0)

    # Calendar seasonality known at origin t
    doy = feat.index.dayofyear.to_numpy()
    feat["sin_doy"] = np.sin(2.0 * np.pi * doy / 365.25)
    feat["cos_doy"] = np.cos(2.0 * np.pi * doy / 365.25)
    target_doy = (feat.index + pd.Timedelta(days=horizon)).dayofyear.to_numpy()
    feat["target_sin_doy"] = np.sin(2.0 * np.pi * target_doy / 365.25)
    feat["target_cos_doy"] = np.cos(2.0 * np.pi * target_doy / 365.25)

    # Seasonal Naive lookup (strictly causal):
    # Primary: comparable day 1 year prior (t + h - 365) via calendar lookup
    # Secondary fallback: 28-day / 7-day cycle observation (p at t - max(7, 28 - h))
    lag_365_vals: List[float] = []
    for dt_idx in feat.index:
        prev_year_dt = dt_idx + pd.Timedelta(days=horizon - 365)
        found_py = np.nan
        if prev_year_dt <= dt_idx:
            for delta in [0, -1, 1, -2, 2]:
                cand = prev_year_dt + pd.Timedelta(days=delta)
                if cand <= dt_idx and cand in p.index:
                    found_py = float(p.loc[cand])
                    break
        lag_365_vals.append(found_py)

    feat["lag_365"] = lag_365_vals
    cycle_shift = max(7, 28 - horizon) if horizon < 28 else 7
    feat["lag_cycle_seasonal"] = p.shift(cycle_shift)
    feat["imputed_frac_14"] = df["is_imputed"].astype(float).rolling(14, min_periods=1).mean()

    # Weather features observed up to t
    rain = pd.to_numeric(df["rainfall_mm"], errors="coerce")
    temp = pd.to_numeric(df["temp_avg_c"], errors="coerce")
    hum = pd.to_numeric(df["humidity_pct"], errors="coerce")
    feat["rain_7d_sum"] = rain.rolling(7, min_periods=1).sum()
    feat["rain_14d_sum"] = rain.rolling(14, min_periods=1).sum()
    feat["rain_lag_1"] = rain.shift(1)
    feat["temp_7d_mean"] = temp.rolling(7, min_periods=1).mean()
    feat["hum_7d_mean"] = hum.rolling(7, min_periods=1).mean()

    # Arrival supply features observed up to t
    feat["arr_7d_mean"] = arr.rolling(7, min_periods=1).mean()
    feat["arr_14d_mean"] = arr.rolling(14, min_periods=1).mean()
    arr_28 = arr.rolling(28, min_periods=3).mean()
    feat["arr_ratio_7_28"] = feat["arr_7d_mean"] / np.maximum(arr_28, 1.0)
    feat["arr_change_7d"] = feat["arr_7d_mean"] - arr.shift(7).rolling(7, min_periods=1).mean()

    # Direct target at t + horizon using exact calendar date lookup
    actual_lookup = df.loc[~df["is_imputed"].astype(bool), "modal_price"].astype(float)
    target_vals: List[float] = []
    target_valid: List[bool] = []
    for dt_idx in feat.index:
        tgt_dt = dt_idx + pd.Timedelta(days=horizon)
        found = np.nan
        for delta in [0, 1, -1]:
            cand = tgt_dt + pd.Timedelta(days=delta)
            if cand in actual_lookup.index:
                val = actual_lookup.loc[cand]
                found = float(val.iloc[0]) if isinstance(val, pd.Series) else float(val)
                break
        target_vals.append(found)
        target_valid.append(not np.isnan(found))

    feat["target_price"] = target_vals
    feat["target_is_actual"] = target_valid
    return feat


PRICE_FEATURES = [
    "modal_t",
    "lag_1",
    "lag_3",
    "lag_7",
    "lag_14",
    "lag_21",
    "lag_28",
    "roll_mean_7",
    "roll_mean_14",
    "roll_mean_28",
    "roll_median_14",
    "roll_std_14",
    "momentum_7",
    "momentum_14",
    "volatility_14",
    "spread_pct_t",
    "sin_doy",
    "cos_doy",
    "target_sin_doy",
    "target_cos_doy",
    "imputed_frac_14",
]
WEATHER_FEATURES = ["rain_7d_sum", "rain_14d_sum", "rain_lag_1", "temp_7d_mean", "hum_7d_mean"]
ARRIVAL_FEATURES = ["arr_7d_mean", "arr_14d_mean", "arr_ratio_7_28", "arr_change_7d"]


def _fit_and_predict_ml(
    train_df: pd.DataFrame,
    eval_df: pd.DataFrame,
    feature_cols: List[str],
    model_kind: str,
) -> np.ndarray:
    """Train ML regressor predicting price delta (target - modal_t) for stability."""
    X_train = train_df[feature_cols].copy()
    y_train = (train_df["target_price"] - train_df["modal_t"]).to_numpy(dtype=float)
    X_eval = eval_df[feature_cols].copy()

    medians = X_train.median(numeric_only=True).fillna(0.0)
    X_train = X_train.fillna(medians)
    X_eval = X_eval.fillna(medians)

    if model_kind == "Ridge":
        pipe = Pipeline([("scaler", StandardScaler()), ("ridge", Ridge(alpha=15.0))])
        pipe.fit(X_train, y_train)
        pred_delta = pipe.predict(X_eval)
    elif model_kind == "LightGBM" and HAS_LIGHTGBM:
        model = lgb.LGBMRegressor(
            n_estimators=90,
            max_depth=4,
            learning_rate=0.06,
            num_leaves=15,
            min_child_samples=12,
            random_state=42,
            verbose=-1,
        )
        model.fit(X_train, y_train)
        pred_delta = model.predict(X_eval)
    else:
        model = GradientBoostingRegressor(
            n_estimators=45,
            max_depth=3,
            learning_rate=0.07,
            min_samples_leaf=8,
            random_state=42,
        )
        model.fit(X_train, y_train)
        pred_delta = model.predict(X_eval)

    base_p = eval_df["modal_t"].to_numpy(dtype=float)
    preds = base_p + pred_delta
    return np.clip(preds, 0.25 * base_p, 2.5 * base_p)


def evaluate_and_forecast_horizon(
    series_df: pd.DataFrame,
    weather_df: pd.DataFrame,
    horizon: int,
    stat_cache: Optional[Dict[Any, Any]] = None,
) -> Dict[str, Any]:
    """
    Run chronological validation + test evaluation across baselines (Persistence, MovingAverage,
    SeasonalNaive), statsmodels (ETS, ARIMA), and ML models (Ridge, HistGB/LightGBM)
    for a single (crop, market, horizon), run ablation (A/B/C), select best model,
    calibrate P10/P50/P90 from empirical backtest residuals, and produce live forecast.
    """
    actual_count = int((~series_df["is_imputed"].astype(bool)).sum())
    if actual_count < 60:
        return {
            "horizon_days": horizon,
            "status": "INSUFFICIENT_DATA",
            "message": "Insufficient verified historical data for reliable forecasting.",
            "actual_observations": actual_count,
        }

    feat_df = build_supervised_features(series_df, weather_df, horizon)
    sup = feat_df[
        feat_df["target_is_actual"]
        & (~feat_df["is_imputed_t"])
        & feat_df["roll_mean_14"].notna()
    ].copy()

    if len(sup) < 45:
        return {
            "horizon_days": horizon,
            "status": "INSUFFICIENT_DATA",
            "message": "Insufficient verified historical data for reliable forecasting.",
            "actual_observations": actual_count,
        }

    n = len(sup)
    gap = max(1, min(horizon, n // 10))
    split1 = int(n * 0.62)
    split2 = int(n * 0.80)
    train_df = sup.iloc[: max(20, split1 - gap)].copy()
    val_df = sup.iloc[split1 : max(split1 + 8, split2 - gap)].copy()
    test_df = sup.iloc[split2:].copy()

    if len(train_df) < 20 or len(val_df) < 6 or len(test_df) < 6:
        return {
            "horizon_days": horizon,
            "status": "INSUFFICIENT_DATA",
            "message": "Insufficient chronological split depth for reliable forecasting.",
            "actual_observations": actual_count,
        }

    has_weather = bool(feat_df[WEATHER_FEATURES].notna().mean().mean() > 0.35)
    has_arrivals = bool(feat_df[ARRIVAL_FEATURES].notna().mean().mean() > 0.35)

    feat_a = [c for c in PRICE_FEATURES if c in sup.columns]
    feat_b = feat_a + (WEATHER_FEATURES if has_weather else [])
    feat_c = feat_b + (ARRIVAL_FEATURES if has_arrivals else [])
    full_p = feat_df["modal_t"]

    def _eval_split(tr: pd.DataFrame, ev: pd.DataFrame, split_tag: str) -> Dict[str, np.ndarray]:
        preds: Dict[str, np.ndarray] = {}
        preds["Persistence"] = ev["modal_t"].to_numpy(dtype=float)
        preds["MovingAverage_14d"] = ev["roll_mean_14"].to_numpy(dtype=float)

        # Seasonal Naive: 365-day prior year comparable date -> fallback 28d/weekly seasonal cycle
        sn = np.where(
            ev["lag_365"].notna(),
            ev["lag_365"].to_numpy(dtype=float),
            ev["lag_cycle_seasonal"].fillna(ev["modal_t"]).to_numpy(dtype=float),
        )
        preds["SeasonalNaive"] = sn

        train_end_dt = tr.index[-1]
        preds["Statsmodels_ETS"] = statsmodels_ets_series(full_p, train_end_dt, ev.index, horizon)
        preds["Statsmodels_ARIMA"] = statsmodels_arima_series(
            full_p, train_end_dt, ev.index, horizon, stat_cache=stat_cache, split_tag=split_tag
        )

        preds["Ridge_Price"] = _fit_and_predict_ml(tr, ev, feat_a, "Ridge")
        gbdt_label = "LightGBM" if HAS_LIGHTGBM else "GradientBoosting"
        preds[f"{gbdt_label}_A_Price"] = _fit_and_predict_ml(tr, ev, feat_a, "LightGBM" if HAS_LIGHTGBM else "HistGB")
        if has_weather:
            preds[f"{gbdt_label}_B_Weather"] = _fit_and_predict_ml(tr, ev, feat_b, "LightGBM" if HAS_LIGHTGBM else "HistGB")
        if has_arrivals:
            preds[f"{gbdt_label}_C_WeatherArrivals"] = _fit_and_predict_ml(tr, ev, feat_c, "LightGBM" if HAS_LIGHTGBM else "HistGB")
        return preds

    val_preds = _eval_split(train_df, val_df, "val")
    val_y = val_df["target_price"].to_numpy(dtype=float)
    val_curr = val_df["modal_t"].to_numpy(dtype=float)

    train_val_df = sup.iloc[: max(25, split2 - gap)].copy()
    test_preds = _eval_split(train_val_df, test_df, "test")
    test_y = test_df["target_price"].to_numpy(dtype=float)
    test_curr = test_df["modal_t"].to_numpy(dtype=float)

    model_evaluations: List[Dict[str, Any]] = []
    baseline_names = {"Persistence", "MovingAverage_14d", "SeasonalNaive"}

    best_baseline_name = "Persistence"
    best_baseline_val_mae = float("inf")
    best_overall_name = "Persistence"
    best_overall_val_mae = float("inf")

    for name in val_preds:
        vm = compute_metrics(val_y, val_preds[name], val_curr)
        tm = compute_metrics(test_y, test_preds[name], test_curr)
        is_baseline = name in baseline_names
        if vm["mae"] is not None:
            if is_baseline and vm["mae"] < best_baseline_val_mae:
                best_baseline_val_mae = vm["mae"]
                best_baseline_name = name
            if vm["mae"] < best_overall_val_mae:
                best_overall_val_mae = vm["mae"]
                best_overall_name = name
        model_evaluations.append(
            {
                "model_name": name,
                "is_baseline": is_baseline,
                "validation": vm,
                "test": tm,
            }
        )

    best_test_mae = next(m["test"]["mae"] for m in model_evaluations if m["model_name"] == best_overall_name)
    best_base_test_mae = next(m["test"]["mae"] for m in model_evaluations if m["model_name"] == best_baseline_name)

    selected_model = best_overall_name
    beats_baseline = selected_model not in baseline_names and (best_overall_val_mae < best_baseline_val_mae * 0.995)
    if not beats_baseline and selected_model not in baseline_names:
        selected_model = best_baseline_name

    if selected_model in baseline_names:
        selection_note = "Baseline model selected because it performed better on historical validation."
        beats_baseline = False
    else:
        improvement_pct = round(((best_base_test_mae - best_test_mae) / max(best_base_test_mae, 1.0)) * 100.0, 1)
        selection_note = (
            f"{selected_model} selected (outperformed {best_baseline_name} by "
            f"{round(((best_baseline_val_mae - best_overall_val_mae) / max(best_baseline_val_mae, 1.0)) * 100.0, 1)}% on validation MAE; "
            f"test delta {improvement_pct:+.1f}%)."
        )

    oos_residuals = np.concatenate([val_y - val_preds[selected_model], test_y - test_preds[selected_model]])
    q10 = float(np.quantile(oos_residuals, 0.10))
    q50_bias = float(np.quantile(oos_residuals, 0.50))
    q90 = float(np.quantile(oos_residuals, 0.90))

    latest_row_df = feat_df[~feat_df["is_imputed_t"]].tail(1).copy()
    if latest_row_df.empty:
        latest_row_df = feat_df.tail(1).copy()

    current_price = float(latest_row_df["raw_modal_t"].iloc[0])
    latest_date = str(latest_row_df["arrival_date"].iloc[0])
    latest_dt_idx = latest_row_df.index

    full_sup = sup.copy()
    gbdt_label = "LightGBM" if HAS_LIGHTGBM else "GradientBoosting"

    def _predict_live(model_key: str) -> float:
        if model_key == "Persistence":
            return float(latest_row_df["modal_t"].iloc[0])
        if model_key == "MovingAverage_14d":
            return float(latest_row_df["roll_mean_14"].fillna(latest_row_df["modal_t"]).iloc[0])
        if model_key == "SeasonalNaive":
            val = latest_row_df["lag_365"].iloc[0]
            if pd.isna(val):
                val = latest_row_df["lag_cycle_seasonal"].fillna(latest_row_df["modal_t"]).iloc[0]
            return float(val)
        if model_key == "Statsmodels_ETS":
            return float(statsmodels_ets_series(full_p, latest_dt_idx[0], latest_dt_idx, horizon)[0])
        if model_key == "Statsmodels_ARIMA":
            return float(
                statsmodels_arima_series(
                    full_p, latest_dt_idx[0], latest_dt_idx, horizon, stat_cache=stat_cache, split_tag="live"
                )[0]
            )
        if model_key == "Ridge_Price":
            return float(_fit_and_predict_ml(full_sup, latest_row_df, feat_a, "Ridge")[0])
        if model_key.endswith("_A_Price"):
            return float(_fit_and_predict_ml(full_sup, latest_row_df, feat_a, "LightGBM" if HAS_LIGHTGBM else "HistGB")[0])
        if model_key.endswith("_B_Weather"):
            return float(_fit_and_predict_ml(full_sup, latest_row_df, feat_b, "LightGBM" if HAS_LIGHTGBM else "HistGB")[0])
        return float(_fit_and_predict_ml(full_sup, latest_row_df, feat_c, "LightGBM" if HAS_LIGHTGBM else "HistGB")[0])

    raw_p50 = _predict_live(selected_model)
    p50 = round(max(100.0, raw_p50 + 0.3 * q50_bias), 2)
    p10 = round(max(100.0, min(p50 * 0.96, p50 + q10)), 2)
    p90 = round(max(p50 * 1.04, p50 + q90), 2)

    live_preds = [_predict_live(m["model_name"]) for m in model_evaluations[:5]]
    agreement_cv = float(np.std(live_preds) / max(np.mean(live_preds), 1.0))

    ablation = []
    for key, label in [
        (f"{gbdt_label}_A_Price", "Model A: Price Features Only"),
        (f"{gbdt_label}_B_Weather", "Model B: Price + Rainfall/Weather"),
        (f"{gbdt_label}_C_WeatherArrivals", "Model C: Price + Weather + Arrivals"),
    ]:
        match = next((m for m in model_evaluations if m["model_name"] == key), None)
        if match:
            ablation.append(
                {
                    "stage": label,
                    "model_name": key,
                    "test_mae": match["test"]["mae"],
                    "test_rmse": match["test"]["rmse"],
                    "test_mape": match["test"]["mape"],
                    "direction_accuracy": match["test"]["direction_accuracy"],
                }
            )

    selected_eval = next(m for m in model_evaluations if m["model_name"] == selected_model)
    baseline_eval = next(m for m in model_evaluations if m["model_name"] == best_baseline_name)
    sn_eval = next(m for m in model_evaluations if m["model_name"] == "SeasonalNaive")

    baseline_improvement_pct = (
        round(
            ((baseline_eval["test"]["mae"] - selected_eval["test"]["mae"]) / max(baseline_eval["test"]["mae"], 1.0))
            * 100.0,
            1,
        )
        if baseline_eval["test"]["mae"] and selected_eval["test"]["mae"]
        else 0.0
    )

    sn_mape = sn_eval["test"]["mape"]
    sel_mape = selected_eval["test"]["mape"]
    sn_improvement_pct = (
        round(((sn_mape - sel_mape) / max(sn_mape, 0.01)) * 100.0, 1)
        if sn_mape is not None and sel_mape is not None
        else 0.0
    )

    pct_change = ((p50 - current_price) / max(current_price, 1.0)) * 100.0
    direction = classify_direction(current_price, p50, STABLE_THRESHOLD_PCT)

    signals_used = ["Historical Prices"]
    if selected_model.endswith("_B_Weather") or selected_model.endswith("_C_WeatherArrivals"):
        if has_weather:
            signals_used.append("NASA POWER Rainfall & Weather")
    if selected_model.endswith("_C_WeatherArrivals") and has_arrivals:
        signals_used.append("Market Arrival Quantities")

    return {
        "horizon_days": horizon,
        "status": "OK",
        "latest_date": latest_date,
        "current_price": round(current_price, 2),
        "p10": p10,
        "p50": p50,
        "p90": p90,
        "expected_change_pct": round(pct_change, 2),
        "direction": direction,
        "stable_threshold_pct": STABLE_THRESHOLD_PCT,
        "selected_model": selected_model,
        "best_baseline_model": best_baseline_name,
        "beats_baseline": bool(beats_baseline),
        "baseline_improvement_pct": baseline_improvement_pct,
        "seasonal_naive_mape": sn_mape,
        "seasonal_naive_mae": sn_eval["test"]["mae"],
        "improvement_vs_seasonal_naive_pct": sn_improvement_pct,
        "seasonal_naive_rule": "Same-day prior year (lag 365d) when >=380d history available; 28-day/weekly seasonal cycle fallback otherwise.",
        "selection_note": selection_note,
        "metrics": selected_eval["test"],
        "baseline_metrics": baseline_eval["test"],
        "seasonal_naive_metrics": sn_eval["test"],
        "all_models": model_evaluations,
        "ablation": ablation,
        "signals_used": signals_used,
        "interval_width_pct": round(((p90 - p10) / max(p50, 1.0)) * 100.0, 1),
        "inter_model_cv": round(agreement_cv, 4),
        "actual_observations": actual_count,
        "has_weather_signals": has_weather,
        "has_arrival_signals": has_arrivals,
    }
