import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Area,
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowRight, HelpCircle, RefreshCw, TrendingDown, TrendingUp } from "lucide-react";
import { api } from "@/services/api";
import type { ForecastResponse } from "@/types/api";
import { formatINR } from "@/lib/utils";
import { getChartPalette } from "@/lib/chartTheme";
import { useLanguage } from "@/context/LanguageContext";
import { useTheme } from "@/context/ThemeContext";
import { useMarketSelection } from "@/hooks/useMarketSelection";
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ConfidenceBadge,
  EmptyState,
  FreshnessBadge,
  LoadingState,
  SelectField,
  SourceBadge,
} from "@/components/ui/primitives";

export function PriceForecastPage() {
  const { t } = useLanguage();
  const { theme } = useTheme();
  const chart = getChartPalette(theme);

  const {
    filters,
    stateName,
    setStateName,
    crop,
    setCrop,
    market,
    setMarket,
    stateMarkets,
    allCrops,
  } = useMarketSelection("Onion", "Kurnool", "Andhra Pradesh");

  const [selectedHorizon, setSelectedHorizon] = useState<"14" | "21" | "28">("14");
  const [forecastTab, setForecastTab] = useState<"farmer" | "technical">("farmer");
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getForecast(crop, market)
      .then((res) => {
        if (active) setForecast(res);
      })
      .catch((e) => {
        if (active) setError(e.message || "Could not load price forecast.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [crop, market, reloadTick]);

  const activeH = forecast?.horizons?.[selectedHorizon];

  // Build combined historical + forecast trajectory chart data
  const chartData: any[] = [];
  if (forecast?.status === "OK" && forecast.history?.length) {
    const tail = forecast.history.slice(-45);
    tail.forEach((pt, idx) => {
      const isLast = idx === tail.length - 1;
      chartData.push({
        date: pt.arrival_date,
        historical: pt.modal_price,
        p50: isLast ? pt.modal_price : null,
        bandBase: isLast ? pt.modal_price : null,
        bandRange: isLast ? 0 : null,
      });
    });

    const latestDt = new Date(forecast.latest_date || tail[tail.length - 1].arrival_date);
    ["7", "14", "21", "28"].forEach((hKey) => {
      const h = forecast.horizons[hKey];
      if (h?.status === "OK" && h.p10 && h.p50 && h.p90) {
        const dt = new Date(latestDt);
        dt.setDate(dt.getDate() + Number(hKey));
        chartData.push({
          date: `${dt.toISOString().slice(0, 10)} (+${hKey}d)`,
          historical: null,
          p50: h.p50,
          p10: h.p10,
          p90: h.p90,
          bandBase: h.p10,
          bandRange: Math.max(0, h.p90 - h.p10),
        });
      }
    });
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
        <div>
          <div className="eyebrow mb-1">02 · Multi-Horizon Forecasting</div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
            {t.forecast.title}
          </h1>
          <p className="text-sm text-muted-foreground mt-1 max-w-2xl">{t.forecast.subtitle}</p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 shrink-0 lg:min-w-[440px]">
          {filters?.states && filters.states.length > 1 && (
            <SelectField
              id="forecast-state"
              label={t.common.state}
              value={stateName}
              onChange={setStateName}
              options={filters.states.map((s) => ({ value: s, label: s }))}
            />
          )}
          <SelectField
            id="forecast-crop"
            label={t.common.selectedCrop}
            value={crop}
            onChange={setCrop}
            options={allCrops.map((c) => ({ value: c, label: c }))}
          />
          <SelectField
            id="forecast-mandi"
            label={t.common.yourMandi}
            value={market}
            onChange={setMarket}
            options={stateMarkets.map((m) => ({ value: m, label: m }))}
          />
        </div>
      </div>

      {error ? (
        <AlertBanner
          variant="danger"
          title="Unable to load forecast"
          action={
            <Button variant="outline" size="sm" onClick={() => setReloadTick((x) => x + 1)}>
              <RefreshCw className="h-3.5 w-3.5" /> {t.common.tryAgain}
            </Button>
          }
        >
          {error}
        </AlertBanner>
      ) : loading ? (
        <LoadingState message={`Checking 14, 21, and 28 day price forecasts for ${crop} in ${market}...`} />
      ) : forecast?.status !== "OK" ? (
        <EmptyState
          icon="alert"
          title="Insufficient Verified Historical Data"
          description={`${
            forecast?.message || "Insufficient verified historical data for reliable forecasting."
          } Found ${forecast?.actual_observations ?? 0} real market days for ${crop} in ${market}; at least 60 non-imputed days are required so no guessed prices are shown.`}
          action={
            <Link to="/compare">
              <Button variant="outline">Compare Nearby Mandis Today Instead</Button>
            </Link>
          }
        />
      ) : (
        <>
          {/* Current Status Strip & Segmented Tabs */}
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 rounded-xl surface-card p-4">
            <div className="flex flex-wrap items-center gap-2">
              <SourceBadge sourceType={forecast.source_type} />
              <ConfidenceBadge level={activeH?.confidence?.level} />
              <FreshnessBadge latestDate={forecast.latest_date} />
              {forecast.current_price !== undefined && (
                <Badge variant="default">Current Price: {formatINR(forecast.current_price)}/q</Badge>
              )}
            </div>

            <div className="inline-flex rounded-lg border border-border bg-muted p-1 text-xs self-start sm:self-auto">
              <button
                type="button"
                onClick={() => setForecastTab("farmer")}
                className={`min-h-[34px] px-3.5 rounded-md font-semibold transition-all ${
                  forecastTab === "farmer"
                    ? "bg-card text-primary shadow-sm border border-border/80"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {t.forecast.farmerTab}
              </button>
              <button
                type="button"
                onClick={() => setForecastTab("technical")}
                className={`min-h-[34px] px-3.5 rounded-md font-semibold transition-all ${
                  forecastTab === "technical"
                    ? "bg-card text-primary shadow-sm border border-border/80"
                    : "text-muted-foreground hover:text-foreground"
                }`}
              >
                {t.forecast.technicalTab}
              </button>
            </div>
          </div>

          {/* Plain-English Guide for Farmers */}
          <div className="rounded-xl border tone-info p-4 text-xs sm:text-sm text-foreground">
            <div className="font-display font-semibold flex items-center gap-1.5 mb-2.5 text-info">
              <HelpCircle className="h-4 w-4" />
              <span>{t.forecast.simpleGuideTitle}</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5 text-xs">
              <div className="rounded-lg bg-card/85 border border-border/70 p-2.5 text-muted-foreground">
                <strong className="text-foreground">{t.forecast.expectedPrice}:</strong> Most likely future price, never a
                guaranteed rate.
              </div>
              <div className="rounded-lg bg-card/85 border border-border/70 p-2.5 text-muted-foreground">
                <strong className="text-foreground">{t.forecast.lowerRange}:</strong> Price may drop near this level if
                supply increases.
              </div>
              <div className="rounded-lg bg-card/85 border border-border/70 p-2.5 text-muted-foreground">
                <strong className="text-foreground">{t.forecast.upperRange}:</strong> Price may rise near this level if
                demand strengthens.
              </div>
              <div className="rounded-lg bg-card/85 border border-border/70 p-2.5 text-muted-foreground">
                <strong className="text-foreground">{t.forecast.howReliable}:</strong> {t.confidence.helper}
              </div>
            </div>
          </div>

          {/* Question Label + 14 / 21 / 28 Day Horizon Cards */}
          <div className="space-y-3">
            <div className="text-sm font-semibold text-foreground">{t.forecast.horizonQuestion}</div>
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {(["14", "21", "28"] as const).map((hKey) => {
                const h = forecast.horizons[hKey];
                const isSelected = selectedHorizon === hKey;
                return (
                  <button
                    type="button"
                    key={hKey}
                    onClick={() => setSelectedHorizon(hKey)}
                    className={`text-left rounded-xl border p-5 transition-all surface-card hover-lift ${
                      isSelected
                        ? "border-primary ring-2 ring-ring/30 shadow-[0_0_24px_-12px_var(--primary)]"
                        : "border-border"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="eyebrow">
                        {hKey}-Day Horizon ({Number(hKey) / 7} Weeks Ahead)
                      </span>
                      {h?.direction && (
                        <Badge variant={h.direction === "UP" ? "success" : h.direction === "DOWN" ? "danger" : "neutral"}>
                          {h.direction === "UP" ? (
                            <TrendingUp className="h-3 w-3" />
                          ) : h.direction === "DOWN" ? (
                            <TrendingDown className="h-3 w-3" />
                          ) : null}
                          <span>
                            {h.direction} ({h.expected_change_pct! >= 0 ? "+" : ""}
                            {h.expected_change_pct}%)
                          </span>
                        </Badge>
                      )}
                    </div>
                    {h?.status === "OK" ? (
                      <div className="mt-3 space-y-2.5">
                        <div>
                          <div className="text-[11px] font-medium text-muted-foreground">{t.forecast.expectedPrice}</div>
                          <div className="font-display text-3xl font-bold text-foreground tabular-nums">
                            {formatINR(h.p50)}
                            <span className="text-sm font-sans font-normal text-muted-foreground"> /quintal</span>
                          </div>
                        </div>
                        <div className="grid grid-cols-2 gap-2 rounded-lg bg-muted/70 border border-border/60 p-2.5 text-xs tabular-nums">
                          <div>
                            <div className="text-muted-foreground">Lower Range</div>
                            <div className="font-bold text-foreground">{formatINR(h.p10)}/q</div>
                          </div>
                          <div>
                            <div className="text-muted-foreground">Upper Range</div>
                            <div className="font-bold text-foreground">{formatINR(h.p90)}/q</div>
                          </div>
                        </div>
                        <div className="pt-1 flex items-center justify-between text-xs text-muted-foreground font-mono">
                          <span>Reliability: {h.confidence.level}</span>
                          <span>Model: {h.selected_model}</span>
                        </div>
                      </div>
                    ) : (
                      <div className="mt-3 text-xs font-medium text-warning">
                        Not enough history for a {hKey}-day forecast.
                      </div>
                    )}
                  </button>
                );
              })}
            </div>
          </div>

          {forecastTab === "farmer" ? (
            <div className="space-y-6">
              <Card>
                <CardHeader>
                  <CardTitle>{t.forecast.chartTitle}</CardTitle>
                  <p className="text-xs text-muted-foreground mt-0.5">{t.forecast.chartSubtitle}</p>
                </CardHeader>
                <CardContent className="h-80 sm:h-96">
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={chartData} margin={{ top: 12, right: 16, left: 4, bottom: 12 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
                      <XAxis
                        dataKey="date"
                        tick={{ fontSize: 11, fill: chart.axisText }}
                        tickFormatter={(d) => String(d).slice(5)}
                      />
                      <YAxis
                        width={58}
                        tick={{ fontSize: 12, fill: chart.axisText }}
                        domain={["auto", "auto"]}
                        tickFormatter={(v) => `₹${v}`}
                      />
                      <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8, color: chart.axisText }} />
                      <Tooltip
                        contentStyle={chart.tooltipStyle}
                        labelStyle={chart.tooltipLabelStyle}
                        formatter={(val: any, name: string) => {
                          if (name === "bandBase") return [null, null];
                          if (name.includes("Range")) return [formatINR(Number(val)), "Range Width (Upper - Lower)"];
                          return [formatINR(Number(val)), name];
                        }}
                      />
                      <Area type="monotone" dataKey="bandBase" stackId="band" stroke="none" fill="transparent" legendType="none" />
                      <Area
                        type="monotone"
                        dataKey="bandRange"
                        stackId="band"
                        stroke="none"
                        fill={chart.warning}
                        fillOpacity={0.22}
                        name="Possible Lower–Upper Range"
                      />
                      <Line
                        type="monotone"
                        dataKey="historical"
                        name={t.common.actualData}
                        stroke={chart.primary}
                        strokeWidth={2.6}
                        dot={false}
                      />
                      <Line
                        type="monotone"
                        dataKey="p50"
                        name={t.common.predictedData}
                        stroke={chart.warning}
                        strokeWidth={2.6}
                        strokeDasharray="6 4"
                        dot={{ r: 4 }}
                      />
                      {forecast.latest_date && (
                        <ReferenceLine x={forecast.latest_date} stroke={chart.mutedLine} strokeDasharray="3 3" label="Today" />
                      )}
                    </ComposedChart>
                  </ResponsiveContainer>
                </CardContent>
              </Card>

              <AlertBanner
                variant="warning"
                title="Important Reminder Before Storing Produce"
                action={
                  <Link to="/advisory">
                    <Button size="sm">
                      Check Storage Costs &amp; Advice <ArrowRight className="h-3.5 w-3.5" />
                    </Button>
                  </Link>
                }
              >
                {t.common.noGuaranteedPrice} Even if prices rise over {selectedHorizon} days, storage charges and weight loss
                can reduce your real profit.
              </AlertBanner>
            </div>
          ) : (
            /* Technical Model Comparison & Ablation */
            <div className="space-y-6">
              <AlertBanner variant="info" title="Chronological Model Evaluation Protocol">
                {activeH?.seasonal_naive_rule ||
                  "SeasonalNaive compares against lag-365d when >=380d history exists, or 28d/7d seasonal cycle otherwise."}{" "}
                Direction accuracy classifies UP / DOWN / STABLE with an explicit ±{activeH?.stable_threshold_pct ?? 2.5}% band.
              </AlertBanner>

              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <Card>
                  <CardHeader>
                    <CardTitle>{selectedHorizon}-Day Test Metrics (Baselines vs ETS / ARIMA / ML)</CardTitle>
                    <p className="text-xs text-muted-foreground mt-0.5">{activeH?.selection_note}</p>
                  </CardHeader>
                  <CardContent className="overflow-x-auto scroll-x-smooth">
                    <table className="w-full min-w-[460px] text-xs text-left">
                      <thead>
                        <tr className="border-b border-border text-muted-foreground uppercase tracking-wider">
                          <th className="py-2 pr-3">Model</th>
                          <th className="py-2 px-2 text-right">MAE</th>
                          <th className="py-2 px-2 text-right">RMSE</th>
                          <th className="py-2 px-2 text-right">MAPE %</th>
                          <th className="py-2 pl-2 text-right">Dir. Acc %</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-border/60 tabular-nums">
                        {(activeH?.all_models || []).map((m) => (
                          <tr
                            key={m.model_name}
                            className={m.model_name === activeH?.selected_model ? "tone-primary font-bold" : ""}
                          >
                            <td className="py-2 pr-3 font-mono text-foreground">
                              {m.model_name}{" "}
                              {m.is_baseline && <Badge variant="neutral">Baseline</Badge>}
                            </td>
                            <td className="py-2 px-2 text-right">{formatINR(m.test.mae)}</td>
                            <td className="py-2 px-2 text-right">{formatINR(m.test.rmse)}</td>
                            <td className="py-2 px-2 text-right">{m.test.mape ?? m.test.smape ?? "—"}%</td>
                            <td className="py-2 pl-2 text-right">{m.test.direction_accuracy ?? "—"}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </CardContent>
                </Card>

                <Card>
                  <CardHeader>
                    <CardTitle>Signal Contribution Test (Price vs Weather vs Arrivals)</CardTitle>
                    <p className="text-xs text-muted-foreground mt-0.5">
                      Out-of-sample test error (MAE in ₹ — lower is more accurate)
                    </p>
                  </CardHeader>
                  <CardContent className="h-64">
                    {activeH?.ablation && activeH.ablation.length > 0 ? (
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={activeH.ablation} layout="vertical" margin={{ top: 5, right: 20, left: 20, bottom: 5 }}>
                          <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
                          <XAxis type="number" tickFormatter={(v) => `₹${v}`} tick={{ fontSize: 11, fill: chart.axisText }} />
                          <YAxis type="category" dataKey="stage" width={155} tick={{ fontSize: 11, fill: chart.axisText }} />
                          <Tooltip
                            contentStyle={chart.tooltipStyle}
                            labelStyle={chart.tooltipLabelStyle}
                            formatter={(v: any) => [formatINR(Number(v)), "Test MAE (lower is better)"]}
                          />
                          <Bar dataKey="test_mae" name="Test MAE (₹/q)" fill={chart.accent} radius={[0, 4, 4, 0]} />
                        </BarChart>
                      </ResponsiveContainer>
                    ) : (
                      <EmptyState
                        title="Ablation Unavailable"
                        description="Weather & arrival ablation requires sufficient historical supply/weather overlap."
                      />
                    )}
                  </CardContent>
                </Card>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
