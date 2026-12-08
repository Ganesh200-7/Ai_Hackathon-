import type {
  AdvisoryRequestPayload,
  AdvisoryResponse,
  CropProfile,
  DataSourceStatus,
  ForecastResponse,
  MandiComparisonItem,
  MarketFilters,
  MarketPricesResponse,
  TransportRateCard,
} from "@/types/api";

const API_BASE = "/api";

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init);
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const errBody = await resp.json();
      if (errBody?.detail) detail = String(errBody.detail);
    } catch {
      // ignore non-json error bodies
    }
    throw new Error(detail);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  getFilters(): Promise<MarketFilters> {
    return requestJson(`${API_BASE}/market/filters`);
  },
  getMarketPrices(params: {
    state?: string;
    district?: string;
    commodity?: string;
    market?: string;
    start_date?: string;
    end_date?: string;
    limit?: number;
  }): Promise<MarketPricesResponse> {
    const sp = new URLSearchParams();
    Object.entries(params).forEach(([k, v]) => {
      if (v !== undefined && v !== null && v !== "") sp.set(k, String(v));
    });
    return requestJson(`${API_BASE}/market/prices?${sp.toString()}`);
  },
  compareMandis(params: {
    crop: string;
    origin_mandi: string;
    quantity_quintals: number;
    buyer_offer_per_quintal?: number | null;
  }): Promise<{
    crop: string;
    origin_mandi: string;
    quantity_quintals: number;
    best_mandi: MandiComparisonItem | null;
    comparisons: MandiComparisonItem[];
  }> {
    const sp = new URLSearchParams({
      crop: params.crop,
      origin_mandi: params.origin_mandi,
      quantity_quintals: String(params.quantity_quintals),
    });
    if (params.buyer_offer_per_quintal) {
      sp.set("buyer_offer_per_quintal", String(params.buyer_offer_per_quintal));
    }
    return requestJson(`${API_BASE}/market/compare?${sp.toString()}`);
  },
  getForecast(crop: string, market: string): Promise<ForecastResponse> {
    const sp = new URLSearchParams({ crop, market });
    return requestJson(`${API_BASE}/forecast?${sp.toString()}`);
  },
  getForecastEvaluation(): Promise<{ generated_at: string; evaluation_table: any[] }> {
    return requestJson(`${API_BASE}/forecast/evaluation`);
  },
  runAdvisory(payload: AdvisoryRequestPayload): Promise<AdvisoryResponse> {
    return requestJson(`${API_BASE}/advisory`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },
  getDemoScenarios(): Promise<{
    scenarios: Array<{
      id: string;
      title: string;
      subtitle: string;
      input: AdvisoryRequestPayload;
      result: AdvisoryResponse;
    }>;
  }> {
    return requestJson(`${API_BASE}/advisory/scenarios`);
  },
  getCrops(): Promise<{ crops: CropProfile[] }> {
    return requestJson(`${API_BASE}/crops`);
  },
  updateCropConfig(payload: {
    crop_name: string;
    max_advisable_holding_days?: number;
    storage_type?: string;
    default_cost_per_quintal_per_day?: number;
    default_loss_pct_for_horizon?: number;
  }): Promise<{ status: string; crop: CropProfile }> {
    return requestJson(`${API_BASE}/crops`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },
  getWeatherArrivals(crop: string, market: string): Promise<any> {
    const sp = new URLSearchParams({ crop, market });
    return requestJson(`${API_BASE}/weather-arrivals?${sp.toString()}`);
  },
  getDataSourceStatus(refresh = false): Promise<{
    sources: DataSourceStatus[];
    uploads: any[];
    env_flags: Record<string, boolean>;
  }> {
    return requestJson(`${API_BASE}/system/data-source-status?refresh=${refresh}`);
  },
  triggerUpdate(retrain = false): Promise<any> {
    return requestJson(`${API_BASE}/system/update`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ retrain }),
    });
  },
  getReportsSummary(): Promise<any> {
    return requestJson(`${API_BASE}/reports/summary`);
  },
  runEconomicBacktest(originMandi = "Kurnool", quantityQuintals = 25): Promise<any> {
    return requestJson(
      `${API_BASE}/reports/economic-backtest?origin_mandi=${encodeURIComponent(originMandi)}&quantity_quintals=${quantityQuintals}`,
      { method: "POST" }
    );
  },
  uploadDataset(file: File): Promise<any> {
    const formData = new FormData();
    formData.append("file", file);
    return requestJson(`${API_BASE}/data/upload`, {
      method: "POST",
      body: formData,
    });
  },
  getTransportRates(): Promise<{ rate_cards: TransportRateCard[] }> {
    return requestJson(`${API_BASE}/transport-rates`);
  },
  updateTransportRate(card: TransportRateCard): Promise<{ status: string; rate_card: TransportRateCard }> {
    return requestJson(`${API_BASE}/transport-rates`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(card),
    });
  },
};
