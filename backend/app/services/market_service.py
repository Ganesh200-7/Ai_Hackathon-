"""Market exploration, crop profile management, transport rate cards, and weather-arrival intelligence."""
import json
from typing import Any, Dict, List, Optional

import numpy as np
import pandas as pd

from app.config import CROP_PROFILES_PATH, settings
from app.core.calculations import (
    compute_sell_today_net,
    compute_transport_per_quintal,
    estimate_road_distance_km,
)
from app.database.db import list_transport_rates, upsert_transport_rate
from app.services.data_service import load_cleaned_market_data
from app.services.weather_service import get_mandi_coords, get_weather_summary


def load_crop_profiles() -> List[Dict[str, Any]]:
    if not CROP_PROFILES_PATH.exists():
        return []
    with open(CROP_PROFILES_PATH, "r", encoding="utf-8") as f:
        return json.load(f).get("crops", [])


def get_crop_profile(crop_name: str) -> Optional[Dict[str, Any]]:
    target = crop_name.strip().lower()
    for profile in load_crop_profiles():
        if profile["crop_name"].lower() == target:
            return profile
        if any(a.lower() == target for a in profile.get("aliases", [])):
            return profile
    return None


def update_crop_profile_config(
    crop_name: str,
    max_advisable_holding_days: Optional[int] = None,
    storage_type: Optional[str] = None,
    default_cost_per_quintal_per_day: Optional[float] = None,
    default_loss_pct_for_horizon: Optional[float] = None,
) -> Dict[str, Any]:
    with open(CROP_PROFILES_PATH, "r", encoding="utf-8") as f:
        doc = json.load(f)

    updated = None
    for crop in doc.get("crops", []):
        if crop["crop_name"].lower() == crop_name.strip().lower():
            if max_advisable_holding_days is not None:
                crop["max_advisable_holding_days"] = int(max_advisable_holding_days)
            if storage_type:
                for st in crop.get("storage_types", []):
                    if st["type"].lower() == storage_type.strip().lower():
                        if default_cost_per_quintal_per_day is not None:
                            st["default_cost_per_quintal_per_day"] = float(default_cost_per_quintal_per_day)
                            st["cost_is_assumed"] = False
                        if default_loss_pct_for_horizon is not None:
                            st["default_loss_pct_for_horizon"] = float(default_loss_pct_for_horizon)
            updated = crop
            break

    if not updated:
        raise ValueError(f"Crop profile '{crop_name}' not found.")

    with open(CROP_PROFILES_PATH, "w", encoding="utf-8") as f:
        json.dump(doc, f, indent=2, ensure_ascii=False)
    return updated


