import React from "react";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi, beforeEach } from "vitest";
import { AppRoutes } from "@/App";

const mockFilters = {
  states: ["Andhra Pradesh", "Maharashtra"],
  districts: ["Kurnool", "Nandyal"],
  commodities: ["Tomato", "Onion", "Groundnut"],
  markets: ["Kurnool", "Adoni", "Nandyal"],
  state_markets: { "Andhra Pradesh": ["Kurnool", "Adoni", "Nandyal"], Maharashtra: ["Pune", "Nashik"] },
  state_districts: { "Andhra Pradesh": ["Kurnool", "Nandyal"], Maharashtra: ["Pune", "Nashik"] },
  date_range: { min: "2025-10-12", max: "2026-12-08" },
  market_commodities: { Kurnool: ["Tomato", "Onion", "Groundnut"], Pune: ["Onion", "Tomato"] },
};

const mockAdvisory = {
  crop: "Tomato",
  telugu_crop_name: "టమోటా (Tomato)",
  perishability: "HIGH",
  current_mandi: "Kurnool",
  quantity_quintals: 25,
  recommended_action: "SELL AT ANOTHER MANDI",
  confidence: "MEDIUM",
  confidence_score: 64,
  current_modal_price: 1850,
  recommended_net_per_quintal: 1940,
  recommended_total_lot_net: 48500,
  option_differences: {
    vs_sell_now_per_quintal: 212,
    vs_sell_now_total_lot: 5300,
    vs_best_alternative_per_quintal: 0,
    vs_best_alternative_total_lot: 0,
    vs_best_wait_per_quintal: null,
    vs_best_wait_total_lot: null,
  },
  sell_now_option: {
    market: "Kurnool",
    district: "Kurnool",
    is_origin: true,
    latest_date: "2026-12-08",
    reported_modal_price: 1850,
    price_used_for_calculation: 1850,
    used_buyer_offer: false,
    distance_km: 8,
    distance_is_estimated: true,
    vehicle_type: "Auto",
    transport_per_quintal: 42,
    handling_per_quintal: 15,
    transit_loss_pct: 0.5,
    selling_expenses_per_quintal: 55,
    net_per_quintal: 1728,
    total_lot_net: 43200,
    transport_is_simulated: true,
    quotation_source: "SIMULATED",
    price_source_type: "SIMULATED_DEMO_DATA",
  },
  best_alternative_mandi: {
    market: "Adoni",
    district: "Kurnool",
    is_origin: false,
    latest_date: "2026-12-08",
    reported_modal_price: 2150,
    price_used_for_calculation: 2150,
    used_buyer_offer: false,
    distance_km: 103,
    distance_is_estimated: true,
    vehicle_type: "LCV",
    transport_per_quintal: 98,
    handling_per_quintal: 20,
    transit_loss_pct: 1.5,
    selling_expenses_per_quintal: 63,
    net_per_quintal: 1940,
    total_lot_net: 48500,
    transport_is_simulated: true,
    quotation_source: "SIMULATED",
    price_source_type: "SIMULATED_DEMO_DATA",
  },
  all_mandi_comparisons: [],
  wait_options: [],
  partial_sell_option: null,
  storage_selected: {
    storage_available: false,
    type: "No Storage",
    max_holding_days: 0,
    cost_per_quintal_per_day: 8,
    assumed_loss_pct: 7,
  },
  break_even_price_per_quintal: 2150,
  break_even_explanation: "You need at least ₹2,150/quintal after 7 days for waiting to become attractive.",
  reasons: ["Adoni offers better net return after transport expenses."],
  risks: ["Transport quote is simulated."],
  assumptions_used: ["Simulated rate card used."],
  data_freshness: { latest_date: "2026-12-08", source_type: "SIMULATED_DEMO_DATA" },
  sms_summary: {
    english: "Mandi Mitra Advisory — Tomato (Kurnool): Recommendation: SELL AT ANOTHER MANDI.",
    telugu: "మీ టమోటా పంటకు Adoni మెరుగైన ధర అందించవచ్చు. సిఫార్సు: SELL AT ANOTHER MANDI.",
  },
};

