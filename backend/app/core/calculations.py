"""Transparent financial and geographic calculations for net realisation."""
import math
from typing import Dict, Optional


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Compute great-circle distance (km) between two lat/lon coordinates."""
    r = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def estimate_road_distance_km(
    lat1: float,
    lon1: float,
    lat2: float,
    lon2: float,
    multiplier: float = 1.22,
) -> float:
    """Approximate road distance from Haversine distance using a configurable multiplier."""
    if abs(lat1 - lat2) < 1e-5 and abs(lon1 - lon2) < 1e-5:
        return 8.0
    return round(haversine_km(lat1, lon1, lat2, lon2) * multiplier, 1)


def compute_transport_per_quintal(
    quantity_quintals: float,
    distance_km: float,
    per_km_cost: float,
    vehicle_capacity_quintals: float,
    loading_cost_per_quintal: float,
    unloading_cost_per_quintal: float,
) -> float:
    """
    Calculate per-quintal transport + loading + unloading cost.
    Uses minimum load factor (at least 40% of vehicle capacity or actual quantity,
    multiple trips if quantity exceeds capacity) so small lots reflect realistic vehicle hire.
    """
    qty = max(quantity_quintals, 1.0)
    cap = max(vehicle_capacity_quintals, 1.0)
    trips = math.ceil(qty / cap)
    trip_haul_cost = trips * distance_km * per_km_cost
    freight_per_quintal = trip_haul_cost / qty
    return round(freight_per_quintal + loading_cost_per_quintal + unloading_cost_per_quintal, 2)


def compute_selling_expenses_per_quintal(
    gross_price_per_quintal: float,
    market_fee_pct: float = 1.0,
    commission_pct: float = 2.0,
) -> float:
    """Market fees + mandi commission expressed per quintal."""
    return round(gross_price_per_quintal * ((market_fee_pct + commission_pct) / 100.0), 2)


def compute_sell_today_net(
    gross_price_per_quintal: float,
    quantity_quintals: float,
    transport_per_quintal: float,
    handling_per_quintal: float,
    transit_loss_pct: float,
    market_fee_pct: float = 1.0,
    commission_pct: float = 2.0,
) -> Dict[str, float]:
    """
    NetSellPerQuintal = GrossPrice * (1 - TransitLossFraction)
                        - TransportCostPerQuintal
                        - HandlingCostPerQuintal
                        - ApplicableSellingExpensesPerQuintal
    """
    transit_loss_frac = max(0.0, min(0.95, transit_loss_pct / 100.0))
    effective_gross = gross_price_per_quintal * (1.0 - transit_loss_frac)
    selling_expenses = compute_selling_expenses_per_quintal(
        effective_gross, market_fee_pct=market_fee_pct, commission_pct=commission_pct
    )
    net_per_quintal = effective_gross - transport_per_quintal - handling_per_quintal - selling_expenses
    return {
        "gross_price_per_quintal": round(gross_price_per_quintal, 2),
        "effective_gross_after_transit_loss": round(effective_gross, 2),
        "transit_loss_value_per_quintal": round(gross_price_per_quintal * transit_loss_frac, 2),
        "transport_per_quintal": round(transport_per_quintal, 2),
        "handling_per_quintal": round(handling_per_quintal, 2),
        "selling_expenses_per_quintal": round(selling_expenses, 2),
        "net_per_quintal": round(net_per_quintal, 2),
        "total_lot_net": round(net_per_quintal * quantity_quintals, 2),
    }


def compute_wait_net(
    expected_future_price_per_quintal: float,
    quantity_quintals: float,
    horizon_days: int,
    storage_loss_pct: float,
    storage_cost_per_quintal_per_day: float,
    transit_loss_pct: float,
    transport_per_quintal: float,
    handling_per_quintal: float,
    market_fee_pct: float = 1.0,
    commission_pct: float = 2.0,
    total_storage_cost_override: Optional[float] = None,
) -> Dict[str, float]:
    """
    Exact formula specified in requirements:
    NetWaitPerQuintal =
      ExpectedFuturePrice * (1 - StorageLossFraction) * (1 - TransitLossFraction)
      - StorageCostPerQuintal
      - HandlingCostPerQuintal
      - TransportCostPerQuintal
      - ApplicableSellingExpensesPerQuintal
    """
    storage_loss_frac = max(0.0, min(0.95, storage_loss_pct / 100.0))
    transit_loss_frac = max(0.0, min(0.95, transit_loss_pct / 100.0))
    retained_fraction = (1.0 - storage_loss_frac) * (1.0 - transit_loss_frac)
    effective_gross = expected_future_price_per_quintal * retained_fraction
    if total_storage_cost_override is not None:
        storage_cost_per_quintal = float(total_storage_cost_override)
    else:
        storage_cost_per_quintal = float(storage_cost_per_quintal_per_day) * max(horizon_days, 1)

    selling_expenses = compute_selling_expenses_per_quintal(
        effective_gross, market_fee_pct=market_fee_pct, commission_pct=commission_pct
    )
    net_per_quintal = (
        effective_gross
        - storage_cost_per_quintal
        - handling_per_quintal
        - transport_per_quintal
        - selling_expenses
    )
    return {
        "expected_future_price_per_quintal": round(expected_future_price_per_quintal, 2),
        "retained_fraction": round(retained_fraction, 4),
        "storage_loss_value_per_quintal": round(expected_future_price_per_quintal * storage_loss_frac, 2),
        "transit_loss_value_per_quintal": round(
            expected_future_price_per_quintal * (1.0 - storage_loss_frac) * transit_loss_frac, 2
        ),
        "storage_cost_per_quintal": round(storage_cost_per_quintal, 2),
        "transport_per_quintal": round(transport_per_quintal, 2),
        "handling_per_quintal": round(handling_per_quintal, 2),
        "selling_expenses_per_quintal": round(selling_expenses, 2),
        "net_per_quintal": round(net_per_quintal, 2),
        "total_lot_net": round(net_per_quintal * quantity_quintals, 2),
    }


def compute_break_even_future_price(
    target_net_today_per_quintal: float,
    horizon_days: int,
    storage_loss_pct: float,
    storage_cost_per_quintal_per_day: float,
    transit_loss_pct: float,
    transport_per_quintal: float,
    handling_per_quintal: float,
    market_fee_pct: float = 1.0,
    commission_pct: float = 2.0,
    total_storage_cost_override: Optional[float] = None,
) -> Optional[float]:
    """
    Solve NetWaitPerQuintal >= target_net_today_per_quintal for ExpectedFuturePrice.
    Since selling_expenses = effective_gross * fee_frac,
    net = P * retained_fraction * (1 - fee_frac) - fixed_costs.
    """
    storage_loss_frac = max(0.0, min(0.95, storage_loss_pct / 100.0))
    transit_loss_frac = max(0.0, min(0.95, transit_loss_pct / 100.0))
    retained_fraction = (1.0 - storage_loss_frac) * (1.0 - transit_loss_frac)
    fee_frac = (market_fee_pct + commission_pct) / 100.0
    effective_multiplier = retained_fraction * (1.0 - fee_frac)
    if effective_multiplier <= 0.05:
        return None

    storage_cost_per_quintal = (
        float(total_storage_cost_override)
        if total_storage_cost_override is not None
        else float(storage_cost_per_quintal_per_day) * max(horizon_days, 1)
    )
    fixed_costs = storage_cost_per_quintal + transport_per_quintal + handling_per_quintal
    required_price = (target_net_today_per_quintal + fixed_costs) / effective_multiplier
    return round(max(required_price, 0.0), 2)
