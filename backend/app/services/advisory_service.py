"""Farmer Decision Engine, bilingual SMS summary generator, and economic backtesting."""
from datetime import datetime, timezone
import json
from typing import Any, Dict, List, Optional, Tuple

import numpy as np
import pandas as pd

from app.config import REPORTS_DIR, settings
from app.core.calculations import (
    compute_break_even_future_price,
    compute_sell_today_net,
    compute_transport_per_quintal,
    compute_wait_net,
)
from app.database.db import log_advisory
from app.models.forecasting import evaluate_and_forecast_horizon
from app.services.data_service import load_cleaned_market_data
from app.services.forecast_service import get_cached_or_live_forecast
from app.services.market_service import (
    compare_nearby_mandis,
    get_crop_profile,
    get_transport_card,
    get_weather_and_arrival_intelligence,
)
from app.services.weather_service import get_mandi_coords, load_weather_dataframe


def _select_storage_option(profile: Dict[str, Any], storage_available: bool, requested_type: Optional[str]) -> Dict[str, Any]:
    options = profile.get("storage_types", [])
    if not options:
        return {
            "type": "No Storage",
            "max_holding_days": 0,
            "default_loss_pct_for_horizon": 10.0,
            "default_cost_per_quintal_per_day": 5.0,
            "cost_is_assumed": True,
        }
    if not storage_available:
        return options[0]
    if requested_type:
        for opt in options:
            if opt["type"].lower() == requested_type.strip().lower():
                return opt
    # Default to first real storage option (index 1 if present)
    return options[1] if len(options) > 1 else options[0]


def generate_sms_summary(advisory: Dict[str, Any]) -> Dict[str, str]:
    """Generate short farmer-friendly English and Telugu SMS-style decision summaries."""
    crop = advisory["crop"]
    mandi = advisory["current_mandi"]
    action = advisory["recommended_action"]
    confidence = advisory["confidence"]
    curr_price = advisory.get("current_modal_price")
    best_alt = advisory.get("best_alternative_mandi")
    net_pq = advisory.get("recommended_net_per_quintal")
    total_net = advisory.get("recommended_total_lot_net")
    break_even = advisory.get("break_even_price_per_quintal")
    telugu_crop = advisory.get("telugu_crop_name", crop)

    curr_txt = f"₹{curr_price:,.0f}/q" if curr_price is not None else "unavailable"
    net_txt = f"₹{net_pq:,.0f}/q (Total ₹{total_net:,.0f})" if net_pq is not None and total_net is not None else "N/A"

    # English summary
    en_lines = [f"Mandi Mitra Advisory — {crop} ({mandi}):"]
    if curr_price is not None:
        en_lines.append(f"Current {mandi} modal price: {curr_txt}.")
    if action == "SELL AT ANOTHER MANDI" and best_alt:
        en_lines.append(
            f"{best_alt['market']} offers higher estimated net return ({net_txt}) after transport & expenses."
        )
    elif action == "WAIT":
        en_lines.append(
            f"Waiting {advisory.get('recommended_wait_days')} days under selected storage gives estimated net {net_txt}."
        )
    elif action == "PARTIAL SELL":
        en_lines.append(
            f"Sell 50% now and hold 50% to balance price upside and risk (combined est. net {net_txt})."
        )
    elif action == "CHECK MOISTURE":
        en_lines.append("Check kernel/pod moisture first! Safe Groundnut storage requires <=8% moisture.")
    elif action == "DRY FIRST":
        en_lines.append("Dry the produce to safe moisture before storing to avoid fungal/aflatoxin loss.")
    elif action == "SELL NOW":
        en_lines.append(f"Selling today at {mandi} gives best practical net return ({net_txt}).")
    else:
        en_lines.append("Insufficient verified price history for a reliable multi-week forecast.")

    if break_even is not None and action not in ("WAIT", "CHECK MOISTURE", "DRY FIRST"):
        en_lines.append(f"Break-even needed to justify waiting: ₹{break_even:,.0f}/q.")
    en_lines.append(f"Recommendation: {action}. Confidence: {confidence}.")
    en_lines.append("Estimate based on available market data, not a guaranteed price.")

    # Telugu summary
    te_action_map = {
        "SELL NOW": "ఈరోజే అమ్మండి (SELL NOW)",
        "SELL AT ANOTHER MANDI": "మరో మార్కెట్‌లో అమ్మండి (SELL AT ANOTHER MANDI)",
        "WAIT": "కొద్ది రోజులు వేచి ఉండండి (WAIT)",
        "PARTIAL SELL": "సగం ఇప్పుడు అమ్మి, సగం నిల్వ చేయండి (PARTIAL SELL)",
        "CHECK MOISTURE": "ముందు తేమ శాతాన్ని పరీక్షించండి (CHECK MOISTURE)",
        "DRY FIRST": "ముందు పంటను ఎండబెట్టండి (DRY FIRST)",
        "INSUFFICIENT DATA": "సరిపడా డేటా లేదు (INSUFFICIENT DATA)",
        "INSUFFICIENT DATA / NO RELIABLE RECOMMENDATION": "సరిపడా డేటా లేదు (INSUFFICIENT DATA)",
    }
    te_lines = [f"మీ {telugu_crop} పంటకు ప్రస్తుతం {mandi} మార్కెట్ ధర {curr_txt}."]
    if action == "SELL AT ANOTHER MANDI" and best_alt:
        te_lines.append(
            f"సమీప మార్కెట్లను పోలిస్తే {best_alt['market']}లో రవాణా ఖర్చుల తర్వాత మెరుగైన అంచనా నికర ఆదాయం ({net_txt}) లభించవచ్చు."
        )
    elif action == "WAIT":
        te_lines.append(
            f"ప్రస్తుత నిల్వ పరిస్థితుల్లో {advisory.get('recommended_wait_days')} రోజులు వేచి ఉంటే అంచనా నికర ఆదాయం {net_txt} రావచ్చు."
        )
    elif action == "PARTIAL SELL":
        te_lines.append(
            f"నష్టభయం తగ్గించడానికి 50% ఈరోజే అమ్మి, మిగిలిన 50% నిల్వ చేయడం మంచిది (అంచనా ఆదాయం {net_txt})."
        )
    elif action == "CHECK MOISTURE":
        te_lines.append("వేరుశెనగ నిల్వ చేయడానికి ముందు తేమ శాతం (<=8%) తప్పనిసరిగా పరీక్షించండి.")
    elif action == "DRY FIRST":
        te_lines.append("తేమ ఎక్కువగా ఉంది; నిల్వ చేసే ముందు పంటను పూర్తిగా ఎండబెట్టండి.")
    elif action == "SELL NOW":
        te_lines.append(f"ప్రస్తుత నిల్వ మరియు ఖర్చుల పరిస్థితుల్లో {mandi}లో ఈరోజే అమ్మడం సురక్షితం ({net_txt}).")
    else:
        te_lines.append("నమ్మకమైన అంచనాకు సరిపడా చారిత్రక మార్కెట్ డేటా అందుబాటులో లేదు.")

    if break_even is not None and action not in ("WAIT", "CHECK MOISTURE", "DRY FIRST"):
        te_lines.append(f"వేచి ఉండటానికి కనీసం ₹{break_even:,.0f}/q ధర అవసరం.")
    te_lines.append(f"సిఫార్సు: {te_action_map.get(action, action)}. నమ్మకం: {confidence}.")
    te_lines.append("ఇది అందుబాటులో ఉన్న మార్కెట్ డేటా ఆధారంగా చేసిన అంచనా మాత్రమే.")

    return {
        "english": "\n".join(en_lines),
        "telugu": "\n".join(te_lines),
    }