function setupFetchMock() {
  globalThis.fetch = vi.fn(async (input: RequestInfo | URL) => {
    const url = String(input);
    let body: any = {};
    if (url.includes("/market/filters")) body = mockFilters;
    else if (url.includes("/market/prices")) {
      body = {
        available: true,
        records: [{ arrival_date: "2026-12-08", min_price: 1700, max_price: 2000, modal_price: 1850, arrival_quantity: 420 }],
        summary: { latest_date: "2026-12-08", latest_modal_price: 1850, latest_min_price: 1700, latest_max_price: 2000, change_7d_pct: 2.1, source_type: "SIMULATED_DEMO_DATA" },
      };
    } else if (url.includes("/market/compare")) {
      body = {
        crop: "Tomato",
        origin_mandi: "Kurnool",
        quantity_quintals: 25,
        best_mandi: mockAdvisory.best_alternative_mandi,
        comparisons: [mockAdvisory.best_alternative_mandi, mockAdvisory.sell_now_option],
      };
    } else if (url.includes("/forecast/evaluation")) {
      body = { generated_at: "2026-12-08", evaluation_table: [] };
    } else if (url.includes("/forecast")) {
      body = {
        crop: "Tomato",
        market: "Kurnool",
        status: "OK",
        latest_date: "2026-12-08",
        current_price: 1850,
        actual_observations: 350,
        source_type: "SIMULATED_DEMO_DATA",
        variety: "Hybrid",
        horizons: {
          "14": { horizon_days: 14, status: "OK", p10: 1700, p50: 1960, p90: 2150, direction: "UP", expected_change_pct: 5.9, selected_model: "Ridge_Price", beats_baseline: true, signals_used: ["Historical Prices"], metrics: { mae: 110, rmse: 140, mape: 6.0, smape: 6.1, direction_accuracy: 68, n_eval: 60 }, all_models: [{ model_name: "SeasonalNaive", is_baseline: true, validation: {}, test: { mae: 180, rmse: 210, mape: 9.8, smape: 9.5, direction_accuracy: 52, n_eval: 60 } }], ablation: [], confidence: { level: "MEDIUM", score: 68, reasons: [] } },
          "21": { horizon_days: 21, status: "OK", p10: 1680, p50: 1990, p90: 2210, direction: "UP", expected_change_pct: 7.5, selected_model: "Ridge_Price", beats_baseline: true, signals_used: ["Historical Prices"], metrics: { mae: 120, rmse: 150, mape: 6.3, smape: 6.5, direction_accuracy: 65, n_eval: 60 }, all_models: [], ablation: [], confidence: { level: "MEDIUM", score: 66, reasons: [] } },
          "28": { horizon_days: 28, status: "OK", p10: 1650, p50: 1920, p90: 2180, direction: "UP", expected_change_pct: 3.8, selected_model: "Persistence", beats_baseline: false, signals_used: ["Historical Prices"], metrics: { mae: 145, rmse: 180, mape: 7.5, smape: 7.8, direction_accuracy: 52, n_eval: 60 }, all_models: [], ablation: [], confidence: { level: "MEDIUM", score: 54, reasons: [] } },
        },
        overall_confidence: { level: "MEDIUM", score: 68, reasons: ["Moderate historical reliability."] },
        history: [{ arrival_date: "2026-12-08", min_price: 1700, max_price: 2000, modal_price: 1850, arrival_quantity: 420, is_imputed: false, is_outlier: false }],
      };
    } else if (url.includes("/advisory")) {
      body = mockAdvisory;
    } else if (url.includes("/crops")) {
      body = { crops: [{ crop_name: "Tomato", telugu_name: "టమోటా", crop_category: "Vegetable", perishability: "HIGH", requires_moisture_check: false, safe_moisture_pct: null, shelf_life_guidance: "3-7 days", max_advisable_holding_days: 5, cold_storage_max_holding_days: 10, storage_types: [{ type: "No Storage", max_holding_days: 2, expected_loss_pct_min: 4, expected_loss_pct_max: 10, default_loss_pct_for_horizon: 7, default_cost_per_quintal_per_day: 8, cost_is_assumed: true, conditions: "Shade" }], important_quality_conditions: "Use crates", warnings: ["Highly perishable"], source_name: "ICAR-CIPHET", source_url: "https://ciphet.res.in/", verification_status: "VERIFIED_GUIDANCE_WITH_ASSUMED_LOCAL_COSTS", assumptions_note: "Assumed costs" }] };
    } else if (url.includes("/weather-arrivals")) {
      body = { crop: "Tomato", market: "Kurnool", weather: { available: true, rainfall_7d_mm: 2.1, rainfall_30d_mm: 15.0, avg_temp_30d_c: 26.4, avg_humidity_30d_pct: 61.2, latest_observation_date: "2026-12-05", source_type: "VERIFIED_SOURCE_DATA" }, arrivals_available: true, arrival_change_pct: -4.2, explanations: ["Arrivals steady."], combined_series: [] };
    } else if (url.includes("/system/data-source-status")) {
      body = { sources: [{ source_key: "nasa_power", source_name: "NASA POWER", status: "CONNECTED", is_configured: true, record_count: 440, latest_observation_date: "2026-12-05", last_checked: "2026-12-08T12:00:00Z", dataset_category: "Weather", details: {}, error_message: null }], uploads: [] };
    } else if (url.includes("/reports/summary")) {
      body = { data_quality: { data_quality_score: 95.4, actual_observations: 25121, missing_record_pct: 11.52, outliers_flagged: 178, duplicates_removed: 283, date_coverage: { start: "2023-01-01", end: "2026-12-08" } }, model_evaluation: [], economic_backtest: null };
    } else if (url.includes("/transport-rates")) {
      body = { rate_cards: [] };
    }
    return new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } });
  }) as any;
}

