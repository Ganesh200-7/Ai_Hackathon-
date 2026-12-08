"""FastAPI API routes for Mandi Mitra."""
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile

from app.config import REPORTS_DIR, settings
from app.database.db import (
    get_all_source_statuses,
    list_dataset_uploads,
    list_transport_rates,
    upsert_transport_rate,
)
from app.models.schemas import (
    AdvisoryRequest,
    CropProfileUpdate,
    TransportRateUpdate,
    UpdateTriggerRequest,
)
from app.services.advisory_service import (
    evaluate_farmer_decision,
    run_economic_backtest,
)
from app.services.connectors import (
    CEDAConnector,
    DataGovInConnector,
    NASAPowerConnector,
)
from app.services.data_service import (
    import_uploaded_dataset,
    load_data_quality_report,
)
from app.services.forecast_service import (
    generate_all_forecasts,
    get_cached_or_live_forecast,
)
from app.services.market_service import (
    compare_nearby_mandis,
    get_market_filters,
    get_weather_and_arrival_intelligence,
    load_crop_profiles,
    query_market_prices,
    update_crop_profile_config,
)

router = APIRouter(prefix="/api", tags=["Mandi Mitra"])


@router.get("/health")
def health_check():
    return {"status": "ok", "service": "Mandi Mitra Backend"}


@router.get("/system/data-source-status")
def get_data_source_status(refresh: bool = Query(False, description="Run live connection checks")):
    existing = get_all_source_statuses()
    if refresh or not existing:
        ceda_res = CEDAConnector().test_connection()
        dg_res = DataGovInConnector().test_connection()
        nasa_res = NASAPowerConnector().test_connection()
        load_data_quality_report()
        existing = get_all_source_statuses()
        live_checks = {"ceda": ceda_res, "data_gov_in": dg_res, "nasa_power": nasa_res}
    else:
        live_checks = None

    return {
        "sources": existing,
        "live_checks": live_checks,
        "uploads": list_dataset_uploads(),
        "env_flags": {
            "ceda_configured": settings.ceda_configured,
            "data_gov_configured": settings.data_gov_configured,
            "nasa_power_requires_key": False,
        },
    }


@router.post("/system/update")
def trigger_data_update(body: UpdateTriggerRequest):
    from run_update import execute_pipeline

    summary = execute_pipeline(retrain=body.retrain)
    return summary


@router.get("/market/filters")
def market_filters():
    return get_market_filters()


@router.get("/market/prices")
def market_prices(
    state: Optional[str] = None,
    district: Optional[str] = None,
    commodity: Optional[str] = None,
    market: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = Query(365, ge=10, le=2000),
):
    return query_market_prices(
        state=state,
        district=district,
        commodity=commodity,
        market=market,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
    )


@router.get("/market/compare")
def market_compare(
    crop: str = Query(..., description="Crop name"),
    origin_mandi: str = Query(..., description="Origin mandi"),
    quantity_quintals: float = Query(20.0, gt=0, le=5000),
    buyer_offer_per_quintal: Optional[float] = Query(None, ge=0),
):
    return compare_nearby_mandis(
        crop=crop,
        origin_mandi=origin_mandi,
        quantity_quintals=quantity_quintals,
        buyer_offer_per_quintal=buyer_offer_per_quintal,
    )


@router.get("/forecast")
def get_forecast(crop: str = Query(...), market: str = Query(...)):
    return get_cached_or_live_forecast(crop=crop, market=market)


@router.get("/forecast/evaluation")
def get_forecast_evaluation():
    cache = generate_all_forecasts(force_refresh=False)
    return {
        "generated_at": cache.get("generated_at"),
        "evaluation_table": cache.get("evaluation_table", []),
    }


@router.post("/advisory")
def create_advisory(payload: AdvisoryRequest):
    return evaluate_farmer_decision(payload.model_dump(), persist_log=True)