def evaluate_farmer_decision(
    req_dict: Dict[str, Any],
    *,
    persist_log: bool = True,
    transit_loss_multiplier: float = 1.0,
    transport_cost_multiplier: float = 1.0,
    forecast_override: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Core dynamic farmer decision engine comparing:
    A. Sell at current mandi today
    B. Sell at best nearby mandi today
    C. Wait for supported horizon (subject to perishability, storage, moisture & urgency constraints)
    D. Partial sell (50% today + 50% future) when feasible
    """
    crop = req_dict["crop"]
    current_mandi = req_dict["current_mandi"]
    qty = float(req_dict["quantity_quintals"])
    buyer_offer = req_dict.get("buyer_offer_per_quintal")
    deadline = req_dict.get("selling_deadline_days")
    urgency = req_dict.get("urgency_level", "moderate")
    storage_available = bool(req_dict.get("storage_available", False))
    storage_type_req = req_dict.get("storage_type")
    storage_cost_override = req_dict.get("storage_cost_per_quintal_per_day")
    storage_loss_override = req_dict.get("storage_loss_pct_override")
    moisture_status = req_dict.get("groundnut_moisture_status", "unknown")
    moisture_pct = req_dict.get("groundnut_moisture_pct")
    preferred_mandis = req_dict.get("preferred_mandis")
    allow_partial = bool(req_dict.get("allow_partial_sell", True))

    profile = get_crop_profile(crop) or {
        "crop_name": crop,
        "telugu_name": crop,
        "perishability": "MEDIUM",
        "requires_moisture_check": False,
        "max_advisable_holding_days": 14,
        "storage_types": [],
        "warnings": [],
    }
    storage_opt = _select_storage_option(profile, storage_available, storage_type_req)
    storage_cost_pd = (
        float(storage_cost_override)
        if storage_cost_override is not None
        else float(storage_opt.get("default_cost_per_quintal_per_day", 5.0))
    )
    storage_loss_pct = (
        float(storage_loss_override)
        if storage_loss_override is not None
        else float(storage_opt.get("default_loss_pct_for_horizon", 8.0))
    ) * transit_loss_multiplier
    storage_max_days = int(storage_opt.get("max_holding_days", 0)) if storage_available else 0

    # Nearby market today comparison (Option A + Option B)
    nearby = compare_nearby_mandis(
        crop=profile["crop_name"],
        origin_mandi=current_mandi,
        quantity_quintals=qty,
        buyer_offer_per_quintal=buyer_offer,
        preferred_mandis=preferred_mandis,
        transit_loss_multiplier=transit_loss_multiplier,
        transport_cost_multiplier=transport_cost_multiplier,
    )
    comparisons = nearby.get("comparisons", [])
    sell_now_opt = next((c for c in comparisons if c["is_origin"]), None)
    best_today_opt = nearby.get("best_mandi")
    alt_mandis = [c for c in comparisons if not c["is_origin"]]
    best_alt_opt = alt_mandis[0] if alt_mandis else None

    forecast_bundle = forecast_override or get_cached_or_live_forecast(profile["crop_name"], current_mandi)
    horizons = forecast_bundle.get("horizons", {})
    latest_date = forecast_bundle.get("latest_date") or (sell_now_opt["latest_date"] if sell_now_opt else None)
    current_modal = forecast_bundle.get("current_price") or (sell_now_opt["reported_modal_price"] if sell_now_opt else None)

    assumptions_used: List[str] = []
    if buyer_offer is None:
        assumptions_used.append("No buyer offer entered; using latest reported mandi modal price for local sale benchmark.")
    if storage_cost_override is None and storage_available:
        assumptions_used.append(
            f"Using configured default storage expense ₹{storage_cost_pd:.1f}/q/day for '{storage_opt['type']}' (configurable assumption)."
        )
    if storage_loss_override is None and storage_available:
        assumptions_used.append(
            f"Using expected storage weight/quality loss {storage_loss_pct:.1f}% for '{storage_opt['type']}'."
        )
    if comparisons and any(c["transport_is_simulated"] for c in comparisons):
        assumptions_used.append("Transport and handling fees use seeded simulated local rate cards / Haversine estimates unless replaced by actual transporter quotes.")

    # Handle missing market data
    if not sell_now_opt and not best_today_opt:
        out = {
            "crop": profile["crop_name"],
            "telugu_crop_name": profile.get("telugu_name", profile["crop_name"]),
            "current_mandi": current_mandi,
            "quantity_quintals": qty,
            "recommended_action": "INSUFFICIENT DATA",
            "confidence": "UNAVAILABLE",
            "confidence_score": 0,
            "current_modal_price": None,
            "recommended_net_per_quintal": None,
            "recommended_total_lot_net": None,
            "sell_now_option": None,
            "best_alternative_mandi": None,
            "all_mandi_comparisons": [],
            "wait_options": [],
            "partial_sell_option": None,
            "break_even_price_per_quintal": None,
            "break_even_explanation": "No verified price data available for break-even calculation.",
            "forecast_summary": None,
            "reasons": ["No historical or current market observations found for this crop-mandi selection."],
            "risks": ["Missing market observations prevent defensible financial comparison."],
            "assumptions_used": assumptions_used,
            "data_freshness": {"latest_date": None, "source_type": "UNAVAILABLE"},
        }
        out["sms_summary"] = generate_sms_summary(out)
        return out

    # Effective selling constraints (Perishability x Storage x Urgency x Deadline)
    urgency_cap = 0 if urgency == "immediate" else (14 if urgency == "moderate" else 180)
    deadline_cap = int(deadline) if deadline is not None else 180
    crop_cap = int(profile.get("max_advisable_holding_days", 14))
    # Cold storage can extend crop cap to cold_storage_max_holding_days if selected
    if storage_available and "cold" in storage_opt["type"].lower():
        crop_cap = int(profile.get("cold_storage_max_holding_days", crop_cap))

    max_allowed_wait = min(storage_max_days, urgency_cap, deadline_cap, crop_cap)

    # Compute local selling cost baseline for wait and break-even formulas
    local_card = get_transport_card(current_mandi, current_mandi)
    local_transport_pq = round(
        compute_transport_per_quintal(
            qty,
            float(local_card["distance_km"]),
            float(local_card["per_km_cost"]),
            float(local_card["vehicle_capacity_quintals"]),
            float(local_card["loading_cost_per_quintal"]),
            float(local_card["unloading_cost_per_quintal"]),
        )
        * transport_cost_multiplier,
        2,
    )
    local_handling_pq = float(local_card["handling_cost_per_quintal"])
    local_transit_loss_pct = float(local_card["transit_loss_pct"]) * transit_loss_multiplier
    coords_origin = get_mandi_coords(current_mandi) or {}
    fee_pct = float(coords_origin.get("market_fee_pct", settings.default_market_fee_pct))
    comm_pct = float(coords_origin.get("commission_pct", settings.default_commission_pct))

    # Evaluate Wait options for supported horizons <= max_allowed_wait
    wait_options: List[Dict[str, Any]] = []
    for h_str in ["7", "14", "21", "28"]:
        h_int = int(h_str)
        h_data = horizons.get(h_str, {})
        if h_int > max_allowed_wait or h_data.get("status") != "OK":
            continue

        # Scale storage loss slightly with horizon when profile specifies a multi-week default
        scaled_loss = min(
            45.0,
            storage_loss_pct * (h_int / 14.0) if profile["crop_name"] == "Onion" else storage_loss_pct,
        )
        net_p50 = compute_wait_net(
            expected_future_price_per_quintal=float(h_data["p50"]),
            quantity_quintals=qty,
            horizon_days=h_int,
            storage_loss_pct=scaled_loss,
            storage_cost_per_quintal_per_day=storage_cost_pd,
            transit_loss_pct=local_transit_loss_pct,
            transport_per_quintal=local_transport_pq,
            handling_per_quintal=local_handling_pq,
            market_fee_pct=fee_pct,
            commission_pct=comm_pct,
        )
        net_p10 = compute_wait_net(
            expected_future_price_per_quintal=float(h_data["p10"]),
            quantity_quintals=qty,
            horizon_days=h_int,
            storage_loss_pct=scaled_loss,
            storage_cost_per_quintal_per_day=storage_cost_pd,
            transit_loss_pct=local_transit_loss_pct,
            transport_per_quintal=local_transport_pq,
            handling_per_quintal=local_handling_pq,
            market_fee_pct=fee_pct,
            commission_pct=comm_pct,
        )
        net_p90 = compute_wait_net(
            expected_future_price_per_quintal=float(h_data["p90"]),
            quantity_quintals=qty,
            horizon_days=h_int,
            storage_loss_pct=scaled_loss,
            storage_cost_per_quintal_per_day=storage_cost_pd,
            transit_loss_pct=local_transit_loss_pct,
            transport_per_quintal=local_transport_pq,
            handling_per_quintal=local_handling_pq,
            market_fee_pct=fee_pct,
            commission_pct=comm_pct,
        )

        wait_options.append(
            {
                "horizon_days": h_int,
                "p10_price": h_data["p10"],
                "p50_price": h_data["p50"],
                "p90_price": h_data["p90"],
                "selected_model": h_data["selected_model"],
                "beats_baseline": h_data["beats_baseline"],
                "confidence": h_data["confidence"]["level"],
                "confidence_score": h_data["confidence"]["score"],
                "storage_loss_pct": round(scaled_loss, 2),
                "storage_cost_per_quintal": net_p50["storage_cost_per_quintal"],
                "net_p50_per_quintal": net_p50["net_per_quintal"],
                "total_lot_p50": net_p50["total_lot_net"],
                "net_p10_per_quintal": net_p10["net_per_quintal"],
                "net_p90_per_quintal": net_p90["net_per_quintal"],
                "details": net_p50,
            }
        )

    wait_options.sort(key=lambda w: w["net_p50_per_quintal"], reverse=True)
    best_wait = wait_options[0] if wait_options else None

    # Reference Break-even calculation (even if waiting isn't advised, tell farmer exact break-even math!)
    ref_horizon = best_wait["horizon_days"] if best_wait else min(7, max(crop_cap, 7))
    best_today_net = best_today_opt["net_per_quintal"] if best_today_opt else (sell_now_opt["net_per_quintal"] if sell_now_opt else 0.0)
    break_even_price = compute_break_even_future_price(
        target_net_today_per_quintal=best_today_net,
        horizon_days=ref_horizon,
        storage_loss_pct=best_wait["storage_loss_pct"] if best_wait else storage_loss_pct,
        storage_cost_per_quintal_per_day=storage_cost_pd,
        transit_loss_pct=local_transit_loss_pct,
        transport_per_quintal=local_transport_pq,
        handling_per_quintal=local_handling_pq,
        market_fee_pct=fee_pct,
        commission_pct=comm_pct,
    )
    break_even_explanation = (
        f"You need at least ₹{break_even_price:,.0f}/quintal after {ref_horizon} days for waiting to become "
        f"financially better than selling today (best today net: ₹{best_today_net:,.0f}/q) under the selected storage assumptions."
        if break_even_price is not None
        else "Break-even price cannot be computed because expected storage/transit losses are too high."
    )

    # Partial sell calculation (50% sold today at best today market + 50% stored until best_wait)
    partial_sell_opt = None
    if allow_partial and best_wait and best_today_opt and qty >= 4.0:
        sell_part_qty = round(qty * 0.5, 2)
        hold_part_qty = round(qty - sell_part_qty, 2)
        # Recompute transport for half quantity properly
        sell_card = get_transport_card(current_mandi, best_today_opt["market"])
        part1_transport = round(
            compute_transport_per_quintal(
                sell_part_qty,
                float(sell_card["distance_km"]),
                float(sell_card["per_km_cost"]),
                float(sell_card["vehicle_capacity_quintals"]),
                float(sell_card["loading_cost_per_quintal"]),
                float(sell_card["unloading_cost_per_quintal"]),
            )
            * transport_cost_multiplier,
            2,
        )
        part1_net = compute_sell_today_net(
            gross_price_per_quintal=best_today_opt["price_used_for_calculation"],
            quantity_quintals=sell_part_qty,
            transport_per_quintal=part1_transport,
            handling_per_quintal=float(sell_card["handling_cost_per_quintal"]),
            transit_loss_pct=float(sell_card["transit_loss_pct"]) * transit_loss_multiplier,
            market_fee_pct=fee_pct,
            commission_pct=comm_pct,
        )
        part2_transport = round(
            compute_transport_per_quintal(
                hold_part_qty,
                float(local_card["distance_km"]),
                float(local_card["per_km_cost"]),
                float(local_card["vehicle_capacity_quintals"]),
                float(local_card["loading_cost_per_quintal"]),
                float(local_card["unloading_cost_per_quintal"]),
            )
            * transport_cost_multiplier,
            2,
        )
        part2_net = compute_wait_net(
            expected_future_price_per_quintal=best_wait["p50_price"],
            quantity_quintals=hold_part_qty,
            horizon_days=best_wait["horizon_days"],
            storage_loss_pct=best_wait["storage_loss_pct"],
            storage_cost_per_quintal_per_day=storage_cost_pd,
            transit_loss_pct=local_transit_loss_pct,
            transport_per_quintal=part2_transport,
            handling_per_quintal=local_handling_pq,
            market_fee_pct=fee_pct,
            commission_pct=comm_pct,
        )
        combined_total = round(part1_net["total_lot_net"] + part2_net["total_lot_net"], 2)
        combined_pq = round(combined_total / qty, 2)
        partial_sell_opt = {
            "sell_now_fraction": 0.5,
            "sell_now_quintals": sell_part_qty,
            "sell_now_market": best_today_opt["market"],
            "sell_now_net_per_quintal": part1_net["net_per_quintal"],
            "sell_now_lot_net": part1_net["total_lot_net"],
            "hold_quintals": hold_part_qty,
            "hold_horizon_days": best_wait["horizon_days"],
            "hold_net_per_quintal": part2_net["net_per_quintal"],
            "hold_lot_net": part2_net["total_lot_net"],
            "combined_net_per_quintal": combined_pq,
            "combined_total_lot_net": combined_total,
        }

    # Determine primary recommendation dynamically
    reasons: List[str] = []
    risks: List[str] = []
    recommended_action = "SELL NOW"
    rec_net_pq = sell_now_opt["net_per_quintal"] if sell_now_opt else best_today_net
    rec_lot_net = sell_now_opt["total_lot_net"] if sell_now_opt else round(best_today_net * qty, 2)
    rec_wait_days: Optional[int] = None

    # Base confidence from forecast if waiting considered, else from market data freshness/quality
    f14 = horizons.get("14", {})
    base_conf = f14.get("confidence") or forecast_bundle.get("overall_confidence") or {"level": "LOW", "score": 40, "reasons": []}
    confidence = base_conf.get("level", "LOW")
    confidence_score = int(base_conf.get("score", 40))

    # Rule 1: Moisture safety check for Groundnut (and moisture-checked crops when waiting/storing)
    if profile["crop_name"] == "Groundnut":
        safe_m = float(profile.get("safe_moisture_pct", 8.0))
        if moisture_status == "unknown" and moisture_pct is None:
            recommended_action = "CHECK MOISTURE"
            reasons.append(
                "Groundnut kernel/pod moisture status is unknown. Storing above 8% moisture causes rapid mold and aflatoxin risk."
            )
            reasons.append(
                f"If you sell immediately without storing, best today estimated net return is ₹{best_today_net:,.0f}/q at {best_today_opt['market']}."
            )
            risks.append("Never store Groundnut in sacks or godowns without verifying moisture is <=8%.")
            rec_net_pq = best_today_net
            rec_lot_net = round(best_today_net * qty, 2)
        elif moisture_status in ("needs_drying", "damp") or (moisture_pct is not None and moisture_pct > safe_m):
            recommended_action = "DRY FIRST"
            reasons.append(
                f"Groundnut moisture is above safe threshold (<= {safe_m}%). Dry the pods/kernels thoroughly before considering storage or transport."
            )
            risks.append("High moisture triggers fungal spoilage, kernel discoloration, and mandi price deductions.")
            rec_net_pq = best_today_net
            rec_lot_net = round(best_today_net * qty, 2)

    # Rule 2: Normal economic & perishability comparison when moisture check passed
    if recommended_action not in ("CHECK MOISTURE", "DRY FIRST"):
        # Check if forecast is unavailable AND user wanted to wait
        forecast_ok = f14.get("status") == "OK" or any(h.get("status") == "OK" for h in horizons.values())
        if not forecast_ok and storage_available and max_allowed_wait >= 7:
            risks.append("Insufficient verified historical data for reliable multi-week forecasting; evaluating today's markets only.")

        sell_now_net = sell_now_opt["net_per_quintal"] if sell_now_opt else -1e9
        best_alt_net = best_alt_opt["net_per_quintal"] if best_alt_opt else -1e9
        alt_gain = best_alt_net - sell_now_net

        # Does Wait beat best today option after all losses & costs?
        wait_margin_needed = max(40.0, 0.025 * max(best_today_net, 100.0))
        wait_beats_today = (
            best_wait is not None
            and (best_wait["net_p50_per_quintal"] - best_today_net) >= wait_margin_needed
            and best_wait["confidence"] != "UNAVAILABLE"
        )

        if wait_beats_today and best_wait is not None:
            # Check downside P10 risk: if P10 falls sharply below today's net, consider Partial Sell
            downside_drop = best_today_net - best_wait["net_p10_per_quintal"]
            if (
                partial_sell_opt is not None
                and (urgency == "moderate" or downside_drop > 0.08 * best_today_net or best_wait["confidence"] == "LOW")
                and partial_sell_opt["combined_net_per_quintal"] > best_today_net
            ):
                recommended_action = "PARTIAL SELL"
                rec_net_pq = partial_sell_opt["combined_net_per_quintal"]
                rec_lot_net = partial_sell_opt["combined_total_lot_net"]
                rec_wait_days = best_wait["horizon_days"]
                confidence = best_wait["confidence"]
                confidence_score = best_wait["confidence_score"]
                reasons.append(
                    f"50% sold today at {best_today_opt['market']} locks in immediate cash (₹{partial_sell_opt['sell_now_net_per_quintal']:,.0f}/q), while holding 50% for {rec_wait_days} days captures expected upside (est. ₹{partial_sell_opt['hold_net_per_quintal']:,.0f}/q)."
                )
                risks.append(
                    f"Downside P10 wait outcome is ₹{best_wait['net_p10_per_quintal']:,.0f}/q; splitting the lot protects against price drops."
                )
            else:
                recommended_action = "WAIT"
                rec_net_pq = best_wait["net_p50_per_quintal"]
                rec_lot_net = best_wait["total_lot_p50"]
                rec_wait_days = best_wait["horizon_days"]
                confidence = best_wait["confidence"]
                confidence_score = best_wait["confidence_score"]
                reasons.append(
                    f"Waiting {rec_wait_days} days with '{storage_opt['type']}' yields estimated net ₹{rec_net_pq:,.0f}/q after {best_wait['storage_loss_pct']:.1f}% estimated loss and ₹{best_wait['storage_cost_per_quintal']:,.0f}/q storage cost — beating best today net (₹{best_today_net:,.0f}/q)."
                )
                reasons.append(
                    f"Forecast P50 (₹{best_wait['p50_price']:,.0f}/q) exceeds break-even price (₹{break_even_price:,.0f}/q)."
                )
                risks.append(
                    f"Prices are uncertain (P10–P90 range ₹{best_wait['p10_price']:,.0f}–₹{best_wait['p90_price']:,.0f}/q); monitor storage ventilation and weight loss."
                )
        else:
            # Today's market wins (either due to perishability, urgency, no storage, or flat/falling forecast)
            if best_alt_opt and alt_gain >= 30.0:
                recommended_action = "SELL AT ANOTHER MANDI"
                rec_net_pq = best_alt_opt["net_per_quintal"]
                rec_lot_net = best_alt_opt["total_lot_net"]
                reasons.append(
                    f"{best_alt_opt['market']} ({best_alt_opt['distance_km']} km away) offers ₹{best_alt_opt['reported_modal_price']:,.0f}/q, leaving ₹{rec_net_pq:,.0f}/q after ₹{best_alt_opt['transport_per_quintal']:,.0f}/q transport & handling — ₹{alt_gain:,.0f}/q better than {current_mandi}."
                )
                if best_alt_opt["distance_is_estimated"] or best_alt_opt["transport_is_simulated"]:
                    risks.append("Transport cost and road distance are estimated from seeded rate cards; confirm actual truck hire before dispatch.")
            else:
                recommended_action = "SELL NOW"
                chosen = sell_now_opt or best_today_opt
                rec_net_pq = chosen["net_per_quintal"]
                rec_lot_net = chosen["total_lot_net"]
                reasons.append(
                    f"Selling today at {chosen['market']} gives estimated net ₹{rec_net_pq:,.0f}/q (Total ₹{rec_lot_net:,.0f}). Nearby mandis do not justify extra transport costs."
                )

            # Explain clearly why waiting was not chosen
            if profile["perishability"] == "HIGH":
                reasons.append(
                    f"{profile['crop_name']} is highly perishable (max advisable holding {crop_cap} days). Multi-week 14–28 day storage is not practical for harvested produce."
                )
            elif not storage_available:
                reasons.append("No storage facility selected, so holding harvest for future price cycles is not practical.")
            elif urgency == "immediate":
                reasons.append("Immediate cash urgency precludes multi-week storage.")
            elif best_wait is not None:
                reasons.append(
                    f"Even with storage, waiting {best_wait['horizon_days']}d yields est. net ₹{best_wait['net_p50_per_quintal']:,.0f}/q vs ₹{best_today_net:,.0f}/q today — insufficient net margin after storage cost & weight loss."
                )

    # Confidence disclosure if forecast didn't beat baseline or data is simulated
    if f14.get("status") == "OK":
        if not f14.get("beats_baseline", False):
            risks.append("Historical validation showed the simple baseline outperformed ML on this series; baseline forecast is used.")
        if forecast_bundle.get("source_type") == "SIMULATED_DEMO_DATA":
            risks.append("Market prices are currently running on SIMULATED_DEMO_DATA fallback until CEDA/data.gov.in API keys or real CSVs are loaded.")
    else:
        if not forecast_bundle or forecast_bundle.get("status") != "OK":
            confidence = "LOW" if (sell_now_opt or best_today_opt) else "UNAVAILABLE"
            confidence_score = 35 if (sell_now_opt or best_today_opt) else 0
            risks.append("Long-horizon forecasting unavailable due to insufficient historical data; recommendation relies on current mandi net comparisons and crop storage rules.")

    # Add weather & arrival signal context
    wa_intel = get_weather_and_arrival_intelligence(profile["crop_name"], current_mandi)
    for exp in wa_intel.get("explanations", [])[:2]:
        reasons.append(exp)

    forecast_summary = None
    if f14.get("status") == "OK":
        forecast_summary = {
            "h14": {"p10": f14["p10"], "p50": f14["p50"], "p90": f14["p90"], "direction": f14["direction"], "model": f14["selected_model"]},
            "h21": (
                {"p10": horizons["21"]["p10"], "p50": horizons["21"]["p50"], "p90": horizons["21"]["p90"], "direction": horizons["21"]["direction"]}
                if horizons.get("21", {}).get("status") == "OK"
                else None
            ),
            "h28": (
                {"p10": horizons["28"]["p10"], "p50": horizons["28"]["p50"], "p90": horizons["28"]["p90"], "direction": horizons["28"]["direction"]}
                if horizons.get("28", {}).get("status") == "OK"
                else None
            ),
        }

    option_differences = {
        "vs_sell_now_per_quintal": round(rec_net_pq - sell_now_opt["net_per_quintal"], 2) if sell_now_opt else None,
        "vs_sell_now_total_lot": round(rec_lot_net - sell_now_opt["total_lot_net"], 2) if sell_now_opt else None,
        "vs_best_alternative_per_quintal": (
            round(rec_net_pq - best_alt_opt["net_per_quintal"], 2) if best_alt_opt else None
        ),
        "vs_best_alternative_total_lot": (
            round(rec_lot_net - best_alt_opt["total_lot_net"], 2) if best_alt_opt else None
        ),
        "vs_best_wait_per_quintal": (
            round(rec_net_pq - best_wait["net_p50_per_quintal"], 2) if best_wait else None
        ),
        "vs_best_wait_total_lot": round(rec_lot_net - best_wait["total_lot_p50"], 2) if best_wait else None,
    }

    result = {
        "crop": profile["crop_name"],
        "telugu_crop_name": profile.get("telugu_name", profile["crop_name"]),
        "perishability": profile.get("perishability"),
        "current_mandi": current_mandi,
        "quantity_quintals": qty,
        "recommended_action": recommended_action,
        "recommended_wait_days": rec_wait_days,
        "confidence": confidence,
        "confidence_score": confidence_score,
        "current_modal_price": round(float(current_modal), 2) if current_modal is not None else None,
        "buyer_offer_per_quintal": buyer_offer,
        "recommended_net_per_quintal": round(rec_net_pq, 2),
        "recommended_total_lot_net": round(rec_lot_net, 2),
        "option_differences": option_differences,
        "sell_now_option": sell_now_opt,
        "best_today_option": best_today_opt,
        "best_alternative_mandi": best_alt_opt,
        "all_mandi_comparisons": comparisons,
        "wait_options": wait_options,
        "partial_sell_option": partial_sell_opt,
        "storage_selected": {
            "storage_available": storage_available,
            "type": storage_opt.get("type"),
            "max_holding_days": max_allowed_wait,
            "cost_per_quintal_per_day": storage_cost_pd,
            "assumed_loss_pct": round(storage_loss_pct, 2),
        },
        "break_even_price_per_quintal": break_even_price,
        "break_even_explanation": break_even_explanation,
        "forecast_summary": forecast_summary,
        "reasons": reasons,
        "risks": list(dict.fromkeys(risks + profile.get("warnings", [])[:1])),
        "assumptions_used": assumptions_used,
        "data_freshness": {
            "latest_date": latest_date,
            "source_type": forecast_bundle.get("source_type") or (sell_now_opt["price_source_type"] if sell_now_opt else "UNAVAILABLE"),
            "source_name": forecast_bundle.get("source_name") or "Market Dataset",
        },
    }
    result["sms_summary"] = generate_sms_summary(result)

    if persist_log:
        try:
            log_advisory(
                crop=result["crop"],
                mandi=current_mandi,
                quantity_quintals=qty,
                recommended_action=recommended_action,
                confidence=confidence,
                estimated_net_per_quintal=rec_net_pq,
                payload={"action": recommended_action, "net_pq": rec_net_pq, "latest_date": latest_date},
            )
        except Exception:
            pass

    return result


def run_economic_backtest(
    crops: Optional[List[str]] = None,
    origin_mandi: str = "Kurnool",
    quantity_quintals: float = 25.0,
) -> Dict[str, Any]:
    """
    Chronological economic evaluation comparing:
    Strategy A: Sell immediately at origin mandi
    Strategy B: Sell at best available mandi today after transport & handling
    Strategy C: Follow Mandi Mitra recommendation (strictly past info on decision date t,
                realized against actual historical future price at t + h)
    Includes +/-30% sensitivity analysis on transport and spoilage assumptions.
    """
    df = load_cleaned_market_data()
    weather_df = load_weather_dataframe()
    crops = crops or ["Tomato", "Onion", "Groundnut"]
    if df.empty:
        return {"error": "No cleaned market data available."}

    forecast_cache_bt: Dict[Tuple[str, str], Dict[str, Any]] = {}

    def _run_scenario(transport_mult: float, spoilage_mult: float) -> Dict[str, Any]:
        records: List[Dict[str, Any]] = []
        for crop in crops:
            crop_df = df[(df["commodity"] == crop) & (~df["is_imputed"].astype(bool))].copy()
            origin_df = crop_df[crop_df["market"] == origin_mandi].sort_values("arrival_date")
            if len(origin_df) < 120:
                continue

            # Sample 15 evenly spaced chronological decision dates across all out-of-sample history (leaving >= 28d future window)
            eligible = origin_df.iloc[90:-30]
            if len(eligible) < 10:
                continue
            step = max(1, len(eligible) // 15)
            eval_dates = eligible["arrival_date"].iloc[::step].tolist()[:15]

            profile = get_crop_profile(crop) or {}
            storage_available = crop in ("Onion", "Groundnut")
            local_card = get_transport_card(origin_mandi, origin_mandi)
            local_tp = compute_transport_per_quintal(
                quantity_quintals,
                float(local_card["distance_km"]),
                float(local_card["per_km_cost"]),
                float(local_card["vehicle_capacity_quintals"]),
                float(local_card["loading_cost_per_quintal"]),
                float(local_card["unloading_cost_per_quintal"]),
            ) * transport_mult

            for d_str in eval_dates:
                # Strictly past data <= d_str for forecasting & today prices
                past_origin = origin_df[origin_df["arrival_date"] <= d_str]
                if len(past_origin) < 75:
                    continue

                # Strategy A: Sell immediately at origin on date d_str
                p_today_origin = float(past_origin.iloc[-1]["modal_price"])
                net_a = compute_sell_today_net(
                    p_today_origin,
                    quantity_quintals,
                    local_tp,
                    float(local_card["handling_cost_per_quintal"]),
                    float(local_card["transit_loss_pct"]) * spoilage_mult,
                )["net_per_quintal"]

                # Strategy B: Best mandi on date d_str
                past_all = crop_df[crop_df["arrival_date"] <= d_str]
                latest_on_d = past_all.sort_values("arrival_date").groupby("market", as_index=False).last()
                best_b_net = net_a
                best_b_market = origin_mandi
                for _, mr in latest_on_d.iterrows():
                    m_name = str(mr["market"])
                    c = get_transport_card(origin_mandi, m_name)
                    tp = compute_transport_per_quintal(
                        quantity_quintals,
                        float(c["distance_km"]),
                        float(c["per_km_cost"]),
                        float(c["vehicle_capacity_quintals"]),
                        float(c["loading_cost_per_quintal"]),
                        float(c["unloading_cost_per_quintal"]),
                    ) * transport_mult
                    nm = compute_sell_today_net(
                        float(mr["modal_price"]),
                        quantity_quintals,
                        tp,
                        float(c["handling_cost_per_quintal"]),
                        float(c["transit_loss_pct"]) * spoilage_mult,
                    )["net_per_quintal"]
                    if nm > best_b_net:
                        best_b_net = nm
                        best_b_market = m_name

                # Strategy C: Mandi Mitra decision strictly using data <= d_str
                # Fast causal forecast for 14d (memoized across sensitivity sweeps; only storable crops hold 14d)
                mm_action = "SELL AT ANOTHER MANDI" if best_b_market != origin_mandi else "SELL NOW"
                realized_c = best_b_net
                storage_cost_incurred = 0.0
                spoilage_loss_pct = float(local_card["transit_loss_pct"]) * spoilage_mult

                if crop == "Onion" and storage_available:
                    cache_key = (crop, d_str)
                    if cache_key not in forecast_cache_bt:
                        forecast_cache_bt[cache_key] = evaluate_and_forecast_horizon(
                            past_origin,
                            weather_df[weather_df["market"] == origin_mandi] if not weather_df.empty else pd.DataFrame(),
                            14,
                        )
                    f14 = forecast_cache_bt[cache_key]
                else:
                    f14 = {}

                if crop == "Onion" and storage_available and f14.get("status") == "OK":
                    st_opt = _select_storage_option(profile, True, None)
                    st_cost_pd = float(st_opt["default_cost_per_quintal_per_day"])
                    st_loss = float(st_opt["default_loss_pct_for_horizon"]) * spoilage_mult
                    proj_wait = compute_wait_net(
                        float(f14["p50"]),
                        quantity_quintals,
                        14,
                        st_loss,
                        st_cost_pd,
                        float(local_card["transit_loss_pct"]) * spoilage_mult,
                        local_tp,
                        float(local_card["handling_cost_per_quintal"]),
                    )["net_per_quintal"]
                    if proj_wait - best_b_net >= max(40.0, 0.025 * best_b_net):
                        # Realize at actual future price around d_str + 14d!
                        tgt_dt = (pd.to_datetime(d_str) + pd.Timedelta(days=14)).strftime("%Y-%m-%d")
                        fut = origin_df[origin_df["arrival_date"] >= tgt_dt].head(1)
                        if not fut.empty:
                            actual_future_p = float(fut.iloc[0]["modal_price"])
                            wait_realized = compute_wait_net(
                                actual_future_p,
                                quantity_quintals,
                                14,
                                st_loss,
                                st_cost_pd,
                                float(local_card["transit_loss_pct"]) * spoilage_mult,
                                local_tp,
                                float(local_card["handling_cost_per_quintal"]),
                            )
                            realized_c = wait_realized["net_per_quintal"]
                            storage_cost_incurred = wait_realized["storage_cost_per_quintal"]
                            spoilage_loss_pct = st_loss
                            mm_action = "WAIT_14D"

                records.append(
                    {
                        "crop": crop,
                        "decision_date": d_str,
                        "strategy_a_origin_net": round(net_a, 2),
                        "strategy_b_best_today_net": round(best_b_net, 2),
                        "strategy_c_mandi_mitra_net": round(realized_c, 2),
                        "diff_c_vs_a": round(realized_c - net_a, 2),
                        "diff_c_vs_b": round(realized_c - best_b_net, 2),
                        "action_taken": mm_action,
                        "storage_cost_pq": round(storage_cost_incurred, 2),
                        "loss_pct": round(spoilage_loss_pct, 2),
                    }
                )

        if not records:
            return {"cases": 0}
        rdf = pd.DataFrame(records)
        c_arr = rdf["strategy_c_mandi_mitra_net"].to_numpy()
        b_arr = rdf["strategy_b_best_today_net"].to_numpy()
        a_arr = rdf["strategy_a_origin_net"].to_numpy()
        diff_a = rdf["diff_c_vs_a"].to_numpy()
        diff_b = rdf["diff_c_vs_b"].to_numpy()
        return {
            "cases": len(rdf),
            "quantity_quintals": quantity_quintals,
            "mean_a_net": round(float(np.mean(a_arr)), 2),
            "mean_b_net": round(float(np.mean(b_arr)), 2),
            "mean_c_net": round(float(np.mean(c_arr)), 2),
            "median_c_net": round(float(np.median(c_arr)), 2),
            "p10_c_net": round(float(np.quantile(c_arr, 0.10)), 2),
            "p10_b_net": round(float(np.quantile(b_arr, 0.10)), 2),
            "mean_gain_c_vs_a": round(float(np.mean(diff_a)), 2),
            "mean_gain_c_vs_b": round(float(np.mean(diff_b)), 2),
            "mean_lot_gain_c_vs_a": round(float(np.mean(diff_a) * quantity_quintals), 2),
            "mean_lot_gain_c_vs_b": round(float(np.mean(diff_b) * quantity_quintals), 2),
            "median_gain_c_vs_a": round(float(np.median(diff_a)), 2),
            "median_gain_c_vs_b": round(float(np.median(diff_b)), 2),
            "p10_gain_c_vs_a": round(float(np.quantile(diff_a, 0.10)), 2),
            "p10_gain_c_vs_b": round(float(np.quantile(diff_b, 0.10)), 2),
            "cases_c_worse_than_a": int(np.sum(diff_a < -1.0)),
            "cases_c_better_than_a": int(np.sum(diff_a > 1.0)),
            "cases_c_worse_than_b": int(np.sum(diff_b < -1.0)),
            "cases_c_better_than_b": int(np.sum(diff_b > 1.0)),
            "cases_c_equal_b": int(np.sum(np.abs(diff_b) <= 1.0)),
            "records": records,
        }

    baseline = _run_scenario(1.0, 1.0)
    optimistic_minus_30 = _run_scenario(0.7, 0.7)
    pessimistic_plus_30 = _run_scenario(1.3, 1.3)

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "origin_mandi": origin_mandi,
        "quantity_quintals": quantity_quintals,
        "source_disclosure": "Evaluated using cleaned historical market prices (SIMULATED_DEMO_DATA when external keys are unconfigured) and simulated local transport/storage costs.",
        "baseline_assumptions": baseline,
        "sensitivity_minus_30_pct": {k: v for k, v in optimistic_minus_30.items() if k != "records"},
        "sensitivity_plus_30_pct": {k: v for k, v in pessimistic_plus_30.items() if k != "records"},
    }
    with open(REPORTS_DIR / "economic_backtest_report.json", "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2)
    return report
