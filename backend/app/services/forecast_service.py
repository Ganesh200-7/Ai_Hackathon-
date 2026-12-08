"""Forecast orchestration, confidence scoring, caching, and evaluation report generation."""
from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.config import PROCESSED_DIR, REPORTS_DIR
from app.models.forecasting import evaluate_and_forecast_horizon
from app.services.data_service import load_cleaned_market_data
from app.services.weather_service import load_weather_dataframe

SUPPORTED_HORIZONS = [7, 14, 21, 28]
FORECAST_CACHE_PATH = PROCESSED_DIR / "forecasts_cache.json"


def compute_confidence_assessment(
    forecast_result: Dict[str, Any],
    source_type: str,
    latest_date: str,
) -> Dict[str, Any]:
    """
    Calculate multi-factor confidence (HIGH / MEDIUM / LOW / UNAVAILABLE) from:
    - Historical model performance (test sMAPE & direction accuracy)
    - Baseline improvement
    - Data availability & freshness
    - Forecast interval calibration width
    - Agreement between competing models
    """
    if forecast_result.get("status") != "OK":
        return {
            "level": "UNAVAILABLE",
            "score": 0,
            "reasons": [forecast_result.get("message", "Reliable forecast unavailable.")],
        }

    metrics = forecast_result.get("metrics") or {}
    smape = metrics.get("smape") or 25.0
    dir_acc = metrics.get("direction_accuracy") or 50.0
    obs = forecast_result.get("actual_observations", 0)
    width_pct = forecast_result.get("interval_width_pct", 35.0)
    cv = forecast_result.get("inter_model_cv", 0.15)
    beats_baseline = bool(forecast_result.get("beats_baseline", False))

    score = 0
    factors: List[str] = []

    # 1. Historical accuracy (up to 30 pts)
    if smape <= 10.0:
        score += 30
        factors.append(f"Low backtest sMAPE ({smape}%)")
    elif smape <= 18.0:
        score += 22
        factors.append(f"Moderate backtest sMAPE ({smape}%)")
    else:
        score += 10
        factors.append(f"Elevated backtest error (sMAPE {smape}%)")

    # 2. Direction & baseline performance (up to 25 pts)
    if beats_baseline:
        score += 15
        factors.append(f"Selected model beat baseline ({forecast_result.get('baseline_improvement_pct', 0):+.1f}% MAE)")
    else:
        score += 6
        factors.append("Fallback to baseline because ML did not outperform simple baseline")

    if dir_acc >= 60.0:
        score += 10
    elif dir_acc >= 50.0:
        score += 6

    # 3. Data availability & freshness (up to 25 pts)
    if obs >= 240:
        score += 15
    elif obs >= 120:
        score += 10
    else:
        score += 5
        factors.append(f"Limited sample depth ({obs} observations)")

    try:
        dt_obs = datetime.strptime(latest_date, "%Y-%m-%d").date()
        age_days = max(0, (datetime.now(timezone.utc).date() - dt_obs).days)
    except Exception:
        age_days = 30

    if age_days <= 7:
        score += 10
    elif age_days <= 21:
        score += 6
        factors.append(f"Data is {age_days} days old")
    else:
        score += 2
        factors.append(f"Stale data ({age_days} days old)")

    # 4. Interval width & inter-model agreement (up to 20 pts)
    if width_pct <= 22.0:
        score += 10
    elif width_pct <= 38.0:
        score += 6
    else:
        score += 2
        factors.append(f"Wide uncertainty band ({width_pct}%)")

    if cv <= 0.06:
        score += 10
    elif cv <= 0.14:
        score += 6
    else:
        score += 2
        factors.append("Competing models diverge on near-term trajectory")

    if source_type == "SIMULATED_DEMO_DATA":
        # Never present simulated demo data as HIGH confidence live intelligence
        score = min(score, 74)
        factors.append("Demo-mode cap: underlying price series is SIMULATED_DEMO_DATA")

    if score >= 76 and source_type != "SIMULATED_DEMO_DATA" and beats_baseline:
        level = "HIGH"
    elif score >= 48:
        level = "MEDIUM"
    else:
        level = "LOW"

    return {
        "level": level,
        "score": int(score),
        "age_days": age_days,
        "source_type": source_type,
        "reasons": factors,
    }


