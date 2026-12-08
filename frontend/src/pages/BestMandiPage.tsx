import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { ArrowRight, ArrowUpDown, Award, MapPin, RefreshCw, Truck } from "lucide-react";
import { api } from "@/services/api";
import type { MandiComparisonItem } from "@/types/api";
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
  EmptyState,
  InputField,
  LoadingState,
  SelectField,
  SourceBadge,
} from "@/components/ui/primitives";

export function BestMandiPage() {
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
    availableCropsForMarket,
  } = useMarketSelection("Tomato", "Kurnool", "Andhra Pradesh");

  const [quantity, setQuantity] = useState("25");
  const [buyerOffer, setBuyerOffer] = useState("");
  const [sortBy, setSortBy] = useState<"net_per_quintal" | "reported_modal_price" | "distance_km">("net_per_quintal");

  const [comparisons, setComparisons] = useState<MandiComparisonItem[]>([]);
  const [bestMandi, setBestMandi] = useState<MandiComparisonItem | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  const qtyNum = Number(quantity);
  const qtyError = !quantity || Number.isNaN(qtyNum) || qtyNum <= 0 ? "Please enter a valid crop quantity above 0." : "";

  useEffect(() => {
    if (qtyError) return;
    let active = true;
    setLoading(true);
    setError(null);

    api
      .compareMandis({
        crop,
        origin_mandi: market,
        quantity_quintals: qtyNum,
        buyer_offer_per_quintal: buyerOffer.trim() === "" ? null : Number(buyerOffer),
      })
      .then((res) => {
        if (!active) return;
        setComparisons(res.comparisons || []);
        setBestMandi(res.best_mandi || null);
      })
      .catch((e) => {
        if (active) setError(e.message || "Could not compare nearby mandis.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [crop, market, quantity, buyerOffer, reloadTick, qtyError]);

  const sorted = [...comparisons].sort((a, b) =>
    sortBy === "distance_km" ? a.distance_km - b.distance_km : b[sortBy] - a[sortBy]
  );

  const highestRawMandi = [...comparisons].sort((a, b) => b.reported_modal_price - a.reported_modal_price)[0];
  const originMandiRow = comparisons.find((m) => m.is_origin);
  const netGainVsOrigin =
    bestMandi && originMandiRow ? bestMandi.net_per_quintal - originMandiRow.net_per_quintal : null;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <div className="eyebrow mb-1">03 · Net Realisation Engine</div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
            {t.bestMandi.title}
          </h1>
          <p className="text-sm text-muted-foreground mt-1 max-w-3xl">{t.bestMandi.subtitle}</p>
        </div>
        <Link to="/advisory" className="shrink-0">
          <Button variant="primary">
            Check Sell or Wait Advice <ArrowRight className="h-4 w-4" />
          </Button>
        </Link>
      </div>

      {/* Interactive Filter & Quantity Card */}
      <Card>
        <CardContent className="pt-5 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
          {filters?.states && filters.states.length > 1 && (
            <SelectField
              id="best-mandi-state"
              label={t.common.state}
              value={stateName}
              onChange={setStateName}
              options={filters.states.map((s) => ({ value: s, label: s }))}
            />
          )}
          <SelectField
            id="best-mandi-crop"
            required
            label={t.common.selectedCrop}
            value={crop}
            onChange={setCrop}
            options={availableCropsForMarket.map((c) => ({ value: c, label: c }))}
          />
          <SelectField
            id="best-mandi-origin"
            required
            label={t.common.yourMandi}
            value={market}
            onChange={setMarket}
            options={stateMarkets.map((m) => ({ value: m, label: m }))}
          />
          <InputField
            id="best-mandi-qty"
            required
            label={t.bestMandi.quantityLabel}
            type="number"
            min={1}
            max={5000}
            step="0.5"
            value={quantity}
            errorText={qtyError}
            onChange={setQuantity}
          />
          <InputField
            id="best-mandi-offer"
            label={t.bestMandi.buyerOfferLabel}
            type="number"
            min={0}
            placeholder="Leave empty for mandi rate"
            value={buyerOffer}
            onChange={setBuyerOffer}
          />
        </CardContent>
      </Card>

      {error && (
        <AlertBanner
          variant="danger"
          title="Could not compare markets"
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
        <LoadingState message={`Calculating transport, handling fees & net returns across nearby ${crop} mandis...`} />
      ) : comparisons.length === 0 ? (
        <EmptyState
          icon="alert"
          title={`No Nearby Mandis to Compare for ${crop}`}
          description={`No comparable markets in the same region have recent prices for ${crop}.`}
        />
      ) : (
        <>
          {/* Winner Highlight Card */}
          {bestMandi && (
            <div className="rounded-xl border-2 border-primary tone-primary p-5 sm:p-6 shadow-[0_0_32px_-14px_var(--primary)] space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <Badge variant="success">
                    <Award className="h-3.5 w-3.5" /> {t.bestMandi.bestOptionTag}
                  </Badge>
                  <SourceBadge sourceType={bestMandi.price_source_type} />
                </div>
                <span className="font-mono text-xs font-semibold text-muted-foreground">
                  {crop} · {qtyNum} {t.common.quintals}
                </span>
              </div>

              <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
                <div>
                  <h2 className="font-display text-2xl sm:text-3xl font-bold text-foreground">
                    {bestMandi.market} Mandi
                  </h2>
                  <p className="text-sm text-muted-foreground mt-1">
                    {bestMandi.distance_km} km from {market} ({bestMandi.vehicle_type}) · Market rate{" "}
                    <strong className="text-foreground">{formatINR(bestMandi.reported_modal_price)}/q</strong>
                  </p>
                </div>

                <div className="flex flex-wrap gap-6 tabular-nums">
                  <div>
                    <div className="text-xs font-medium text-muted-foreground">Net Money / Quintal</div>
                    <div className="font-display text-2xl sm:text-3xl font-bold text-primary">
                      {formatINR(bestMandi.net_per_quintal)}
                    </div>
                  </div>
                  <div>
                    <div className="text-xs font-medium text-muted-foreground">Estimated Total ({qtyNum}q)</div>
                    <div className="font-display text-2xl sm:text-3xl font-bold text-foreground">
                      {formatINR(bestMandi.total_lot_net)}
                    </div>
                  </div>
                </div>
              </div>

              <div className="rounded-lg bg-card/85 border border-border px-4 py-3 text-xs sm:text-sm text-foreground/90 leading-relaxed">
                <strong className="text-foreground">{t.bestMandi.whyRecommendedTitle}:</strong>{" "}
                {bestMandi.is_origin
                  ? `Selling locally at ${bestMandi.market} leaves ${formatINR(bestMandi.net_per_quintal)}/q in hand. Farther mandis do not pay enough extra to cover additional truck hire and transit spoilage.`
                  : `${bestMandi.market} returns ${formatINR(netGainVsOrigin)}/q more net cash than selling in ${market} even after subtracting ${formatINR(bestMandi.transport_per_quintal)}/q transport and handling/loss deductions.`}
                {highestRawMandi && highestRawMandi.market !== bestMandi.market && (
                  <span>
                    {" "}
                    Notice {highestRawMandi.market} displays a higher raw rate ({formatINR(highestRawMandi.reported_modal_price)}/q),
                    but higher transport costs reduce its actual money left in hand to{" "}
                    {formatINR(highestRawMandi.net_per_quintal)}/q.
                  </span>
                )}
              </div>
            </div>
          )}

          {/* Chart */}
          <Card>
            <CardHeader>
              <CardTitle>Raw Market Price vs. Actual Net Money in Hand (₹/quintal)</CardTitle>
              <p className="text-xs text-muted-foreground mt-0.5">
                Shows why comparing transport and transit deductions gives a truer picture than price alone.
              </p>
            </CardHeader>
            <CardContent className="h-72 sm:h-80">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={sorted} margin={{ top: 10, right: 16, left: 4, bottom: 12 }}>
                  <CartesianGrid strokeDasharray="3 3" stroke={chart.grid} />
                  <XAxis dataKey="market" tick={{ fontSize: 12, fill: chart.axisText }} />
                  <YAxis width={58} tick={{ fontSize: 12, fill: chart.axisText }} tickFormatter={(v) => `₹${v}`} />
                  <Legend wrapperStyle={{ fontSize: 12, paddingTop: 8, color: chart.axisText }} />
                  <Tooltip
                    contentStyle={chart.tooltipStyle}
                    labelStyle={chart.tooltipLabelStyle}
                    formatter={(val: any, name: string) => [formatINR(Number(val)), name]}
                  />
                  <Bar dataKey="reported_modal_price" name="Displayed Mandi Price" fill={chart.mutedBar} radius={[6, 6, 0, 0]} />
                  <Bar dataKey="net_per_quintal" name="Estimated Net Return" fill={chart.primaryFill} radius={[6, 6, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </CardContent>
          </Card>

          {/* Ranked Mandis Table (Desktop) & Cards (Mobile) */}
          <Card>
            <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div>
                <CardTitle>All Nearby Mandis Ranked ({qtyNum} quintals)</CardTitle>
                <p className="text-xs text-muted-foreground mt-0.5">{t.bestMandi.tableNote}</p>
              </div>
              <div className="flex items-center gap-2 text-xs">
                <ArrowUpDown className="h-4 w-4 text-muted-foreground shrink-0" />
                <select
                  aria-label={t.bestMandi.sortLabel}
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value as any)}
                  className="min-h-[38px] rounded-lg border border-border bg-input px-3 text-xs font-semibold text-foreground"
                >
                  <option value="net_per_quintal" className="bg-popover text-popover-foreground">
                    Best Net Return (₹/q)
                  </option>
                  <option value="distance_km" className="bg-popover text-popover-foreground">
                    Nearest Distance (km)
                  </option>
                  <option value="reported_modal_price" className="bg-popover text-popover-foreground">
                    Highest Market Rate (₹/q)
                  </option>
                </select>
              </div>
            </CardHeader>

            <CardContent className="space-y-4">
              {/* Mobile Stacked Cards */}
              <div className="grid grid-cols-1 gap-3 md:hidden">
                {sorted.map((m, idx) => {
                  const transitLossAmt = Math.round((m.price_used_for_calculation * m.transit_loss_pct) / 100);
                  const otherCosts = m.handling_per_quintal + m.selling_expenses_per_quintal + transitLossAmt;
                  const isTop = bestMandi?.market === m.market;
                  return (
                    <div
                      key={m.market}
                      className={`rounded-xl border p-4 space-y-2.5 text-sm ${
                        isTop ? "border-primary tone-primary" : "border-border bg-card/70"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="font-display font-bold text-foreground">
                          #{idx + 1} {m.market}
                        </div>
                        <div className="flex gap-1.5">
                          {isTop && <Badge variant="success">Best Net</Badge>}
                          {m.is_origin && <Badge variant="neutral">Your Mandi</Badge>}
                        </div>
                      </div>
                      <div className="text-xs text-muted-foreground flex items-center gap-2">
                        <MapPin className="h-3.5 w-3.5" /> {m.distance_km} km · <Truck className="h-3.5 w-3.5" />{" "}
                        {m.vehicle_type}
                      </div>
                      <div className="grid grid-cols-2 gap-2 pt-2 border-t border-border/70 text-xs tabular-nums">
                        <div>
                          <span className="text-muted-foreground">Market Price:</span>{" "}
                          <strong className="text-foreground">{formatINR(m.price_used_for_calculation)}/q</strong>
                        </div>
                        <div>
                          <span className="text-muted-foreground">Transport:</span>{" "}
                          <strong className="text-foreground">-{formatINR(m.transport_per_quintal)}/q</strong>
                        </div>
                        <div>
                          <span className="text-muted-foreground">Other Costs:</span>{" "}
                          <strong className="text-foreground">-{formatINR(otherCosts)}/q</strong>
                        </div>
                        <div>
                          <span className="text-muted-foreground">Net / Quintal:</span>{" "}
                          <strong className="text-primary">{formatINR(m.net_per_quintal)}/q</strong>
                        </div>
                      </div>
                      <div className="rounded-lg bg-muted/70 px-3 py-2 flex items-center justify-between text-xs font-bold tabular-nums">
                        <span className="text-muted-foreground">Estimated Total ({qtyNum}q):</span>
                        <span className="text-base text-primary">{formatINR(m.total_lot_net)}</span>
                      </div>
                    </div>
                  );
                })}
              </div>

              {/* Desktop Table */}
              <div className="hidden md:block overflow-x-auto scroll-x-smooth">
                <table className="w-full text-sm text-left">
                  <thead>
                    <tr className="border-b border-border text-xs uppercase tracking-wider text-muted-foreground">
                      <th className="py-3 pr-4">Mandi &amp; Distance</th>
                      <th className="py-3 px-3 text-right">Market Price</th>
                      <th className="py-3 px-3 text-right">Transport Cost</th>
                      <th className="py-3 px-3 text-right">Other Selling Costs</th>
                      <th className="py-3 px-3 text-right">Expected Net / Quintal</th>
                      <th className="py-3 pl-3 text-right">Estimated Total ({qtyNum}q)</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/60 tabular-nums">
                    {sorted.map((m) => {
                      const transitLossAmt = Math.round((m.price_used_for_calculation * m.transit_loss_pct) / 100);
                      const otherCosts = m.handling_per_quintal + m.selling_expenses_per_quintal + transitLossAmt;
                      const isTop = bestMandi?.market === m.market;
                      return (
                        <tr key={m.market} className={isTop ? "tone-primary" : "hover:bg-muted/40 transition-colors"}>
                          <td className="py-3 pr-4">
                            <div className="font-semibold text-foreground flex items-center gap-1.5">
                              <span>{m.market}</span>
                              {isTop && <Badge variant="success">{t.bestMandi.bestOptionTag}</Badge>}
                              {m.is_origin && <Badge variant="neutral">Your Mandi</Badge>}
                            </div>
                            <div className="text-xs text-muted-foreground mt-0.5 font-mono">
                              {m.distance_km} km {m.distance_is_estimated ? "(est.)" : ""} · {m.vehicle_type} · Updated{" "}
                              {m.latest_date}
                            </div>
                          </td>
                          <td className="py-3 px-3 text-right font-medium text-foreground">
                            {formatINR(m.price_used_for_calculation)}/q
                            {m.used_buyer_offer && <div className="text-[11px] text-primary">Your buyer offer</div>}
                          </td>
                          <td className="py-3 px-3 text-right text-muted-foreground">
                            -{formatINR(m.transport_per_quintal)}/q
                            {m.transport_is_simulated && <div className="text-[11px] text-warning">Estimated rate</div>}
                          </td>
                          <td className="py-3 px-3 text-right text-muted-foreground">
                            -{formatINR(otherCosts)}/q
                            <div className="text-[11px] text-muted-foreground/80">
                              Handling, mandi fee + {m.transit_loss_pct}% transit loss
                            </div>
                          </td>
                          <td className="py-3 px-3 text-right font-bold text-primary">
                            {formatINR(m.net_per_quintal)}/q
                          </td>
                          <td className="py-3 pl-3 text-right font-bold text-foreground">
                            {formatINR(m.total_lot_net)}
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>

              <p className="text-xs text-muted-foreground">
                Want to enter your local truck driver&apos;s exact quotation?{" "}
                <Link to="/reports" className="font-semibold text-primary underline">
                  Update Transport Rate Cards in Reports
                </Link>
                .
              </p>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
