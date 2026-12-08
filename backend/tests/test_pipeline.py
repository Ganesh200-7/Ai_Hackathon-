"""Automated pytest suite covering data pipeline, forecasting, decision invariants, and FastAPI endpoints."""
from pathlib import Path
import sys

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient

BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.calculations import (
    compute_break_even_future_price,
    compute_sell_today_net,
    compute_transport_per_quintal,
    compute_wait_net,
    haversine_km,
)
from app.database.db import init_db
from app.main import app
from app.models.forecasting import build_supervised_features, evaluate_and_forecast_horizon
from app.services.advisory_service import evaluate_farmer_decision
from app.services.connectors import CEDAConnector, DataGovInConnector, NASAPowerConnector
from app.services.data_service import (
    import_uploaded_dataset,
    run_cleaning_pipeline,
    standardize_columns,
)


# ---------------------------------------------------------------------------
# 1. DATA PIPELINE TESTS
# ---------------------------------------------------------------------------


def test_standardize_columns_mapping_and_missing():
    df = pd.DataFrame(
        {
            "State Name": ["Andhra Pradesh"],
            "District Name": ["Kurnool"],
            "Market Name": ["Kurnool APMC"],
            "Commodity Name": ["Tomato"],
            "Arrival Date": ["01/12/2026"],
            "Min Price (Rs./Quintal)": ["1,600"],
            "Max Price (Rs./Quintal)": ["2,100"],
            "Modal Price (Rs./Quintal)": ["1,900"],
            "Arrivals (Tonnes)": [45.0],
        }
    )
    std, info = standardize_columns(df)
    assert info["missing_required_columns"] == []
    assert info["tonnes_to_quintals_converted"] is True
    assert float(std["arrival_quantity"].iloc[0]) == 450.0

    bad_df = pd.DataFrame({"foo": [1], "bar": [2]})
    _, bad_info = standardize_columns(bad_df)
    assert len(bad_info["missing_required_columns"]) > 0


def test_cleaning_duplicates_invalid_prices_outliers_dates_and_gaps(tmp_path):
    dates = pd.date_range("2026-01-01", periods=35, freq="D")
    rows = []
    for i, d in enumerate(dates):
        # Create a 1-day short gap at day 10 and a 4-day long gap at days 20..23
        if i == 10 or i in (20, 21, 22, 23):
            continue
        price = 2000.0 + (i * 5.0)
        if i == 30:
            price = 7500.0  # Extreme outlier after stable history
        rows.append(
            {
                "state": "Andhra Pradesh",
                "district": "Kurnool",
                "market": "Kurnool",
                "commodity": "Tomato",
                "variety": "Hybrid",
                "grade": "FAQ",
                "arrival_date": d.strftime("%d-%m-%Y"),
                "min_price": price - 100,
                "max_price": price + 100,
                "modal_price": price,
                "arrival_quantity": 300.0 if i != 5 else -50.0,  # Negative arrival on i=5
                "source_type": "DOWNLOADED_SOURCE_DATA",
                "source_name": "UnitTest",
            }
        )
    # Add duplicate, bad date, and invalid negative price
    rows.append(dict(rows[0]))
    rows.append({**rows[0], "arrival_date": "not-a-date"})
    rows.append({**rows[0], "arrival_date": "2026-02-15", "modal_price": -100.0})

    raw = pd.DataFrame(rows)
    cleaned, report = run_cleaning_pipeline(raw_frames=[raw], include_sample_fallback=False, persist=False)

    assert report["duplicates_removed"] >= 1
    assert report["invalid_dates_dropped"] == 1
    assert report["invalid_prices_dropped"] == 1
    assert report["invalid_arrivals_nulled"] == 1
    assert report["outliers_flagged"] >= 1
    assert "non_trading_sundays_total" in report
    assert "missing_weekday_reports_total" in report

    # Short 1-day gap (Jan 11) imputed & flagged; 4-day gap (Jan 21-24) NOT fabricated
    jan11 = cleaned[cleaned["arrival_date"] == "2026-01-11"]
    assert len(jan11) == 1
    assert bool(jan11["is_imputed"].iloc[0]) is True

    jan22 = cleaned[cleaned["arrival_date"] == "2026-01-22"]
    assert len(jan22) == 0