def generate_forecasts_for_pair(
    crop: str,
    market: str,
    df: Optional[pd.DataFrame] = None,
    weather_df: Optional[pd.DataFrame] = None,
) -> Dict[str, Any]:
    """Generate 7/14/21/28-day forecasts and confidence assessment for one crop & mandi."""
    data = df if df is not None else load_cleaned_market_data()
    w_data = weather_df if weather_df is not None else load_weather_dataframe()

    sub = data[
        (data["commodity"].str.lower() == crop.strip().lower())
        & (data["market"].str.lower() == market.strip().lower())
    ].sort_values("arrival_date")

    if sub.empty:
        return {
            "crop": crop,
            "market": market,
            "status": "INSUFFICIENT_DATA",
            "message": "Insufficient verified historical data for reliable forecasting.",
            "horizons": {},
            "overall_confidence": {"level": "UNAVAILABLE", "score": 0, "reasons": ["No historical records for this crop-mandi pair."]},
        }

    w_sub = (
        w_data[w_data["market"].str.lower() == market.strip().lower()]
        if not w_data.empty
        else pd.DataFrame()
    )

    source_type = str(sub["source_type"].iloc[0])
    source_name = str(sub["source_name"].iloc[0])
    actual_sub = sub[~sub["is_imputed"].astype(bool)]
    latest_date = str(actual_sub["arrival_date"].max()) if not actual_sub.empty else str(sub["arrival_date"].max())
    current_price = float(actual_sub["modal_price"].iloc[-1]) if not actual_sub.empty else float(sub["modal_price"].iloc[-1])

    horizons_out: Dict[str, Any] = {}
    pair_stat_cache: Dict[Any, Any] = {}
    for h in SUPPORTED_HORIZONS:
        res = evaluate_and_forecast_horizon(sub, w_sub, h, stat_cache=pair_stat_cache)
        if res.get("status") == "OK":
            res["confidence"] = compute_confidence_assessment(res, source_type, latest_date)
        else:
            res["confidence"] = {
                "level": "UNAVAILABLE",
                "score": 0,
                "reasons": [res.get("message", "Insufficient verified historical data for reliable forecasting.")],
            }
        horizons_out[str(h)] = res

    # Build clean historical series for frontend chart overlay (last 90 days) even on partial histories
    hist_tail = sub.tail(90)[["arrival_date", "min_price", "max_price", "modal_price", "arrival_quantity", "is_imputed", "is_outlier"]]
    history_points = hist_tail.replace({float("nan"): None}).to_dict(orient="records")

    valid_14 = horizons_out.get("14", {})
    if valid_14.get("status") != "OK":
        return {
            "crop": crop,
            "market": market,
            "status": "INSUFFICIENT_DATA",
            "message": "Insufficient verified historical data for reliable forecasting.",
            "latest_date": latest_date,
            "current_price": round(current_price, 2),
            "actual_observations": int(len(actual_sub)),
            "source_type": source_type,
            "source_name": source_name,
            "horizons": horizons_out,
            "overall_confidence": valid_14.get("confidence", {"level": "UNAVAILABLE", "score": 0, "reasons": []}),
            "history": history_points,
        }

    return {
        "crop": crop,
        "market": market,
        "state": str(sub["state"].iloc[0]),
        "district": str(sub["district"].iloc[0]),
        "variety": str(sub["variety"].iloc[-1]),
        "status": "OK",
        "latest_date": latest_date,
        "current_price": round(current_price, 2),
        "actual_observations": int(len(actual_sub)),
        "source_type": source_type,
        "source_name": source_name,
        "horizons": horizons_out,
        "overall_confidence": valid_14["confidence"],
        "history": history_points,
    }


def generate_all_forecasts(force_refresh: bool = False) -> Dict[str, Any]:
    """Batch-generate forecasts for all crop-market combinations and save evaluation summary."""
    if FORECAST_CACHE_PATH.exists() and not force_refresh:
        try:
            with open(FORECAST_CACHE_PATH, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass

    df = load_cleaned_market_data()
    weather_df = load_weather_dataframe()
    if df.empty:
        return {"generated_at": datetime.now(timezone.utc).isoformat(), "pairs": {}, "evaluation_table": []}

    pairs: Dict[str, Any] = {}
    eval_rows: List[Dict[str, Any]] = []

    for (crop, market), _ in df.groupby(["commodity", "market"], sort=True):
        key = f"{crop}::{market}"
        res = generate_forecasts_for_pair(crop, market, df=df, weather_df=weather_df)
        pairs[key] = res

        for h_str in ["14", "21", "28"]:
            h_res = res.get("horizons", {}).get(h_str, {})
            if h_res.get("status") == "OK":
                m = h_res["metrics"]
                bm = h_res["baseline_metrics"]
                eval_rows.append(
                    {
                        "crop": crop,
                        "market": market,
                        "horizon_days": int(h_str),
                        "selected_model": h_res["selected_model"],
                        "best_baseline": h_res["best_baseline_model"],
                        "beats_baseline": h_res["beats_baseline"],
                        "baseline_improvement_pct": h_res["baseline_improvement_pct"],
                        "seasonal_naive_mape": h_res.get("seasonal_naive_mape"),
                        "improvement_vs_seasonal_naive_pct": h_res.get("improvement_vs_seasonal_naive_pct"),
                        "signals_used": h_res.get("signals_used", ["Historical Prices"]),
                        "mae": m["mae"],
                        "rmse": m["rmse"],
                        "mape": m["mape"],
                        "smape": m["smape"],
                        "wape": m["wape"],
                        "direction_accuracy": m["direction_accuracy"],
                        "baseline_mae": bm["mae"],
                        "confidence": h_res["confidence"]["level"],
                        "source_type": res["source_type"],
                    }
                )

    out = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "pairs": pairs,
        "evaluation_table": eval_rows,
    }
    def _json_default(obj: Any) -> Any:
        if isinstance(obj, np.bool_):
            return bool(obj)
        if isinstance(obj, np.integer):
            return int(obj)
        if isinstance(obj, np.floating):
            return float(obj)
        return str(obj)

    with open(FORECAST_CACHE_PATH, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, default=_json_default)
    with open(REPORTS_DIR / "model_evaluation_summary.json", "w", encoding="utf-8") as f:
        json.dump({"generated_at": out["generated_at"], "evaluation_table": eval_rows}, f, indent=2, default=_json_default)
    return out


def get_cached_or_live_forecast(crop: str, market: str) -> Dict[str, Any]:
    cache = generate_all_forecasts(force_refresh=False)
    # Case-insensitive lookup
    target_key = f"{crop.strip()}::{market.strip()}".lower()
    for k, v in cache.get("pairs", {}).items():
        if k.lower() == target_key:
            return v
    return generate_forecasts_for_pair(crop, market)