def get_transport_card(origin_mandi: str, destination_mandi: str) -> Dict[str, Any]:
    """
    Lookup transport rate card from SQLite; if pair is absent, build a clearly labelled
    Haversine-derived estimated rate card so any mandi pair works seamlessly.
    """
    cards = list_transport_rates()
    for c in cards:
        if (
            c["origin_mandi"].lower() == origin_mandi.strip().lower()
            and c["destination_mandi"].lower() == destination_mandi.strip().lower()
        ):
            return c
    # Check symmetric reverse route if exists
    for c in cards:
        if (
            c["origin_mandi"].lower() == destination_mandi.strip().lower()
            and c["destination_mandi"].lower() == origin_mandi.strip().lower()
        ):
            rev = dict(c)
            rev["origin_mandi"] = origin_mandi
            rev["destination_mandi"] = destination_mandi
            return rev

    # Fallback: Haversine + configurable road multiplier (explicitly marked estimated)
    c1 = get_mandi_coords(origin_mandi)
    c2 = get_mandi_coords(destination_mandi)
    if origin_mandi.strip().lower() == destination_mandi.strip().lower():
        dist_km = 8.0
        per_km = 18.0
        cap = 25.0
        vehicle = "Local Auto / Trolley"
        transit_loss = 0.5
    elif c1 and c2:
        dist_km = estimate_road_distance_km(
            c1["latitude"],
            c1["longitude"],
            c2["latitude"],
            c2["longitude"],
            multiplier=settings.road_distance_multiplier,
        )
        per_km = 30.0 if dist_km < 120 else 38.0
        cap = 40.0 if dist_km < 120 else 70.0
        vehicle = "Light Commercial Vehicle (Estimated)" if dist_km < 120 else "Medium Truck (Estimated)"
        transit_loss = round(min(4.5, 0.8 + dist_km * 0.008), 2)
    else:
        dist_km = 85.0
        per_km = 30.0
        cap = 40.0
        vehicle = "Estimated Regional Vehicle"
        transit_loss = 1.5

    return {
        "origin_mandi": origin_mandi,
        "destination_mandi": destination_mandi,
        "distance_km": dist_km,
        "distance_is_estimated": True,
        "vehicle_type": vehicle,
        "vehicle_capacity_quintals": cap,
        "per_km_cost": per_km,
        "loading_cost_per_quintal": 15.0,
        "unloading_cost_per_quintal": 15.0,
        "handling_cost_per_quintal": 20.0,
        "transit_loss_pct": transit_loss,
        "is_simulated": True,
        "quotation_source": f"HAVERSINE_ESTIMATED ({settings.road_distance_multiplier}x road multiplier)",
    }


def get_market_filters() -> Dict[str, Any]:
    df = load_cleaned_market_data()
    if df.empty:
        return {"states": [], "districts": [], "commodities": [], "markets": [], "date_range": {}}

    actual = df[~df["is_imputed"].astype(bool)] if "is_imputed" in df.columns else df
    pair_counts = actual.groupby(["market", "commodity"]).size()
    established_pairs = set(pair_counts[pair_counts >= 10].index.tolist())
    if established_pairs:
        mask = [(m, c) in established_pairs for m, c in zip(df["market"], df["commodity"])]
        filtered = df.loc[mask]
        if not filtered.empty:
            df = filtered

    return {
        "states": sorted(df["state"].dropna().unique().tolist()),
        "districts": sorted(df["district"].dropna().unique().tolist()),
        "commodities": sorted(df["commodity"].dropna().unique().tolist()),
        "markets": sorted(df["market"].dropna().unique().tolist()),
        "state_markets": {
            s: sorted(g["market"].dropna().unique().tolist()) for s, g in df.groupby("state")
        },
        "state_districts": {
            s: sorted(g["district"].dropna().unique().tolist()) for s, g in df.groupby("state")
        },
        "date_range": {
            "min": str(df["arrival_date"].min()),
            "max": str(df["arrival_date"].max()),
        },
        "market_commodities": {
            m: sorted(g["commodity"].unique().tolist()) for m, g in df.groupby("market")
        },
    }


