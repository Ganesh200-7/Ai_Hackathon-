export interface MarketFilters {
  states: string[];
  districts: string[];
  commodities: string[];
  markets: string[];
  state_markets?: Record<string, string[]>;
  state_districts?: Record<string, string[]>;
  date_range: { min?: string; max?: string };
  market_commodities: Record<string, string[]>;
}

export interface PriceRecord {
  state: string;
  district: string;
  market: string;
  commodity: string;
  variety: string;
  grade: string;
  arrival_date: string;
  min_price: number;
  max_price: number;
  modal_price: number;
  clean_modal_price?: number;
  arrival_quantity: number | null;
  source_type: string;
  source_name: string;
  is_outlier: boolean;
  is_imputed: boolean;
  quality_flag: string;
}

export interface MarketPricesResponse {
  available: boolean;
  records: PriceRecord[];
  summary: {
    latest_date?: string;
    latest_modal_price?: number;
    latest_min_price?: number;
    latest_max_price?: number;
    change_7d_pct?: number;
    avg_30d_modal_price?: number | null;
    avg_30d_arrival_quantity?: number | null;
    observations_count?: number;
    outliers_count?: number;
    imputed_count?: number;
    source_type?: string;
    source_name?: string;
    variety?: string;
  };
}

export interface MandiComparisonItem {
  market: string;
  district: string;
  is_origin: boolean;
  latest_date: string;
  reported_modal_price: number;
  price_used_for_calculation: number;
  used_buyer_offer: boolean;
  distance_km: number;
  distance_is_estimated: boolean;
  vehicle_type: string;
  transport_per_quintal: number;
  handling_per_quintal: number;
  transit_loss_pct: number;
  selling_expenses_per_quintal: number;
  net_per_quintal: number;
  total_lot_net: number;
  transport_is_simulated: boolean;
  quotation_source: string;
  price_source_type: string;
}

export interface ConfidenceInfo {
  level: "HIGH" | "MEDIUM" | "LOW" | "UNAVAILABLE";
  score: number;
  age_days?: number;
  source_type?: string;
  reasons: string[];
}

export interface ModelMetrics {
  mae: number | null;
  rmse: number | null;
  mape: number | null;
  smape: number | null;
  wape: number | null;
  direction_accuracy: number | null;
  n_eval: number;
}

export interface HorizonForecast {
  horizon_days: number;
  status: "OK" | "INSUFFICIENT_DATA";
  message?: string;
  latest_date?: string;
  current_price?: number;
  p10?: number;
  p50?: number;
  p90?: number;
  expected_change_pct?: number;
  direction?: "UP" | "DOWN" | "STABLE";
  stable_threshold_pct?: number;
  selected_model?: string;
  best_baseline_model?: string;
  beats_baseline?: boolean;
  baseline_improvement_pct?: number;
  seasonal_naive_mape?: number | null;
  seasonal_naive_mae?: number | null;
  improvement_vs_seasonal_naive_pct?: number | null;
  seasonal_naive_rule?: string;
  selection_note?: string;
  metrics?: ModelMetrics;
  baseline_metrics?: ModelMetrics;
  seasonal_naive_metrics?: ModelMetrics;
  all_models?: Array<{
    model_name: string;
    is_baseline: boolean;
    validation: ModelMetrics;
    test: ModelMetrics;
  }>;
  ablation?: Array<{
    stage: string;
    model_name: string;
    test_mae: number | null;
    test_rmse: number | null;
    test_mape?: number | null;
    test_smape?: number | null;
    direction_accuracy: number | null;
  }>;
  signals_used?: string[];
  interval_width_pct?: number;
  actual_observations?: number;
  has_weather_signals?: boolean;
  has_arrival_signals?: boolean;
  confidence: ConfidenceInfo;
}

export interface ForecastResponse {
  crop: string;
  market: string;
  state?: string;
  district?: string;
  variety?: string;
  status: "OK" | "INSUFFICIENT_DATA";
  message?: string;
  latest_date?: string;
  current_price?: number;
  actual_observations?: number;
  source_type?: string;
  source_name?: string;
  horizons: Record<string, HorizonForecast>;
  overall_confidence: ConfidenceInfo;
  history?: Array<{
    arrival_date: string;
    min_price: number;
    max_price: number;
    modal_price: number;
    arrival_quantity: number | null;
    is_imputed: boolean;
    is_outlier: boolean;
  }>;
}