describe("Mandi Mitra Frontend", () => {
  beforeEach(() => {
    if (typeof window.localStorage?.removeItem === "function") {
      window.localStorage.removeItem("mandi_mitra_lang");
    }
    setupFetchMock();
  });

  it("renders farmer-friendly Home dashboard, 5 key questions, and Telugu switcher", async () => {
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    expect(screen.getByText(/Should I sell today/i)).toBeInTheDocument();
    await waitFor(() => {
      expect(screen.getAllByText(/SELL AT ANOTHER MANDI/i).length).toBeGreaterThanOrEqual(1);
    });

    // Global Telugu language switch updates navigation & dashboard copy cleanly, then restore English
    fireEvent.click(screen.getAllByRole("button", { name: /^తెలుగు$/i })[0]);
    expect(screen.getByText(/ఇప్పుడే అమ్మాలా, ఆగాలా/i)).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole("button", { name: /^English$/i })[0]);
  });

  it("renders Best Mandi Finder page and ranks net return over raw rate", async () => {
    render(
      <MemoryRouter initialEntries={["/compare"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/Adoni Mandi/i)).toBeInTheDocument();
      expect(screen.getAllByText(/Best Net Return/i).length).toBeGreaterThanOrEqual(1);
    });
  });

  it("renders Sell or Wait Advisory form, validation, and Telugu/English SMS toggle", async () => {
    render(
      <MemoryRouter initialEntries={["/advisory"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getAllByText(/SELL AT ANOTHER MANDI/i).length).toBeGreaterThanOrEqual(1);
    });

    const englishButtons = screen.getAllByRole("button", { name: /^English$/i });
    fireEvent.click(englishButtons[englishButtons.length - 1]);
    expect(screen.getByText(/Mandi Mitra Advisory — Tomato/i)).toBeInTheDocument();

    const qtyInput = screen.getByLabelText(/How much crop do you have/i);
    fireEvent.change(qtyInput, { target: { value: "0" } });
    fireEvent.click(screen.getByRole("button", { name: /Get Sell or Wait Advice/i }));
    await waitFor(() => {
      expect(screen.getAllByText(/greater than 0/i).length).toBeGreaterThanOrEqual(1);
    });
  });

  it("navigates to Reports page and displays connected sources", async () => {
    render(
      <MemoryRouter initialEntries={["/reports"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/Data Sources, Quality & Evaluation Reports/i)).toBeInTheDocument();
      expect(screen.getByText(/CONNECTED/i)).toBeInTheDocument();
    });
  });

  it("renders Price Forecast 14/21/28-day cards and handles insufficient data state", async () => {
    const { unmount } = render(
      <MemoryRouter initialEntries={["/forecast"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/14-Day Horizon/i)).toBeInTheDocument();
      expect(screen.getByText(/21-Day Horizon/i)).toBeInTheDocument();
      expect(screen.getByText(/28-Day Horizon/i)).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole("button", { name: /Technical Accuracy & Models/i }));
    await waitFor(() => {
      expect(screen.getAllByText(/SeasonalNaive/i).length).toBeGreaterThanOrEqual(1);
    });
    unmount();

    globalThis.fetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.includes("/market/filters")) return new Response(JSON.stringify(mockFilters), { status: 200 });
      return new Response(
        JSON.stringify({
          crop: "Fresh Green Chilli",
          market: "Dhone",
          status: "INSUFFICIENT_DATA",
          message: "Insufficient verified historical data for reliable forecasting.",
          actual_observations: 25,
          horizons: {},
          overall_confidence: { level: "UNAVAILABLE", score: 0, reasons: [] },
        }),
        { status: 200 }
      );
    }) as any;

    render(
      <MemoryRouter initialEntries={["/forecast"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText("Insufficient Verified Historical Data")).toBeInTheDocument();
    });
  });

  it("handles API errors gracefully on Home Dashboard", async () => {
    globalThis.fetch = vi.fn(async () => new Response(JSON.stringify({ detail: "Backend unavailable" }), { status: 500 })) as any;
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/Connection notice/i)).toBeInTheDocument();
    });
  });

  it("renders Today's Market Price, Crop & Storage, and Weather & Arrivals routes cleanly", async () => {
    const r1 = render(
      <MemoryRouter initialEntries={["/explorer"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/Latest Typical Price/i)).toBeInTheDocument();
    });
    r1.unmount();

    const r2 = render(
      <MemoryRouter initialEntries={["/crops"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/Safe Shelf-Life Guidance/i)).toBeInTheDocument();
    });
    r2.unmount();

    render(
      <MemoryRouter initialEntries={["/weather"]}>
        <AppRoutes />
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText(/Past Weather Observations Only/i)).toBeInTheDocument();
    });
  });
});