def query_market_prices(
    state: Optional[str] = None,
    district: Optional[str] = None,
    commodity: Optional[str] = None,
    market: Optional[str] = None,
    start_date: Optional[str] = None,
    end_date: Optional[str] = None,
    limit: int = 365,
) -> Dict[str, Any]:
    df = load_cleaned_market_data()
    if df.empty:
        return {"records": [], "summary": {}, "available": False}

    sub = df.copy()
    if state:
        sub = sub[sub["state"].str.lower() == state.strip().lower()]
    if district:
        sub = sub[sub["district"].str.lower() == district.strip().lower()]
    if commodity:
        sub = sub[sub["commodity"].str.lower() == commodity.strip().lower()]
    if market:
        sub = sub[sub["market"].str.lower() == market.strip().lower()]
    if start_date:
        sub = sub[sub["arrival_date"] >= start_date]
    if end_date:
        sub = sub[sub["arrival_date"] <= end_date]

    sub = sub.sort_values("arrival_date")
    if sub.empty:
        return {"records": [], "summary": {}, "available": False}

    actual_sub = sub[~sub["is_imputed"].astype(bool)]
    latest_row = actual_sub.iloc[-1] if not actual_sub.empty else sub.iloc[-1]
    prev_row = actual_sub.iloc[-8] if len(actual_sub) >= 8 else (actual_sub.iloc[0] if not actual_sub.empty else sub.iloc[0])

    latest_modal = float(latest_row["modal_price"])
    prev_modal = float(prev_row["modal_price"])
    change_7d_pct = round(((latest_modal - prev_modal) / max(prev_modal, 1.0)) * 100.0, 2)

    recent_30 = actual_sub.tail(30)
    summary = {
        "latest_date": str(latest_row["arrival_date"]),
        "latest_modal_price": round(latest_modal, 2),
        "latest_min_price": round(float(latest_row["min_price"]), 2),
        "latest_max_price": round(float(latest_row["max_price"]), 2),
        "change_7d_pct": change_7d_pct,
        "avg_30d_modal_price": round(float(recent_30["modal_price"].mean()), 2) if not recent_30.empty else None,
        "avg_30d_arrival_quantity": (
            round(float(recent_30["arrival_quantity"].dropna().mean()), 1)
            if recent_30["arrival_quantity"].notna().any()
            else None
        ),
        "observations_count": int(len(actual_sub)),
        "outliers_count": int(sub["is_outlier"].astype(bool).sum()),
        "imputed_count": int(sub["is_imputed"].astype(bool).sum()),
        "source_type": str(latest_row["source_type"]),
        "source_name": str(latest_row["source_name"]),
        "variety": str(latest_row["variety"]),
    }

    records = sub.tail(limit).replace({float("nan"): None}).to_dict(orient="records")
    return {"records": records, "summary": summary, "available": True}