@router.get("/advisory/scenarios")
def get_demo_scenarios():
    """
    Dynamically evaluate the three required hackathon demonstration scenarios
    through the real decision engine (zero hardcoded outcomes).
    """
    scenarios = [
        {
            "id": "tomato_kurnool",
            "title": "Scenario 1: Tomato Farmer (No Storage)",
            "subtitle": "25 quintals Tomato in Kurnool, no cold storage, moderate urgency",
            "request": {
                "crop": "Tomato",
                "current_mandi": "Kurnool",
                "quantity_quintals": 25.0,
                "urgency_level": "moderate",
                "storage_available": False,
                "allow_partial_sell": False,
            },
        },
        {
            "id": "onion_kurnool",
            "title": "Scenario 2: Onion Farmer (Ventilated Storage Available)",
            "subtitle": "40 quintals Onion in Kurnool with Basic Ventilated Structure, flexible urgency",
            "request": {
                "crop": "Onion",
                "current_mandi": "Kurnool",
                "quantity_quintals": 40.0,
                "urgency_level": "flexible",
                "storage_available": True,
                "storage_type": "Basic Ventilated Structure",
                "allow_partial_sell": True,
            },
        },
        {
            "id": "groundnut_kurnool",
            "title": "Scenario 3: Groundnut Farmer (Moisture Unknown)",
            "subtitle": "30 quintals Groundnut in Kurnool, storage available, moisture status unknown",
            "request": {
                "crop": "Groundnut",
                "current_mandi": "Kurnool",
                "quantity_quintals": 30.0,
                "urgency_level": "flexible",
                "storage_available": True,
                "storage_type": "Dry Sack Godown (<=8% Moisture)",
                "groundnut_moisture_status": "unknown",
            },
        },
    ]
    out = []
    for s in scenarios:
        res = evaluate_farmer_decision(s["request"], persist_log=False)
        out.append({"id": s["id"], "title": s["title"], "subtitle": s["subtitle"], "input": s["request"], "result": res})
    return {"scenarios": out}


@router.get("/crops")
def list_crops():
    return {"crops": load_crop_profiles()}


@router.put("/crops")
def update_crop(payload: CropProfileUpdate):
    try:
        updated = update_crop_profile_config(
            crop_name=payload.crop_name,
            max_advisable_holding_days=payload.max_advisable_holding_days,
            storage_type=payload.storage_type,
            default_cost_per_quintal_per_day=payload.default_cost_per_quintal_per_day,
            default_loss_pct_for_horizon=payload.default_loss_pct_for_horizon,
        )
        return {"status": "ok", "crop": updated}
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.get("/transport-rates")
def get_transport_rates(origin_mandi: Optional[str] = None):
    return {"rate_cards": list_transport_rates(origin_mandi=origin_mandi)}


@router.put("/transport-rates")
def save_transport_rate(payload: TransportRateUpdate):
    saved = upsert_transport_rate(payload.model_dump())
    return {"status": "ok", "rate_card": saved}


@router.get("/weather-arrivals")
def weather_arrivals(crop: str = Query(...), market: str = Query(...)):
    return get_weather_and_arrival_intelligence(crop=crop, market=market)


@router.post("/data/upload")
async def upload_dataset(file: UploadFile = File(...)):
    if not file.filename:
        raise HTTPException(status_code=400, detail="Missing filename.")
    content = await file.read()
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        res = import_uploaded_dataset(content, file.filename)
        generate_all_forecasts(force_refresh=True)
        return res
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to import dataset: {exc}")


@router.get("/reports/summary")
def reports_summary():
    dq = load_data_quality_report()
    eval_summary = generate_all_forecasts(force_refresh=False).get("evaluation_table", [])
    backtest_path = REPORTS_DIR / "economic_backtest_report.json"
    backtest = None
    if backtest_path.exists():
        import json

        with open(backtest_path, "r", encoding="utf-8") as f:
            backtest = json.load(f)
    return {
        "data_quality": dq,
        "model_evaluation": eval_summary,
        "economic_backtest": backtest,
        "sources": get_all_source_statuses(),
        "uploads": list_dataset_uploads(),
    }


@router.post("/reports/economic-backtest")
def run_backtest_endpoint(origin_mandi: str = Query("Kurnool"), quantity_quintals: float = Query(25.0, gt=0)):
    return run_economic_backtest(origin_mandi=origin_mandi, quantity_quintals=quantity_quintals)
