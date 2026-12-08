import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { CloudRain, Droplets, RefreshCw, Thermometer } from "lucide-react";
import { api } from "@/services/api";
import { formatINR, formatNumber } from "@/lib/utils";
import { getChartPalette } from "@/lib/chartTheme";
import { useLanguage } from "@/context/LanguageContext";
import { useTheme } from "@/context/ThemeContext";
import { useMarketSelection } from "@/hooks/useMarketSelection";
import {
  AlertBanner,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  FreshnessBadge,
  LoadingState,
  SelectField,
  SourceBadge,
} from "@/components/ui/primitives";

export function WeatherArrivalsPage() {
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
  } = useMarketSelection("Tomato", "Kurnool", "Andhra Pradesh");

  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getWeatherArrivals(crop, market)
      .then((res) => {
        if (active) setData(res);
      })
      .catch((e) => {
        if (active) setError(e.message || "Could not load weather and supply signals.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [crop, market, reloadTick]);

  const weather = data?.weather;
  const series = data?.combined_series || [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
        <div>
          <div className="eyebrow mb-1">06 · Agro-Climate &amp; Supply</div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
            {t.nav.weather}
          </h1>
          <p className="text-sm text-muted-foreground mt-1 max-w-2xl">
            See how past rainfall, temperature, and daily market supply quantities relate to crop prices in {market}.
          </p>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 shrink-0 lg:min-w-[440px]">
          {filters?.states && filters.states.length > 1 && (
            <SelectField
              id="weather-state"
              label={t.common.state}
              value={stateName}
              onChange={setStateName}
              options={filters.states.map((s) => ({ value: s, label: s }))}
            />
          )}
          <SelectField
            id="weather-crop"
            label={t.common.selectedCrop}
            value={crop}
            onChange={setCrop}
            options={allCrops.map((c) => ({ value: c, label: c }))}
          />
          <SelectField
            id="weather-mandi"
            label={t.common.yourMandi}
            value={market}
            onChange={setMarket}
            options={stateMarkets.map((m) => ({ value: m, label: m }))}
          />
        </div>
      </div>

      <AlertBanner variant="info" title="Past Weather Observations Only — Never Future Rain Forecasts">
        Rainfall, temperature, and humidity come from recorded satellite/weather observations at {market}&apos;s location.
        They help show harvest disruption and spoilage risks, and are never presented as future weather predictions.
      </AlertBanner>

      {error ? (
        <AlertBanner
          variant="danger"
          title="Could not load weather & arrival signals"
          action={
            <Button variant="outline" size="sm" onClick={() => setReloadTick((x) => x + 1)}>
              <RefreshCw className="h-3.5 w-3.5" /> {t.common.tryAgain}
            </Button>
          }
        >
          {error}
        </AlertBanner>
      ) : loading ? (
        <LoadingState message={`Loading observed weather and mandi supply data for ${crop} (${market})...`} />
      ) : !weather?.available ? (
        <EmptyState
          icon="alert"
          title={`Weather Data Not Synced for ${market}`}
          description={weather?.message || "Weather records are not cached for this mandi yet."}
          action={
            <Link to="/reports">
              <Button variant="outline">Open Reports &amp; Refresh Data</Button>
            </Link>
          }
        />
      ) : (
        <>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card interactive>
              <CardContent className="pt-5 space-y-1.5">
                <div className="flex items-center justify-between text-xs font-semibold text-muted-foreground">
                  <span>Past 7d / 30d Rainfall</span>
                  <CloudRain className="h-4 w-4 text-info" />
                </div>
                <div className="font-display text-2xl font-bold tabular-nums text-foreground">
                  {formatNumber(weather.rainfall_7d_mm, 1)} / {formatNumber(weather.rainfall_30d_mm, 1)} mm
                </div>
                <FreshnessBadge latestDate={weather.latest_observation_date} />
              </CardContent>
            </Card>
            <Card interactive>
              <CardContent className="pt-5 space-y-1.5">
                <div className="flex items-center justify-between text-xs font-semibold text-muted-foreground">
                  <span>30-Day Avg Temperature</span>
                  <Thermometer className="h-4 w-4 text-warning" />
                </div>
                <div className="font-display text-2xl font-bold tabular-nums text-foreground">
                  {formatNumber(weather.avg_temp_30d_c, 1)} °C
                </div>
                <SourceBadge sourceType={weather.source_type} />
              </CardContent>
            </Card>
            <Card interactive>
              <CardContent className="pt-5 space-y-1.5">
                <div className="flex items-center justify-between text-xs font-semibold text-muted-foreground">
                  <span>30-Day Humidity</span>
                  <Droplets className="h-4 w-4 text-info" />
                </div>
                <div className="font-display text-2xl font-bold tabular-nums text-foreground">
                  {weather.avg_humidity_30d_pct !== null && weather.avg_humidity_30d_pct !== undefined
                    ? `${formatNumber(weather.avg_humidity_30d_pct, 1)}%`
                    : "Not reported"}
                </div>
                <div className="text-xs text-muted-foreground">High humidity increases storage rot risk.</div>
              </CardContent>
            </Card>
            <Card interactive>
              <CardContent className="pt-5 space-y-2">
                <div className="text-xs font-semibold text-muted-foreground">Observed Price Link (r)</div>
                <div className="text-xs space-y-1.5 tabular-nums text-muted-foreground">
                  <div className="flex justify-between">
                    <span>Price vs. Supply (Arrivals):</span>
                    <strong className="font-mono text-foreground">{data?.price_arrival_correlation ?? "N/A"}</strong>
                  </div>
                  <div className="flex justify-between">
                    <span>Price vs. Rainfall:</span>
                    <strong className="font-mono text-foreground">{data?.price_rainfall_correlation ?? "N/A"}</strong>
                  </div>
                </div>
                <div className="text-[11px] text-muted-foreground">Negative r often means higher supply lowered price.</div>
              </CardContent>
            </Card>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card>
              <CardHeader>
                <CardTitle>
                  Price vs. Market Supply Arrivals — {crop} ({market})
                </CardTitle>
                <p className="text-xs text-muted-foreground mt-0.5">
                  When heavy arrivals enter the mandi (bars), prices (mint line) often dip.
                </p>
              </CardHeader>
              <CardContent className="h-72 sm:h-80">
                {data?.arrivals_available && series.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={series} margin={{ top: 10, right: 16, left: 4, bottom: 12 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
                      <XAxis
                        dataKey="arrival_date"
                        tick={{ fontSize: 11, fill: chart.axisText }}
                        tickFormatter={(d) => String(d).slice(5)}
                      />
                      <YAxis yAxisId="p" width={58} tick={{ fontSize: 11, fill: chart.axisText }} tickFormatter={(v) => `₹${v}`} />
                      <YAxis yAxisId="a" orientation="right" width={50} tick={{ fontSize: 11, fill: chart.axisText }} />
                      <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8, color: chart.axisText }} />
                      <Tooltip
                        contentStyle={chart.tooltipStyle}
                        labelStyle={chart.tooltipLabelStyle}
                        formatter={(val: any, name: string) =>
                          name.includes("Arrivals")
                            ? [`${formatNumber(Number(val), 0)} quintals`, name]
                            : [formatINR(Number(val)), name]
                        }
                      />
                      <Bar yAxisId="a" dataKey="arrival_quantity" name="Arrivals (quintals)" fill={chart.mutedBar} />
                      <Line
                        yAxisId="p"
                        type="monotone"
                        dataKey="modal_price"
                        name="Modal Price (₹/q)"
                        stroke={chart.primary}
                        strokeWidth={2.4}
                        dot={false}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    title="Supply Quantities Unavailable"
                    description={`Daily arrival volume was not reported for ${crop} in ${market}.`}
                  />
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Daily Rainfall (mm) &amp; Average Temperature (°C)</CardTitle>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Heavy rain can slow harvest transport temporarily or raise spoilage risk in transit.
                </p>
              </CardHeader>
              <CardContent className="h-72 sm:h-80">
                {series.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <ComposedChart data={series} margin={{ top: 10, right: 16, left: 0, bottom: 12 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
                      <XAxis
                        dataKey="arrival_date"
                        tick={{ fontSize: 11, fill: chart.axisText }}
                        tickFormatter={(d) => String(d).slice(5)}
                      />
                      <YAxis yAxisId="r" width={46} tick={{ fontSize: 11, fill: chart.axisText }} tickFormatter={(v) => `${v}mm`} />
                      <YAxis
                        yAxisId="t"
                        orientation="right"
                        width={46}
                        tick={{ fontSize: 11, fill: chart.axisText }}
                        tickFormatter={(v) => `${v}°`}
                      />
                      <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8, color: chart.axisText }} />
                      <Tooltip
                        contentStyle={chart.tooltipStyle}
                        labelStyle={chart.tooltipLabelStyle}
                        formatter={(val: any, name: string) =>
                          name.includes("Rain") ? [`${val} mm`, name] : [`${val} °C`, name]
                        }
                      />
                      <Bar yAxisId="r" dataKey="rainfall_mm" name="Observed Rain (mm)" fill={chart.info} />
                      <Line
                        yAxisId="t"
                        type="monotone"
                        dataKey="temp_avg_c"
                        name="Avg Temp (°C)"
                        stroke={chart.warning}
                        strokeWidth={2.2}
                        dot={false}
                      />
                    </ComposedChart>
                  </ResponsiveContainer>
                ) : (
                  <EmptyState
                    title="No Aligned Weather Observations"
                    description={`No aligned daily weather and price points exist yet for ${crop} in ${market}.`}
                  />
                )}
              </CardContent>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Plain-Language Summary of What This Means</CardTitle>
            </CardHeader>
            <CardContent className="space-y-2.5 text-sm text-foreground/90 leading-relaxed">
              {(data?.explanations || []).map((exp: string, idx: number) => (
                <p key={idx} className="flex items-start gap-2.5">
                  <span className="mt-2 h-2 w-2 rounded-full bg-primary shrink-0" />
                  <span>{exp}</span>
                </p>
              ))}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