def compare_nearby_mandis(
    crop: str,
    origin_mandi: str,
    quantity_quintals: float = 20.0,
    buyer_offer_per_quintal: Optional[float] = None,
    preferred_mandis: Optional[List[str]] = None,
    transit_loss_multiplier: float = 1.0,
    transport_cost_multiplier: float = 1.0,
) -> Dict[str, Any]:
    """Compare today's selling outcome across all available mandis ranked by net realisation."""
    df = load_cleaned_market_data()
    if df.empty:
        return {"comparisons": [], "best_mandi": None, "origin_mandi": origin_mandi}

    crop_df = df[(df["commodity"].str.lower() == crop.strip().lower()) & (~df["is_imputed"].astype(bool))]
    if crop_df.empty:
        return {"comparisons": [], "best_mandi": None, "origin_mandi": origin_mandi}

    # Latest actual observation per market
    latest_by_market = (
        crop_df.sort_values("arrival_date").groupby("market", as_index=False).last()
    )
    # Scope nearby comparisons to same state when no explicit preferred_mandis are requested
    origin_rows = latest_by_market[latest_by_market["market"].str.lower() == origin_mandi.strip().lower()]
    if not preferred_mandis and not origin_rows.empty:
        origin_state = str(origin_rows["state"].iloc[0])
        same_state = latest_by_market[latest_by_market["state"] == origin_state]
        if not same_state.empty:
            latest_by_market = same_state
    if preferred_mandis:
        pref_set = {m.strip().lower() for m in preferred_mandis} | {origin_mandi.strip().lower()}
        filtered = latest_by_market[latest_by_market["market"].str.lower().isin(pref_set)]
        if not filtered.empty:
            latest_by_market = filtered

    coords_map = {}
    from app.services.weather_service import load_mandi_coordinates

    for mc in load_mandi_coordinates():
        coords_map[mc["market"].lower()] = mc

    comparisons: List[Dict[str, Any]] = []
    for _, row in latest_by_market.iterrows():
        dest = str(row["market"])
        is_origin = dest.lower() == origin_mandi.strip().lower()
        reported_modal = float(row["modal_price"])
        effective_offer = (
            float(buyer_offer_per_quintal)
            if (is_origin and buyer_offer_per_quintal is not None and buyer_offer_per_quintal > 0)
            else reported_modal
        )

        card = get_transport_card(origin_mandi, dest)
        m_meta = coords_map.get(dest.lower(), {})
        market_fee_pct = float(m_meta.get("market_fee_pct", settings.default_market_fee_pct))
        commission_pct = float(m_meta.get("commission_pct", settings.default_commission_pct))

        base_transport = compute_transport_per_quintal(
            quantity_quintals=quantity_quintals,
            distance_km=float(card["distance_km"]),
            per_km_cost=float(card["per_km_cost"]),
            vehicle_capacity_quintals=float(card["vehicle_capacity_quintals"]),
            loading_cost_per_quintal=float(card["loading_cost_per_quintal"]),
            unloading_cost_per_quintal=float(card["unloading_cost_per_quintal"]),
        )
        transport_pq = round(base_transport * transport_cost_multiplier, 2)
        handling_pq = round(float(card["handling_cost_per_quintal"]), 2)
        transit_loss_pct = round(float(card["transit_loss_pct"]) * transit_loss_multiplier, 2)

        net = compute_sell_today_net(
            gross_price_per_quintal=effective_offer,
            quantity_quintals=quantity_quintals,
            transport_per_quintal=transport_pq,
            handling_per_quintal=handling_pq,
            transit_loss_pct=transit_loss_pct,
            market_fee_pct=market_fee_pct,
            commission_pct=commission_pct,
        )

        comparisons.append(
            {
                "market": dest,
                "district": str(row["district"]),
                "is_origin": is_origin,
                "latest_date": str(row["arrival_date"]),
                "reported_modal_price": round(reported_modal, 2),
                "price_used_for_calculation": round(effective_offer, 2),
                "used_buyer_offer": bool(is_origin and buyer_offer_per_quintal is not None and buyer_offer_per_quintal > 0),
                "distance_km": float(card["distance_km"]),
                "distance_is_estimated": bool(card["distance_is_estimated"]),
                "vehicle_type": card["vehicle_type"],
                "transport_per_quintal": transport_pq,
                "handling_per_quintal": handling_pq,
                "transit_loss_pct": transit_loss_pct,
                "selling_expenses_per_quintal": net["selling_expenses_per_quintal"],
                "net_per_quintal": net["net_per_quintal"],
                "total_lot_net": net["total_lot_net"],
                "transport_is_simulated": bool(card["is_simulated"]),
                "quotation_source": card["quotation_source"],
                "price_source_type": str(row["source_type"]),
            }
        )

    comparisons.sort(key=lambda x: x["net_per_quintal"], reverse=True)
    return {
        "crop": crop,
        "origin_mandi": origin_mandi,
        "quantity_quintals": quantity_quintals,
        "best_mandi": comparisons[0] if comparisons else None,
        "comparisons": comparisons,
    }


