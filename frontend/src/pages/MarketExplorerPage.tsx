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
import { ArrowRight, RefreshCw } from "lucide-react";
import { api } from "@/services/api";
import type { MarketPricesResponse } from "@/types/api";
import { formatINR, formatNumber } from "@/lib/utils";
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
  EmptyState,
  FreshnessBadge,
  InputField,
  LoadingState,
  SelectField,
  SourceBadge,
} from "@/components/ui/primitives";

export function MarketExplorerPage() {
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
    stateDistricts,
    allCrops,
  } = useMarketSelection("Tomato", "Kurnool", "Andhra Pradesh");

  const [district, setDistrict] = useState("");
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [priceData, setPriceData] = useState<MarketPricesResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    if (filters?.date_range?.min && filters?.date_range?.max && !endDate) {
      applyQuickDays(90, filters.date_range.max);
    }
  }, [filters]);

  function applyQuickDays(days: number, overrideMax?: string) {
    const maxStr = overrideMax || filters?.date_range?.max || "";
    if (!maxStr) return;
    setEndDate(maxStr);
    const d = new Date(maxStr);
    d.setDate(d.getDate() - days);
    setStartDate(d.toISOString().slice(0, 10));
  }

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getMarketPrices({
        state: stateName,
        district,
        commodity: crop,
        market,
        start_date: startDate,
        end_date: endDate,
        limit: 400,
      })
      .then((pr) => {
        if (active) setPriceData(pr);
      })
      .catch((e) => {
        if (active) setError(e.message || "Could not load market prices.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [stateName, district, crop, market, startDate, endDate, reloadTick]);

  const summary = priceData?.summary;
  const recentRows = [...(priceData?.records || [])].reverse().slice(0, 15);

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <div className="eyebrow mb-1">01 · Market Explorer</div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
            {t.nav.marketPrice}
          </h1>
          <p className="text-sm text-muted-foreground mt-1">
            See today&apos;s modal, low, and high prices, daily market supply, and recent daily price movements.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <SourceBadge sourceType={summary?.source_type} />
          <FreshnessBadge latestDate={summary?.latest_date} />
        </div>
      </div>

      {/* Filters Card */}
      <Card>
        <CardContent className="pt-5 space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-6 gap-3">
            <SelectField
              id="market-state"
              label={t.common.state}
              value={stateName}
              onChange={(s) => {
                setDistrict("");
                setStateName(s);
              }}
              options={(filters?.states || ["Andhra Pradesh", "Maharashtra"]).map((s) => ({ value: s, label: s }))}
            />
            <SelectField
              id="market-district"
              label={`${t.common.district} (${t.common.optional})`}
              value={district}
              onChange={setDistrict}
              options={[
                { value: "", label: t.common.allDistricts },
                ...stateDistricts.map((d) => ({ value: d, label: d })),
              ]}
            />
            <SelectField
              id="market-crop"
              label={t.common.selectedCrop}
              value={crop}
              onChange={setCrop}
              options={allCrops.map((c) => ({ value: c, label: c }))}
            />
            <SelectField
              id="market-name"
              label={t.common.yourMandi}
              value={market}
              onChange={setMarket}
              options={stateMarkets.map((m) => ({ value: m, label: m }))}
            />
            <InputField label="From Date" type="date" value={startDate} onChange={setStartDate} />
            <InputField label="To Date" type="date" value={endDate} onChange={setEndDate} />
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-3 border-t border-border/70">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-muted-foreground">Quick window:</span>
              <Button variant="outline" size="sm" onClick={() => applyQuickDays(30)}>
                Last 30 Days
              </Button>
              <Button variant="outline" size="sm" onClick={() => applyQuickDays(90)}>
                Last 90 Days
              </Button>
              <Button variant="outline" size="sm" onClick={() => applyQuickDays(365)}>
                Last 1 Year
              </Button>
            </div>
            <Link to="/compare">
              <Button variant="secondary" size="sm">
                Compare Net Returns Nearby <ArrowRight className="h-3.5 w-3.5" />
              </Button>
            </Link>
          </div>
        </CardContent>
      </Card>

      {error && (
        <AlertBanner
          variant="danger"
          title="Could not fetch mandi prices"
          action={
            <Button variant="outline" size="sm" onClick={() => setReloadTick((x) => x + 1)}>
              <RefreshCw className="h-3.5 w-3.5" /> {t.common.tryAgain}
            </Button>
          }
        >
          {error}
        </AlertBanner>
      )}

      {loading ? (
        <LoadingState message={`Loading ${crop} rates for ${market}...`} />
      ) : !priceData?.available ? (
        <EmptyState
          icon="alert"
          title={`No Market Records for ${crop} in ${market}`}
          description="Try choosing 'All Districts', extending the date window, or switching to a mandi where this crop is actively traded."
          action={
            <Button
              variant="outline"
              onClick={() => {
                setDistrict("");
                applyQuickDays(365);
              }}
            >
              Reset District &amp; Show 1 Year
            </Button>
          }
        />
      ) : (
        <>
          {/* Farmer-Friendly Price Strip */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-4">
            <Card interactive>
              <CardContent className="pt-5">
                <div className="text-xs font-semibold text-muted-foreground">Latest Typical Price (Modal)</div>
                <div className="font-display text-2xl sm:text-3xl font-bold tabular-nums text-foreground mt-1">
                  {formatINR(summary?.latest_modal_price)}
                  <span className="text-xs font-sans font-normal text-muted-foreground">/q</span>
                </div>
                <div className="font-mono text-xs text-muted-foreground mt-1">{summary?.latest_date}</div>
              </CardContent>
            </Card>
            <Card interactive>
              <CardContent className="pt-5">
                <div className="text-xs font-semibold text-muted-foreground">Day&apos;s Lowest – Highest</div>
                <div className="font-display text-lg font-bold tabular-nums text-foreground mt-1">
                  {formatINR(summary?.latest_min_price)} – {formatINR(summary?.latest_max_price)}
                </div>
                <div className="text-xs text-muted-foreground mt-1">Variety: {summary?.variety || "FAQ"}</div>
              </CardContent>
            </Card>
            <Card interactive>
              <CardContent className="pt-5">
                <div className="text-xs font-semibold text-muted-foreground">Change in Past 7 Days</div>
                <div
                  className={`font-display text-2xl font-bold tabular-nums mt-1 ${
                    (summary?.change_7d_pct || 0) >= 0 ? "text-success" : "text-destructive"
                  }`}
                >
                  {(summary?.change_7d_pct || 0) >= 0 ? "+" : ""}
                  {summary?.change_7d_pct ?? 0}%
                </div>
                <div className="text-xs text-muted-foreground mt-1">
                  30-day avg: {formatINR(summary?.avg_30d_modal_price)}/q
                </div>
              </CardContent>
            </Card>
            <Card interactive>
              <CardContent className="pt-5">
                <div className="text-xs font-semibold text-muted-foreground">Avg. Daily Crop Supply</div>
                <div className="font-display text-2xl font-bold tabular-nums text-foreground mt-1">
                  {summary?.avg_30d_arrival_quantity
                    ? `${formatNumber(summary.avg_30d_arrival_quantity, 0)} q`
                    : "Not reported"}
                </div>
                <div className="text-xs text-muted-foreground mt-1">Quintals arriving per day</div>
              </CardContent>
            </Card>
            <Card interactive>
              <CardContent className="pt-5">
                <div className="text-xs font-semibold text-muted-foreground">Price Record Count</div>
                <div className="font-display text-xl font-bold tabular-nums text-foreground mt-1">
                  {summary?.observations_count ?? 0} real days
                </div>
                <div className="text-xs text-muted-foreground mt-1">
                  {summary?.outliers_count ?? 0} spike flags · {summary?.imputed_count ?? 0} short gaps filled
                </div>
              </CardContent>
            </Card>
          </div>

          {/* Historical Chart */}
          <Card>
            <CardHeader>
              <CardTitle>
                Daily Price History (Low / Modal / High) &amp; Market Arrivals — {crop} ({market})
              </CardTitle>
              <p className="text-xs text-muted-foreground mt-0.5">
                Mint line shows the typical modal price (₹/q). Muted bars show total supply arriving (quintals).
              </p>
            </CardHeader>
            <CardContent className="h-80">
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={priceData?.records || []} margin={{ top: 10, right: 16, left: 4, bottom: 12 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
                  <XAxis
                    dataKey="arrival_date"
                    tick={{ fontSize: 11, fill: chart.axisText }}
                    tickFormatter={(d) => String(d).slice(5)}
                  />
                  <YAxis
                    yAxisId="price"
                    width={58}
                    tick={{ fontSize: 12, fill: chart.axisText }}
                    tickFormatter={(v) => `₹${v}`}
                  />
                  <YAxis yAxisId="arr" orientation="right" width={52} tick={{ fontSize: 11, fill: chart.axisText }} />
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
                  <Bar yAxisId="arr" dataKey="arrival_quantity" name="Arrivals (quintals)" fill={chart.mutedBar} />
                  <Line
                    yAxisId="price"
                    type="monotone"
                    dataKey="max_price"
                    name="Highest Price (₹/q)"
                    stroke={chart.accent}
                    strokeDasharray="3 3"
                    dot={false}
                  />
                  <Line
                    yAxisId="price"
                    type="monotone"
                    dataKey="modal_price"
                    name="Modal Price (₹/q)"
                    stroke={chart.primary}
                    strokeWidth={2.5}
                    dot={false}
                  />
                  <Line
                    yAxisId="price"
                    type="monotone"
                    dataKey="min_price"
                    name="Lowest Price (₹/q)"
                    stroke={chart.mutedLine}
                    strokeDasharray="3 3"
                    dot={false}
                  />
                </ComposedChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Recent Daily Prices Table */}
          <Card>
            <CardHeader>
              <CardTitle>Recent Reported Days ({market})</CardTitle>
              <p className="text-xs text-muted-foreground mt-0.5">
                Shows whether each day is an actual mandi report, a short gap estimate, or flagged for an unusual price spike.
              </p>
            </CardHeader>
            <CardContent className="overflow-x-auto scroll-x-smooth">
              <table className="w-full min-w-[620px] text-xs sm:text-sm text-left">
                <thead>
                  <tr className="border-b border-border text-muted-foreground text-xs uppercase tracking-wider">
                    <th className="py-2.5 pr-4">Date</th>
                    <th className="py-2.5 px-3 text-right">Low (₹/q)</th>
                    <th className="py-2.5 px-3 text-right">Typical Modal (₹/q)</th>
                    <th className="py-2.5 px-3 text-right">High (₹/q)</th>
                    <th className="py-2.5 px-3 text-right">Arrivals (q)</th>
                    <th className="py-2.5 pl-3">Data Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/60 tabular-nums">
                  {recentRows.map((row, idx) => (
                    <tr key={`${row.arrival_date}-${idx}`} className="hover:bg-muted/40 transition-colors">
                      <td className="py-2.5 pr-4 font-mono text-xs font-medium text-foreground">{row.arrival_date}</td>
                      <td className="py-2.5 px-3 text-right text-muted-foreground">{formatINR(row.min_price)}</td>
                      <td className="py-2.5 px-3 text-right font-bold text-foreground">{formatINR(row.modal_price)}</td>
                      <td className="py-2.5 px-3 text-right text-muted-foreground">{formatINR(row.max_price)}</td>
                      <td className="py-2.5 px-3 text-right text-muted-foreground">
                        {row.arrival_quantity !== null && row.arrival_quantity !== undefined
                          ? `${formatNumber(row.arrival_quantity, 0)} q`
                          : "—"}
                      </td>
                      <td className="py-2.5 pl-3">
                        {row.is_outlier ? (
                          <Badge variant="warning">Price Spike Flagged</Badge>
                        ) : row.is_imputed ? (
                          <Badge variant="neutral">Short-Gap Estimated</Badge>
                        ) : (
                          <Badge variant="success">Actual Report</Badge>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
