"""
One-command data refresh, validation, weather sync, forecasting, and backtesting pipeline.

Usage:
    python run_update.py
    python run_update.py --retrain
    python run_update.py --with-backtest
"""
import argparse
from datetime import datetime, timezone
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

# Ensure backend directory is on sys.path when run from anywhere
BACKEND_DIR = Path(__file__).resolve().parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

import pandas as pd

from app.config import REPORTS_DIR
from app.database.db import init_db
from app.services.advisory_service import evaluate_farmer_decision, run_economic_backtest
from app.services.connectors import CEDAConnector, DataGovInConnector, NASAPowerConnector
from app.services.data_service import run_cleaning_pipeline
from app.services.forecast_service import FORECAST_CACHE_PATH, generate_all_forecasts
from app.services.weather_service import sync_weather_for_mandis


def execute_pipeline(retrain: bool = False, with_backtest: bool = True) -> Dict[str, Any]:
    """Run all 11 update steps safely and idempotently."""
    started = datetime.now(timezone.utc).isoformat()
    init_db()
    errors: List[str] = []

    # 1. Check external data sources
    ceda = CEDAConnector()
    dg = DataGovInConnector()
    nasa = NASAPowerConnector()

    ceda_status = ceda.test_connection()
    dg_status = dg.test_connection()
    nasa_status = nasa.test_connection()

    # 2. Fetch available new market data
    fetched_frames: List[pd.DataFrame] = []
    if ceda_status.get("connected"):
        try:
            cdf, cmeta = ceda.fetch_pilot_data()
            if not cdf.empty:
                fetched_frames.append(cdf)
        except Exception as exc:
            errors.append(f"CEDA fetch warning: {exc}")

    if dg_status.get("connected"):
        try:
            ddf, dmeta = dg.fetch_daily_prices()
            if not ddf.empty:
                fetched_frames.append(ddf)
        except Exception as exc:
            errors.append(f"data.gov.in fetch warning: {exc}")

    # 3. Fetch missing historical weather data from NASA POWER
    weather_report = sync_weather_for_mandis(force_refresh=False)
    if weather_report.get("errors"):
        for err in weather_report["errors"]:
            errors.append(f"NASA POWER ({err['mandi']}): {err['error']}")

    # 4-7. Load local datasets, validate, deduplicate, clean, generate quality report
    cleaned_df, quality_report = run_cleaning_pipeline(
        raw_frames=fetched_frames if fetched_frames else None,
        include_sample_fallback=True,
    )

    # 8-10. Generate features, evaluate baselines vs ML, refresh forecasts
    forecast_cache = generate_all_forecasts(force_refresh=retrain or (not FORECAST_CACHE_PATH.exists()))

    # 11. Calculate latest farmer recommendations for core AP pilot combinations
    latest_recs = []
    for rec_crop, rec_mandi, rec_storage in [
        ("Tomato", "Kurnool", False),
        ("Onion", "Kurnool", True),
        ("Groundnut", "Kurnool", True),
        ("Dry Chilli", "Guntur", True),
        ("Paddy", "Kurnool", True),
    ]:
        try:
            adv = evaluate_farmer_decision(
                {
                    "crop": rec_crop,
                    "current_mandi": rec_mandi,
                    "quantity_quintals": 25.0,
                    "urgency_level": "moderate",
                    "storage_available": rec_storage,
                    "groundnut_moisture_status": "unknown" if rec_crop == "Groundnut" else "dry_safe",
                },
                persist_log=False,
            )
            latest_recs.append(
                {
                    "crop": rec_crop,
                    "mandi": rec_mandi,
                    "recommended_action": adv["recommended_action"],
                    "recommended_net_per_quintal": adv["recommended_net_per_quintal"],
                    "confidence": adv["confidence"],
                }
            )
        except Exception as exc:
            errors.append(f"Recommendation refresh ({rec_crop}/{rec_mandi}): {exc}")

    with open(REPORTS_DIR / "latest_recommendations.json", "w", encoding="utf-8") as f:
        json.dump({"generated_at": datetime.now(timezone.utc).isoformat(), "recommendations": latest_recs}, f, indent=2)

    # 12. Save economic evaluation report when requested
    backtest_summary = None
    if with_backtest:
        try:
            bt = run_economic_backtest(origin_mandi="Kurnool", quantity_quintals=25.0)
            backtest_summary = bt.get("baseline_assumptions", {})
            backtest_summary.pop("records", None)
        except Exception as exc:
            errors.append(f"Backtest warning: {exc}")

    update_report = {
        "started_at": started,
        "completed_at": datetime.now(timezone.utc).isoformat(),
        "retrain_requested": retrain,
        "sources": {
            "ceda": {"status": ceda_status.get("status"), "connected": ceda_status.get("connected")},
            "data_gov_in": {"status": dg_status.get("status"), "connected": dg_status.get("connected")},
            "nasa_power": {
                "status": nasa_status.get("status"),
                "connected": nasa_status.get("connected"),
                "latest_observation_date": weather_report.get("latest_observation_date"),
                "weather_records": weather_report.get("total_records"),
            },
        },
        "data_quality": {
            "raw_rows": quality_report.get("raw_rows"),
            "cleaned_rows": quality_report.get("cleaned_rows"),
            "actual_observations": quality_report.get("actual_observations"),
            "duplicates_removed": quality_report.get("duplicates_removed"),
            "outliers_flagged": quality_report.get("outliers_flagged"),
            "missing_record_pct": quality_report.get("missing_record_pct"),
            "data_quality_score": quality_report.get("data_quality_score"),
            "source_breakdown": quality_report.get("source_breakdown"),
        },
        "forecast_summary": {
            "series_processed": len(forecast_cache.get("pairs", {})),
            "evaluation_rows": len(forecast_cache.get("evaluation_table", [])),
        },
        "economic_backtest_summary": backtest_summary,
        "warnings": errors,
    }

    with open(REPORTS_DIR / "update_report.json", "w", encoding="utf-8") as f:
        json.dump(update_report, f, indent=2)

    return update_report


def main():
    parser = argparse.ArgumentParser(description="Mandi Mitra One-Command Update Pipeline")
    parser.add_argument("--retrain", action="store_true", help="Force full model retraining & forecast refresh")
    parser.add_argument("--skip-backtest", action="store_true", help="Skip economic backtest evaluation")
    args = parser.parse_args()

    result = execute_pipeline(retrain=args.retrain, with_backtest=not args.skip_backtest)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