def get_weather_and_arrival_intelligence(crop: str, market: str) -> Dict[str, Any]:
    """Analyze historical arrival volumes, weather signals, and empirical correlations."""
    weather = get_weather_summary(market, days=45)
    df = load_cleaned_market_data()
    sub = df[
        (df["commodity"].str.lower() == crop.strip().lower())
        & (df["market"].str.lower() == market.strip().lower())
        & (~df["is_imputed"].astype(bool))
    ].sort_values("arrival_date")

    if sub.empty:
        return {
            "crop": crop,
            "market": market,
            "weather": weather,
            "arrivals_available": False,
            "message": f"No market records found for {crop} at {market}.",
            "explanations": ["Market price and arrival observations are unavailable for this selection."],
            "combined_series": [],
        }

    recent = sub.tail(45).copy()
    arr_series = pd.to_numeric(recent["arrival_quantity"], errors="coerce")
    arrivals_available = bool(arr_series.notna().sum() >= 5)

    explanations: List[str] = []
    arrival_change_pct: Optional[float] = None
    corr_price_arrival: Optional[float] = None
    corr_price_rain: Optional[float] = None

    if arrivals_available:
        last_7 = float(arr_series.tail(7).mean())
        prev_14 = float(arr_series.iloc[-21:-7].mean()) if len(arr_series) >= 21 else float(arr_series.mean())
        if prev_14 > 0:
            arrival_change_pct = round(((last_7 - prev_14) / prev_14) * 100.0, 1)
            if arrival_change_pct > 10.0:
                explanations.append(
                    f"Recent market arrivals increased by {arrival_change_pct}% compared with the prior reporting window. Higher arrivals may contribute to downward price pressure."
                )
            elif arrival_change_pct < -10.0:
                explanations.append(
                    f"Recent market arrivals declined by {abs(arrival_change_pct)}% compared with the prior reporting window. Tighter arrivals may support firmer prices."
                )
            else:
                explanations.append(
                    f"Recent market arrivals are relatively steady ({arrival_change_pct:+.1f}% vs prior period)."
                )

        # Correlation across full observed history (non-causal descriptive association)
        full_valid = sub.dropna(subset=["arrival_quantity", "modal_price"])
        if len(full_valid) >= 15 and full_valid["arrival_quantity"].std() > 0:
            corr_price_arrival = round(float(full_valid["modal_price"].corr(full_valid["arrival_quantity"])), 3)
    else:
        explanations.append(
            "Arrival quantity data is unavailable for this dataset; price forecasting relies on historical price and weather signals."
        )

    # Merge weather onto recent price/arrival series for chart display
    w_hist = pd.DataFrame(weather.get("history", []))
    if not w_hist.empty:
        merged = recent.merge(
            w_hist[["date", "rainfall_mm", "temp_avg_c", "humidity_pct"]],
            left_on="arrival_date",
            right_on="date",
            how="left",
        )
        rain_7d = weather.get("rainfall_7d_mm") or 0.0
        if rain_7d > 20.0:
            explanations.append(
                f"Observed 7-day cumulative rainfall at {market} is {rain_7d} mm (NASA POWER). Heavy rainfall can slow harvesting/transport and increase perishability risk."
            )
        elif rain_7d > 0.5:
            explanations.append(
                f"Light observed rainfall ({rain_7d} mm over the past 7 days at {market}); monitor road/moisture conditions if holding crops."
            )
        else:
            explanations.append(
                f"Dry recent weather observed at {market} (0 mm 7-day rainfall from NASA POWER). Historical observations only — not a weather forecast."
            )

        valid_wr = merged.dropna(subset=["rainfall_mm", "modal_price"])
        if len(valid_wr) >= 10 and valid_wr["rainfall_mm"].std() > 0:
            corr_price_rain = round(float(valid_wr["modal_price"].corr(valid_wr["rainfall_mm"])), 3)
    else:
        merged = recent.copy()
        merged["rainfall_mm"] = None
        merged["temp_avg_c"] = None
        merged["humidity_pct"] = None

    explanations.append(
        "Note: Historical correlations between arrivals, rainfall, and price are statistical associations and do not imply guaranteed causation."
    )

    chart_cols = [
        "arrival_date",
        "modal_price",
        "arrival_quantity",
        "rainfall_mm",
        "temp_avg_c",
        "humidity_pct",
    ]
    combined = merged[chart_cols].replace({float("nan"): None}).to_dict(orient="records")

    return {
        "crop": crop,
        "market": market,
        "weather": weather,
        "arrivals_available": arrivals_available,
        "arrival_change_pct": arrival_change_pct,
        "price_arrival_correlation": corr_price_arrival,
        "price_rainfall_correlation": corr_price_rain,
        "explanations": explanations,
        "combined_series": combined,
    }