export interface AdvisoryRequestPayload {
  crop: string;
  variety?: string;
  current_mandi: string;
  quantity_quintals: number;
  buyer_offer_per_quintal?: number | null;
  selling_deadline_days?: number | null;
  urgency_level: "immediate" | "moderate" | "flexible";
  storage_available: boolean;
  storage_type?: string;
  storage_cost_per_quintal_per_day?: number | null;
  storage_loss_pct_override?: number | null;
  groundnut_moisture_status: "unknown" | "dry_safe" | "needs_drying" | "damp";
  groundnut_moisture_pct?: number | null;
  preferred_mandis?: string[];
  allow_partial_sell: boolean;
}

export interface WaitOption {
  horizon_days: number;
  p10_price: number;
  p50_price: number;
  p90_price: number;
  selected_model: string;
  beats_baseline: boolean;
  confidence: string;
  confidence_score: number;
  storage_loss_pct: number;
  storage_cost_per_quintal: number;
  net_p50_per_quintal: number;
  total_lot_p50: number;
  net_p10_per_quintal: number;
  net_p90_per_quintal: number;
}

export interface AdvisoryResponse {
  crop: string;
  telugu_crop_name: string;
  perishability?: string;
  current_mandi: string;
  quantity_quintals: number;
  recommended_action: string;
  recommended_wait_days?: number | null;
  confidence: "HIGH" | "MEDIUM" | "LOW" | "UNAVAILABLE";
  confidence_score: number;
  current_modal_price: number | null;
  buyer_offer_per_quintal?: number | null;
  recommended_net_per_quintal: number | null;
  recommended_total_lot_net: number | null;
  option_differences?: {
    vs_sell_now_per_quintal: number | null;
    vs_sell_now_total_lot: number | null;
    vs_best_alternative_per_quintal: number | null;
    vs_best_alternative_total_lot: number | null;
    vs_best_wait_per_quintal: number | null;
    vs_best_wait_total_lot: number | null;
  };
  sell_now_option: MandiComparisonItem | null;
  best_today_option?: MandiComparisonItem | null;
  best_alternative_mandi: MandiComparisonItem | null;
  all_mandi_comparisons: MandiComparisonItem[];
  wait_options: WaitOption[];
  partial_sell_option: {
    sell_now_fraction: number;
    sell_now_quintals: number;
    sell_now_market: string;
    sell_now_net_per_quintal: number;
    sell_now_lot_net: number;
    hold_quintals: number;
    hold_horizon_days: number;
    hold_net_per_quintal: number;
    hold_lot_net: number;
    combined_net_per_quintal: number;
    combined_total_lot_net: number;
  } | null;
  storage_selected?: {
    storage_available: boolean;
    type: string;
    max_holding_days: number;
    cost_per_quintal_per_day: number;
    assumed_loss_pct: number;
  };
  break_even_price_per_quintal: number | null;
  break_even_explanation: string;
  forecast_summary?: Record<string, any> | null;
  reasons: string[];
  risks: string[];
  assumptions_used: string[];
  data_freshness: {
    latest_date?: string | null;
    source_type: string;
    source_name?: string;
  };
  sms_summary: {
    english: string;
    telugu: string;
  };
}

export interface CropProfile {
  crop_name: string;
  telugu_name: string;
  crop_category: string;
  perishability: string;
  requires_moisture_check: boolean;
  safe_moisture_pct: number | null;
  shelf_life_guidance: string;
  max_advisable_holding_days: number;
  cold_storage_max_holding_days: number;
  storage_types: Array<{
    type: string;
    max_holding_days: number;
    expected_loss_pct_min: number;
    expected_loss_pct_max: number;
    default_loss_pct_for_horizon: number;
    default_cost_per_quintal_per_day: number;
    cost_is_assumed: boolean;
    conditions: string;
  }>;
  important_quality_conditions: string;
  warnings: string[];
  source_name: string;
  source_url: string;
  verification_status: string;
  assumptions_note: string;
}

export interface DataSourceStatus {
  source_key: string;
  source_name: string;
  status: string;
  is_configured: boolean;
  last_checked: string | null;
  last_successful_fetch: string | null;
  latest_observation_date: string | null;
  record_count: number;
  dataset_category: string;
  details: Record<string, any>;
  error_message: string | null;
}

export interface TransportRateCard {
  id?: number;
  origin_mandi: string;
  destination_mandi: string;
  distance_km: number;
  distance_is_estimated: boolean;
  vehicle_type: string;
  vehicle_capacity_quintals: number;
  per_km_cost: number;
  loading_cost_per_quintal: number;
  unloading_cost_per_quintal: number;
  handling_cost_per_quintal: number;
  transit_loss_pct: number;
  is_simulated: boolean;
  quotation_source: string;
  updated_at?: string;
}