def test_csv_import_validation_failure():
    with pytest.raises(ValueError):
        import_uploaded_dataset(b"col1,col2\n1,2\n", "bad_columns.csv")
    with pytest.raises(ValueError):
        import_uploaded_dataset(b"hello", "wrong_ext.txt")


def test_api_timeout_and_failure_handling(monkeypatch):
    import requests
    import app.services.connectors as conn_mod

    monkeypatch.setattr(conn_mod, "upsert_source_status", lambda *args, **kwargs: None)

    def raise_timeout(*args, **kwargs):
        raise requests.Timeout("Simulated timeout")

    monkeypatch.setattr(requests, "request", raise_timeout)
    ceda = CEDAConnector(api_key="dummy-key-test")
    res = ceda.test_connection()
    assert res["connected"] is False
    assert res["status"] == "UNAVAILABLE"

    dg = DataGovInConnector(api_key="dummy-key-test")
    dg_res = dg.test_connection()
    assert dg_res["connected"] is False

    nasa = NASAPowerConnector()
    nasa_res = nasa.test_connection()
    assert nasa_res["connected"] is False
    assert nasa_res["status"] == "UNAVAILABLE"


# ---------------------------------------------------------------------------
# 2. FORECASTING & ZERO-LEAKAGE TESTS
# ---------------------------------------------------------------------------


def _make_synthetic_series(n_days: int = 200) -> pd.DataFrame:
    dates = pd.date_range("2025-06-01", periods=n_days, freq="D")
    t = np.arange(n_days)
    prices = 2000.0 + 300.0 * np.sin(2 * np.pi * t / 45.0) + 1.5 * t
    return pd.DataFrame(
        {
            "arrival_date": dates.strftime("%Y-%m-%d"),
            "min_price": prices - 120.0,
            "max_price": prices + 120.0,
            "modal_price": prices,
            "clean_modal_price": prices,
            "arrival_quantity": 500.0 - 0.1 * (prices - 2000.0),
            "is_imputed": False,
            "is_outlier": False,
        }
    )


def test_no_future_data_leakage_in_features():
    df_orig = _make_synthetic_series(160)
    df_perturbed = df_orig.copy()
    # Perturb the last 20 future days dramatically
    df_perturbed.loc[140:, "clean_modal_price"] = 9999.0
    df_perturbed.loc[140:, "modal_price"] = 9999.0

    feat_orig = build_supervised_features(df_orig, pd.DataFrame(), horizon=14)
    feat_pert = build_supervised_features(df_perturbed, pd.DataFrame(), horizon=14)

    feature_cols = [c for c in feat_orig.columns if c not in ("target_price", "target_is_actual", "arrival_date")]
    # Features at any origin date t <= index 139 must be IDENTICAL!
    pd.testing.assert_frame_equal(
        feat_orig.iloc[:139][feature_cols],
        feat_pert.iloc[:139][feature_cols],
    )


def test_forecasting_horizons_baselines_and_insufficient_history():
    df = _make_synthetic_series(220)
    for h in [7, 14, 21, 28]:
        res = evaluate_and_forecast_horizon(df, pd.DataFrame(), horizon=h)
        assert res["status"] == "OK"
        assert res["horizon_days"] == h
        assert res["p10"] <= res["p50"] <= res["p90"]
        assert res["direction"] in ("UP", "DOWN", "STABLE")
        assert res["stable_threshold_pct"] == 2.5
        assert "Historical Prices" in res["signals_used"]
        model_names = [m["model_name"] for m in res["all_models"]]
        assert "Persistence" in model_names
        assert "SeasonalNaive" in model_names
        assert "Statsmodels_ETS" in model_names
        assert "Statsmodels_ARIMA" in model_names

    short_df = _make_synthetic_series(30)
    short_res = evaluate_and_forecast_horizon(short_df, pd.DataFrame(), horizon=14)
    assert short_res["status"] == "INSUFFICIENT_DATA"
    assert "Insufficient" in short_res["message"]


# ---------------------------------------------------------------------------
# 3. FINANCIAL CALCULATIONS & FARMER DECISION ENGINE INVARIANTS
# ---------------------------------------------------------------------------


