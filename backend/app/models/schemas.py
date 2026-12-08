"""Pydantic schemas for FastAPI request and response models."""
from typing import Any, Dict, List, Literal, Optional
from pydantic import BaseModel, Field


class AdvisoryRequest(BaseModel):
    crop: str = Field(..., description="Commodity name e.g. Tomato, Onion, Groundnut")
    variety: Optional[str] = Field(None, description="Optional variety name")
    current_mandi: str = Field(..., description="Origin/nearby mandi name")
    quantity_quintals: float = Field(..., gt=0, le=5000, description="Harvested quantity in quintals")
    buyer_offer_per_quintal: Optional[float] = Field(None, ge=0, description="Actual local buyer offer if known")
    selling_deadline_days: Optional[int] = Field(None, ge=0, le=180, description="Max days farmer can wait")
    urgency_level: Literal["immediate", "moderate", "flexible"] = "moderate"
    storage_available: bool = False
    storage_type: Optional[str] = None
    storage_cost_per_quintal_per_day: Optional[float] = Field(None, ge=0)
    storage_loss_pct_override: Optional[float] = Field(None, ge=0, le=80)
    groundnut_moisture_status: Literal["unknown", "dry_safe", "needs_drying", "damp"] = "unknown"
    groundnut_moisture_pct: Optional[float] = Field(None, ge=0, le=50)
    preferred_mandis: Optional[List[str]] = None
    allow_partial_sell: bool = True


class TransportRateUpdate(BaseModel):
    origin_mandi: str
    destination_mandi: str
    distance_km: float = Field(..., ge=0, le=3000)
    distance_is_estimated: bool = False
    vehicle_type: str
    vehicle_capacity_quintals: float = Field(..., gt=0)
    per_km_cost: float = Field(..., ge=0)
    loading_cost_per_quintal: float = Field(..., ge=0)
    unloading_cost_per_quintal: float = Field(..., ge=0)
    handling_cost_per_quintal: float = Field(..., ge=0)
    transit_loss_pct: float = Field(..., ge=0, le=50)
    is_simulated: bool = False
    quotation_source: str = "USER_TRANSPORTER_QUOTATION"


class CropProfileUpdate(BaseModel):
    crop_name: str
    max_advisable_holding_days: Optional[int] = Field(None, ge=1, le=365)
    storage_type: Optional[str] = None
    default_cost_per_quintal_per_day: Optional[float] = Field(None, ge=0)
    default_loss_pct_for_horizon: Optional[float] = Field(None, ge=0, le=80)


class UpdateTriggerRequest(BaseModel):
    retrain: bool = False


class ApiResponse(BaseModel):
    status: str = "ok"
    data: Any
    meta: Dict[str, Any] = Field(default_factory=dict)
