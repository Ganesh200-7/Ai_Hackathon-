import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  ArrowRight,
  CloudRain,
  HelpCircle,
  MapPin,
  RefreshCw,
  ShieldCheck,
  Sprout,
  TrendingDown,
  TrendingUp,
  Truck,
} from "lucide-react";
import { api } from "@/services/api";
import type { AdvisoryResponse, ForecastResponse, MandiComparisonItem } from "@/types/api";
import { formatINR, formatNumber } from "@/lib/utils";
import { getChartPalette } from "@/lib/chartTheme";
import { useLanguage } from "@/context/LanguageContext";
import { useTheme } from "@/context/ThemeContext";
import { formatActionHeading } from "@/i18n/translations";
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

export function OverviewPage() {
  const { lang, t } = useLanguage();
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
    availableCropsForMarket,
  } = useMarketSelection("Onion", "Kurnool", "Andhra Pradesh");

  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [comparisons, setComparisons] = useState<MandiComparisonItem[]>([]);
  const [advisory, setAdvisory] = useState<AdvisoryResponse | null>(null);
  const [weatherIntel, setWeatherIntel] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);

    Promise.all([
      api.getForecast(crop, market),
      api.compareMandis({ crop, origin_mandi: market, quantity_quintals: 25 }),
      api.runAdvisory({
        crop,
        current_mandi: market,
        quantity_quintals: 25,
        urgency_level: "moderate",
        storage_available: crop !== "Tomato" && crop !== "Fresh Green Chilli",
        groundnut_moisture_status: crop === "Groundnut" ? "unknown" : "dry_safe",
        allow_partial_sell: true,
      }),
      api.getWeatherArrivals(crop, market),
    ])
      .then(([fc, cmp, adv, wi]) => {
        if (!active) return;
        setForecast(fc);
        setComparisons(cmp.comparisons || []);
        setAdvisory(adv);
        setWeatherIntel(wi);
      })
      .catch((e) => {
        if (active) setError(e.message || "Unable to connect to backend services.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [crop, market, reloadTick]);

  const h14 = forecast?.horizons?.["14"];
  const bestMandi = comparisons[0];
  const recentTrendData = (forecast?.history || []).slice(-30);
  const activeConfidenceLevel = advisory?.confidence || forecast?.overall_confidence?.level || "UNAVAILABLE";
  const activeSourceType = forecast?.source_type || advisory?.data_freshness?.source_type;
  const activeLatestDate = forecast?.latest_date || advisory?.data_freshness?.latest_date;

  return (
    <div className="space-y-6">
      {/* Hero Header & Quick Selectors */}
      <div className="relative overflow-hidden rounded-xl surface-card p-5 sm:p-6 space-y-5">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -top-24 -right-24 h-64 w-64 rounded-full opacity-20 blur-3xl"
          style={{ background: "var(--gradient-primary)" }}
        />

        <div className="relative flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
          <div className="space-y-2.5">
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant="default">Mandi Mitra</Badge>
              <SourceBadge sourceType={activeSourceType} />
              <FreshnessBadge latestDate={activeLatestDate} />
            </div>
            <h1 className="font-display text-2xl sm:text-3xl font-bold text-foreground tracking-tight leading-snug">
              {t.home.title}
            </h1>
            <p className="text-sm sm:text-base text-muted-foreground max-w-3xl leading-relaxed">{t.home.subtitle}</p>
          </div>

          <div className="flex flex-wrap gap-2.5 shrink-0">
            <Link to="/advisory">
              <Button size="md" className="w-full sm:w-auto">
                {t.home.ctaAdvisory} <ArrowRight className="h-4 w-4" />
              </Button>
            </Link>
            <Link to="/compare">
              <Button variant="outline" size="md" className="w-full sm:w-auto">
                {t.home.ctaCompare}
              </Button>
            </Link>
          </div>
        </div>

        {/* Responsive Selectors */}
        <div className="relative grid grid-cols-1 sm:grid-cols-3 gap-3 pt-4 border-t border-border/70">
          {filters?.states && filters.states.length > 1 && (
            <SelectField
              id="home-state"
              label={t.common.state}
              value={stateName}
              onChange={setStateName}
              options={filters.states.map((s) => ({ value: s, label: s }))}
            />
          )}
          <SelectField
            id="home-crop"
            label={t.common.selectedCrop}
            value={crop}
            onChange={setCrop}
            options={availableCropsForMarket.map((c) => ({ value: c, label: c }))}
          />
          <SelectField
            id="home-mandi"
            label={t.common.yourMandi}
            value={market}
            onChange={setMarket}
            options={stateMarkets.map((m) => ({ value: m, label: m }))}
          />
        </div>
      </div>

      {error && (
        <AlertBanner
          variant="danger"
          title="Connection notice — unable to reach market service"
          action={
            <Button variant="outline" size="sm" onClick={() => setReloadTick((x) => x + 1)}>
              <RefreshCw className="h-3.5 w-3.5" /> {t.common.tryAgain}
            </Button>
          }
        >
          {error}. Make sure the Mandi Mitra backend server is running and try again.
        </AlertBanner>
      )}

      {!loading && activeSourceType === "SIMULATED_DEMO_DATA" && (
        <AlertBanner variant="warning" title="Demo Fallback Data Shown for This Region">
          This crop-mandi pair currently displays clearly labelled <strong>{t.sources.SIMULATED_DEMO_DATA}</strong> while
          historical API coverage syncs (live weather &amp; daily snapshots remain active). Manage sources in{" "}
          <Link to="/reports" className="underline font-semibold text-primary">
            {t.nav.reports}
          </Link>
          .
        </AlertBanner>
      )}

      {loading ? (
        <LoadingState message={`Checking prices, nearby mandis, and selling advice for ${crop} in ${market}...`} />
      ) : (
        <>
          {/* 5 Key Farmer Questions Stat Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
            {/* Q1: Today's price */}
            <Card interactive>
              <CardContent className="pt-5 space-y-2">
                <div className="flex items-start justify-between gap-2 text-xs font-semibold text-muted-foreground">
                  <span>{t.home.q1Title}</span>
                  <MapPin className="h-4 w-4 text-primary shrink-0" />
                </div>
                <div className="font-display text-2xl sm:text-3xl font-bold text-foreground tabular-nums">
                  {formatINR(forecast?.current_price ?? advisory?.current_modal_price)}
                  <span className="text-xs font-sans font-medium text-muted-foreground"> {t.common.perQuintal}</span>
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed">{t.home.q1Explain}</p>
                <div className="pt-1 font-mono text-[11px] text-muted-foreground">
                  {market} · {activeLatestDate || "Latest"}
                </div>
              </CardContent>
            </Card>

            {/* Q2: 2-week price outlook */}
            <Card interactive>
              <CardContent className="pt-5 space-y-2">
                <div className="flex items-start justify-between gap-2 text-xs font-semibold text-muted-foreground">
                  <span>{t.home.q2Title}</span>
                  {h14?.direction === "DOWN" ? (
                    <TrendingDown className="h-4 w-4 text-destructive shrink-0" />
                  ) : (
                    <TrendingUp className="h-4 w-4 text-success shrink-0" />
                  )}
                </div>
                {h14?.status === "OK" ? (
                  <>
                    <div className="font-display text-2xl sm:text-3xl font-bold text-foreground tabular-nums">
                      {formatINR(h14.p50)}
                      <span className="text-xs font-sans font-medium text-muted-foreground"> {t.common.perQuintal}</span>
                    </div>
                    <p className="text-xs text-muted-foreground leading-relaxed">
                      Expected trend: <strong className="text-foreground">{h14.direction}</strong> (
                      {h14.expected_change_pct && h14.expected_change_pct >= 0 ? "+" : ""}
                      {h14.expected_change_pct}%). Range {formatINR(h14.p10)}–{formatINR(h14.p90)}.
                    </p>
                  </>
                ) : (
                  <p className="text-xs font-semibold text-warning pt-1">
                    {forecast?.actual_observations
                      ? `Only ${forecast.actual_observations} recorded days available (60+ needed for safe 2-week forecasting).`
                      : "Not enough historical data to estimate future prices safely."}
                  </p>
                )}
              </CardContent>
            </Card>

            {/* Q3: Best Net Return Mandi */}
            <Card interactive>
              <CardContent className="pt-5 space-y-2">
                <div className="flex items-start justify-between gap-2 text-xs font-semibold text-muted-foreground">
                  <span>{t.home.q3Title}</span>
                  <Truck className="h-4 w-4 text-info shrink-0" />
                </div>
                {bestMandi ? (
                  <>
                    <div className="font-display text-xl sm:text-2xl font-bold text-foreground truncate">
                      {bestMandi.market}
                    </div>
                    <div className="text-base font-bold text-primary tabular-nums">
                      {formatINR(bestMandi.net_per_quintal)} {t.common.perQuintal} net
                    </div>
                    <p className="text-xs text-muted-foreground leading-relaxed">
                      After {formatINR(bestMandi.transport_per_quintal)}/q transport &amp; fees (25q benchmark).
                    </p>
                  </>
                ) : (
                  <p className="text-xs text-muted-foreground pt-1">No nearby mandi quotes available for {crop}.</p>
                )}
              </CardContent>
            </Card>

            {/* Q4: Sell Now or Wait */}
            <Card interactive className="tone-primary">
              <CardContent className="pt-5 space-y-2">
                <div className="flex items-start justify-between gap-2 text-xs font-semibold text-primary">
                  <span>{t.home.q4Title}</span>
                  <Sprout className="h-4 w-4 text-primary shrink-0" />
                </div>
                <div className="font-display text-lg sm:text-xl font-bold text-primary leading-snug">
                  {formatActionHeading(advisory?.recommended_action, lang)}
                </div>
                <div className="text-sm font-bold text-foreground tabular-nums">
                  Est. {formatINR(advisory?.recommended_net_per_quintal)} {t.common.perQuintal}
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed">{t.home.q4Explain}</p>
              </CardContent>
            </Card>

            {/* Q5: Confidence */}
            <Card interactive>
              <CardContent className="pt-5 space-y-2">
                <div className="flex items-start justify-between gap-2 text-xs font-semibold text-muted-foreground">
                  <span>{t.home.q5Title}</span>
                  <ShieldCheck className="h-4 w-4 text-accent shrink-0" />
                </div>
                <div className="pt-1">
                  <ConfidenceBadge level={activeConfidenceLevel} />
                </div>
                <p className="text-xs text-muted-foreground leading-relaxed pt-1">
                  {forecast?.overall_confidence?.reasons?.[0] || t.home.q5Explain}
                </p>
              </CardContent>
            </Card>
          </div>

          {/* Charts Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                <div>
                  <CardTitle>{t.home.mandiCompareTitle}</CardTitle>
                  <p className="text-xs text-muted-foreground mt-0.5">{t.home.mandiCompareSubtitle}</p>
                </div>
                <Link to="/compare" className="text-xs font-semibold text-primary hover:underline shrink-0">
                  {t.home.ctaCompare} →
                </Link>
              </CardHeader>
              <CardContent className="h-80">
                {comparisons.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={comparisons} margin={{ top: 10, right: 16, left: 4, bottom: 12 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
                      <XAxis dataKey="market" tick={{ fontSize: 12, fill: chart.axisText }} />
                      <YAxis width={58} tick={{ fontSize: 12, fill: chart.axisText }} tickFormatter={(v) => `₹${v}`} />
                      <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8, color: chart.axisText }} />
                      <Tooltip
                        contentStyle={chart.tooltipStyle}
                        labelStyle={chart.tooltipLabelStyle}
                        formatter={(val: any, name: string) => [formatINR(Number(val)), name]}
                      />
                      <Bar
                        dataKey="reported_modal_price"
                        name="Mandi Price (₹/q)"
                        fill={chart.mutedBar}
                        radius={[6, 6, 0, 0]}
                      />
                      <Bar
                        dataKey="net_per_quintal"
                        name="Net Cash in Hand (₹/q)"
                        fill={chart.primaryFill}
                        radius={[6, 6, 0, 0]}
                      />
                    </BarChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    title="No Nearby Mandis Found"
                    description={`No comparable nearby markets have recent ${crop} records around ${market}.`}
                  />
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                <div>
                  <CardTitle>
                    {t.home.trendTitle} — {crop} ({market})
                  </CardTitle>
                  <p className="text-xs text-muted-foreground mt-0.5">{t.home.trendSubtitle}</p>
                </div>
                <Link to="/forecast" className="text-xs font-semibold text-primary hover:underline shrink-0">
                  {t.home.ctaForecast} →
                </Link>
              </CardHeader>
              <CardContent className="h-80">
                {recentTrendData.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={recentTrendData} margin={{ top: 10, right: 16, left: 4, bottom: 12 }}>
                      <defs>
                        <linearGradient id="priceFillHome" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="5%" stopColor={chart.primary} stopOpacity={0.32} />
                          <stop offset="95%" stopColor={chart.primary} stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
                      <XAxis
                        dataKey="arrival_date"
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
                        formatter={(val: any) => [formatINR(Number(val)), t.common.actualData]}
                      />
                      <Area
                        type="monotone"
                        dataKey="modal_price"
                        name={t.common.actualData}
                        stroke={chart.primary}
                        strokeWidth={2.4}
                        fill="url(#priceFillHome)"
                      />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    title="Price Chart Unavailable"
                    description={`Not enough recent trading days recorded for ${crop} in ${market}.`}
                  />
                )}
              </CardContent>
            </Card>
          </div>

          {/* Decision Rationale & Weather Context */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card className="lg:col-span-2">
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle className="flex items-center gap-2">
                  <HelpCircle className="h-4 w-4 text-primary" />
                  <span>
                    {t.home.whyTitle} ({crop} · {market})
                  </span>
                </CardTitle>
                <Link to="/advisory" className="text-xs font-semibold text-primary hover:underline">
                  Customize Your Quantity →
                </Link>
              </CardHeader>
              <CardContent className="space-y-3">
                {(advisory?.reasons || []).map((r, i) => (
                  <div key={i} className="flex items-start gap-2.5 text-sm text-foreground/90 leading-relaxed">
                    <span className="mt-2 h-2 w-2 rounded-full bg-primary shrink-0" />
                    <span>{r}</span>
                  </div>
                ))}
                {advisory?.break_even_explanation && (
                  <div className="rounded-lg bg-muted/70 border border-border px-4 py-3 text-xs sm:text-sm text-foreground/90 leading-relaxed">
                    <strong className="text-foreground">Break-Even Check:</strong> {advisory.break_even_explanation}
                  </div>
                )}
                <p className="text-[11px] text-muted-foreground">{t.common.noGuaranteedPrice}</p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between">
                <CardTitle className="flex items-center gap-2">
                  <CloudRain className="h-4 w-4 text-info" /> {t.home.weatherTitle}
                </CardTitle>
                {weatherIntel?.weather?.available && <Badge variant="success">Live Weather</Badge>}
              </CardHeader>
              <CardContent className="space-y-3 text-sm">
                {weatherIntel?.weather?.available ? (
                  <>
                    <div className="grid grid-cols-2 gap-3">
                      <div className="rounded-lg bg-muted/70 border border-border/70 p-3">
                        <div className="text-xs text-muted-foreground">Past 7-Day Rain</div>
                        <div className="font-display text-lg font-bold tabular-nums text-foreground mt-0.5">
                          {formatNumber(weatherIntel.weather.rainfall_7d_mm, 1)} mm
                        </div>
                      </div>
                      <div className="rounded-lg bg-muted/70 border border-border/70 p-3">
                        <div className="text-xs text-muted-foreground">30-Day Avg Temp</div>
                        <div className="font-display text-lg font-bold tabular-nums text-foreground mt-0.5">
                          {formatNumber(weatherIntel.weather.avg_temp_30d_c, 1)} °C
                        </div>
                      </div>
                    </div>
                    <div className="rounded-lg bg-muted/70 border border-border/70 p-3">
                      <div className="text-xs text-muted-foreground">Mandi Arrival Supply Change</div>
                      <div className="text-base font-bold tabular-nums text-foreground mt-0.5">
                        {weatherIntel.arrivals_available && weatherIntel.arrival_change_pct !== null
                          ? `${weatherIntel.arrival_change_pct >= 0 ? "+" : ""}${weatherIntel.arrival_change_pct}% vs prior weeks`
                          : "Supply quantity not reported"}
                      </div>
                    </div>
                    <p className="text-xs text-muted-foreground">
                      Observed up to {weatherIntel.weather.latest_observation_date} (historical weather only, not a
                      forecast).
                    </p>
                  </>
                ) : (
                  <p className="text-xs text-muted-foreground">
                    Historical weather summary is unavailable for {market}. Check{" "}
                    <Link to="/reports" className="underline font-semibold text-primary">
                      Reports
                    </Link>
                    .
                  </p>
                )}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