def test_financial_formulas_and_break_even_exactness():
    tp = compute_transport_per_quintal(
        quantity_quintals=25.0,
        distance_km=100.0,
        per_km_cost=30.0,
        vehicle_capacity_quintals=50.0,
        loading_cost_per_quintal=15.0,
        unloading_cost_per_quintal=15.0,
    )
    assert tp == 150.0  # (3000 / 25) + 15 + 15

    today = compute_sell_today_net(
        gross_price_per_quintal=2000.0,
        quantity_quintals=25.0,
        transport_per_quintal=50.0,
        handling_per_quintal=20.0,
        transit_loss_pct=1.0,
    )
    assert today["net_per_quintal"] < 2000.0
    assert today["total_lot_net"] == round(today["net_per_quintal"] * 25.0, 2)

    be = compute_break_even_future_price(
        target_net_today_per_quintal=today["net_per_quintal"],
        horizon_days=14,
        storage_loss_pct=8.0,
        storage_cost_per_quintal_per_day=5.0,
        transit_loss_pct=1.0,
        transport_per_quintal=50.0,
        handling_per_quintal=20.0,
    )
    assert be is not None
    wait_at_be = compute_wait_net(
        expected_future_price_per_quintal=be,
        quantity_quintals=25.0,
        horizon_days=14,
        storage_loss_pct=8.0,
        storage_cost_per_quintal_per_day=5.0,
        transit_loss_pct=1.0,
        transport_per_quintal=50.0,
        handling_per_quintal=20.0,
    )
    assert abs(wait_at_be["net_per_quintal"] - today["net_per_quintal"]) < 2.0


def test_tomato_perishability_invariant_even_with_bullish_forecast():
    bullish_forecast = {
        "status": "OK",
        "latest_date": "2026-12-05",
        "current_price": 1800.0,
        "source_type": "SIMULATED_DEMO_DATA",
        "source_name": "Test",
        "horizons": {
            "14": {
                "horizon_days": 14,
                "status": "OK",
                "p10": 2600.0,
                "p50": 3200.0,
                "p90": 3800.0,
                "direction": "UPWARD",
                "selected_model": "Ridge_Price",
                "beats_baseline": True,
                "confidence": {"level": "MEDIUM", "score": 68, "reasons": []},
            },
            "21": {"horizon_days": 21, "status": "OK", "p10": 2800.0, "p50": 3500.0, "p90": 4000.0, "direction": "UPWARD", "selected_model": "Ridge_Price", "beats_baseline": True, "confidence": {"level": "MEDIUM", "score": 65, "reasons": []}},
            "28": {"horizon_days": 28, "status": "OK", "p10": 2900.0, "p50": 3600.0, "p90": 4200.0, "direction": "UPWARD", "selected_model": "Ridge_Price", "beats_baseline": True, "confidence": {"level": "MEDIUM", "score": 62, "reasons": []}},
        },
        "overall_confidence": {"level": "MEDIUM", "score": 68, "reasons": []},
    }
    res = evaluate_farmer_decision(
        {
            "crop": "Tomato",
            "current_mandi": "Kurnool",
            "quantity_quintals": 25.0,
            "urgency_level": "flexible",
            "storage_available": True,
            "storage_type": "Basic Ventilated / Crates",
        },
        persist_log=False,
        forecast_override=bullish_forecast,
    )
    # Tomato max holding is 5 days; must NEVER recommend WAIT or PARTIAL SELL for 14-28d!
    assert res["recommended_action"] in ("SELL NOW", "SELL AT ANOTHER MANDI")
    assert res["wait_options"] == []


def test_urgency_immediate_never_recommends_wait():
    bullish_onion = {
        "status": "OK",
        "latest_date": "2026-12-05",
        "current_price": 2000.0,
        "source_type": "VERIFIED_SOURCE_DATA",
        "source_name": "Test",
        "horizons": {
            "14": {
                "horizon_days": 14,
                "status": "OK",
                "p10": 2800.0,
                "p50": 3200.0,
                "p90": 3600.0,
                "direction": "UPWARD",
                "selected_model": "Ridge_Price",
                "beats_baseline": True,
                "confidence": {"level": "HIGH", "score": 82, "reasons": []},
            }
        },
        "overall_confidence": {"level": "HIGH", "score": 82, "reasons": []},
    }
    res = evaluate_farmer_decision(
        {
            "crop": "Onion",
            "current_mandi": "Kurnool",
            "quantity_quintals": 30.0,
            "urgency_level": "immediate",
            "storage_available": True,
            "storage_type": "Basic Ventilated Structure",
        },
        persist_log=False,
        forecast_override=bullish_onion,
    )
    assert res["recommended_action"] in ("SELL NOW", "SELL AT ANOTHER MANDI")


def test_onion_wait_and_partial_sell_calculation():
    bullish_onion = {
        "status": "OK",
        "latest_date": "2026-12-05",
        "current_price": 2100.0,
        "source_type": "SIMULATED_DEMO_DATA",
        "source_name": "Test",
        "horizons": {
            "14": {
                "horizon_days": 14,
                "status": "OK",
                "p10": 2700.0,
                "p50": 3100.0,
                "p90": 3450.0,
                "direction": "UPWARD",
                "selected_model": "Ridge_Price",
                "beats_baseline": True,
                "confidence": {"level": "MEDIUM", "score": 70, "reasons": []},
            }
        },
        "overall_confidence": {"level": "MEDIUM", "score": 70, "reasons": []},
    }
    res = evaluate_farmer_decision(
        {
            "crop": "Onion",
            "current_mandi": "Kurnool",
            "quantity_quintals": 40.0,
            "urgency_level": "flexible",
            "storage_available": True,
            "storage_type": "Basic Ventilated Structure",
            "allow_partial_sell": True,
        },
        persist_log=False,
        forecast_override=bullish_onion,
    )
    assert res["recommended_action"] in ("WAIT", "PARTIAL SELL")
    assert "option_differences" in res
    assert res["partial_sell_option"] is not None
    ps = res["partial_sell_option"]
    assert ps["sell_now_quintals"] + ps["hold_quintals"] == 40.0
    assert abs(ps["combined_total_lot_net"] - (ps["sell_now_lot_net"] + ps["hold_lot_net"])) < 1.0


def test_groundnut_moisture_safety_invariants():
    res_unknown = evaluate_farmer_decision(
        {
            "crop": "Groundnut",
            "current_mandi": "Kurnool",
            "quantity_quintals": 30.0,
            "storage_available": True,
            "groundnut_moisture_status": "unknown",
        },
        persist_log=False,
    )
    assert res_unknown["recommended_action"] == "CHECK MOISTURE"

    res_damp = evaluate_farmer_decision(
        {
            "crop": "Groundnut",
            "current_mandi": "Kurnool",
            "quantity_quintals": 30.0,
            "storage_available": True,
            "groundnut_moisture_status": "needs_drying",
            "groundnut_moisture_pct": 12.5,
        },
        persist_log=False,
    )
    assert res_damp["recommended_action"] == "DRY FIRST"


def test_haversine_sanity():
    dist = haversine_km(15.8281, 78.0373, 15.6279, 77.2750)  # Kurnool to Adoni
    assert 75.0 < dist < 95.0


# ---------------------------------------------------------------------------
# 4. FASTAPI ENDPOINT INTEGRATION TESTS
# ---------------------------------------------------------------------------


def test_fastapi_endpoints():
    init_db()
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 200

        filters = client.get("/api/market/filters")
        assert filters.status_code == 200
        assert "Tomato" in filters.json()["commodities"]

        prices = client.get("/api/market/prices?commodity=Tomato&market=Kurnool")
        assert prices.status_code == 200
        assert prices.json()["available"] is True

        sparse = client.get("/api/forecast?crop=Fresh%20Green%20Chilli&market=Dhone")
        assert sparse.status_code == 200
        assert sparse.json()["status"] == "INSUFFICIENT_DATA"

        scenarios = client.get("/api/advisory/scenarios")
        assert scenarios.status_code == 200
        sc_list = scenarios.json()["scenarios"]
        assert len(sc_list) == 3
        actions = {s["id"]: s["result"]["recommended_action"] for s in sc_list}
        assert actions["tomato_kurnool"] in ("SELL NOW", "SELL AT ANOTHER MANDI")
        assert actions["groundnut_kurnool"] == "CHECK MOISTURE"
        assert "telugu" in sc_list[0]["result"]["sms_summary"]

        bad_upload = client.post(
            "/api/data/upload",
            files={"file": ("invalid.csv", b"a,b\n1,2\n", "text/csv")},
        )
        assert bad_upload.status_code == 400
