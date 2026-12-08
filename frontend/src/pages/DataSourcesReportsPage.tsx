import React, { useEffect, useState } from "react";
import {
  Activity,
  Database,
  FileSpreadsheet,
  RefreshCw,
  Truck,
  Upload,
} from "lucide-react";
import { api } from "@/services/api";
import type { DataSourceStatus, TransportRateCard } from "@/types/api";
import { formatINR } from "@/lib/utils";
import { useLanguage } from "@/context/LanguageContext";
import {
  AlertBanner,
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  EmptyState,
  LoadingState,
} from "@/components/ui/primitives";

export function DataSourcesReportsPage() {
  const { t } = useLanguage();
  const [sources, setSources] = useState<DataSourceStatus[]>([]);
  const [summary, setSummary] = useState<any>(null);
  const [rateCards, setRateCards] = useState<TransportRateCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);
  const [updating, setUpdating] = useState(false);
  const [backtesting, setBacktesting] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [savingQuote, setSavingQuote] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [editingCard, setEditingCard] = useState<TransportRateCard | null>(null);
  const [evalCropFilter, setEvalCropFilter] = useState("");

  async function loadAll(refreshChecks = false) {
    try {
      const [ds, rep, tr] = await Promise.all([
        api.getDataSourceStatus(refreshChecks),
        api.getReportsSummary(),
        api.getTransportRates(),
      ]);
      setSources(ds.sources || []);
      setSummary(rep);
      setRateCards(tr.rate_cards || []);
      setError(null);
    } catch (e: any) {
      setError(e.message || "Failed to load data reports.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAll(false);
  }, []);

  async function handleTestConnections() {
    setChecking(true);
    setError(null);
    setMessage(null);
    await loadAll(true);
    setChecking(false);
    setMessage("Live connection checks completed for CEDA, data.gov.in, and NASA POWER.");
  }

  async function handleTriggerUpdate(retrain: boolean) {
    setUpdating(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.triggerUpdate(retrain);
      await loadAll(false);
      setMessage(
        `Refresh completed: ${res.data_quality?.actual_observations ?? 0} verified/cleaned observations processed, data quality score ${res.data_quality?.data_quality_score ?? "—"}%.`
      );
    } catch (e: any) {
      setError(e.message || "Update pipeline failed.");
    } finally {
      setUpdating(false);
    }
  }

  async function handleRunBacktest() {
    setBacktesting(true);
    setError(null);
    try {
      await api.runEconomicBacktest("Kurnool", 25);
      await loadAll(false);
      setMessage("Economic backtest and ±30% cost sensitivity analysis refreshed.");
    } catch (e: any) {
      setError(e.message || "Could not re-run economic backtest.");
    } finally {
      setBacktesting(false);
    }
  }

  async function handleFileUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    setMessage(null);
    try {
      const res = await api.uploadDataset(file);
      await loadAll(false);
      setMessage(`Uploaded '${res.filename}' (${res.rows_valid} valid rows) and updated forecasts.`);
    } catch (err: any) {
      setError(err.message || "Dataset import failed. Make sure required columns exist.");
    } finally {
      setUploading(false);
      e.target.value = "";
    }
  }

  async function handleSaveRateCard(e: React.FormEvent) {
    e.preventDefault();
    if (!editingCard) return;
    if (
      editingCard.distance_km <= 0 ||
      editingCard.per_km_cost < 0 ||
      editingCard.loading_cost_per_quintal < 0 ||
      editingCard.transit_loss_pct < 0
    ) {
      setError("Please enter valid positive distance and non-negative transport/loss values.");
      return;
    }
    setSavingQuote(true);
    setError(null);
    try {
      await api.updateTransportRate({
        ...editingCard,
        is_simulated: false,
        quotation_source: "USER_TRANSPORTER_QUOTATION",
      });
      setEditingCard(null);
      await loadAll(false);
      setMessage(`Saved transport quote for ${editingCard.origin_mandi} → ${editingCard.destination_mandi}.`);
    } catch (err: any) {
      setError(err.message || "Failed to save transport rate quote.");
    } finally {
      setSavingQuote(false);
    }
  }

  const statusBadge = (status: string) => {
    if (status === "CONNECTED") return <Badge variant="success">CONNECTED</Badge>;
    if (status === "RATE_LIMITED") return <Badge variant="warning">RATE LIMITED</Badge>;
    if (status === "FALLBACK MODE" || status === "UNAVAILABLE") return <Badge variant="warning">{status}</Badge>;
    if (status === "NOT CONFIGURED") return <Badge variant="neutral">NOT CONFIGURED</Badge>;
    return <Badge variant="danger">{status}</Badge>;
  };

  const dq = summary?.data_quality;
  const bt = summary?.economic_backtest;
  const evalRows = summary?.model_evaluation || [];
  const filteredEvalRows = evalCropFilter
    ? evalRows.filter((r: any) => String(r.crop || "").toLowerCase() === evalCropFilter.toLowerCase())
    : evalRows;
  const uniqueEvalCrops = Array.from(new Set(evalRows.map((r: any) => r.crop))).sort() as string[];

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
        <div>
          <div className="eyebrow mb-1">07 · System &amp; Auditability</div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
            Data Sources, Quality &amp; Evaluation Reports
          </h1>
          <p className="text-sm text-muted-foreground mt-1 max-w-3xl">
            Check live API connections, upload your own market CSV/XLSX data, customize local transporter quotes, and
            inspect historical accuracy &amp; profit backtests.
          </p>
        </div>
        <div className="flex flex-wrap gap-2.5 shrink-0">
          <Button variant="outline" onClick={handleTestConnections} disabled={checking}>
            <Activity className="h-4 w-4" /> {checking ? "Checking APIs..." : "Test Live APIs"}
          </Button>
          <Button variant="primary" onClick={() => handleTriggerUpdate(true)} disabled={updating}>
            <RefreshCw className={`h-4 w-4 ${updating ? "animate-spin" : ""}`} />
            {updating ? "Refreshing Pipeline..." : "Run One-Command Refresh"}
          </Button>
        </div>
      </div>

      {message && <AlertBanner variant="success">{message}</AlertBanner>}
      {error && (
        <AlertBanner
          variant="danger"
          title="Operation Error"
          action={
            <Button variant="outline" size="sm" onClick={() => loadAll(false)}>
              {t.common.tryAgain}
            </Button>
          }
        >
          {error}
        </AlertBanner>
      )}

      {loading ? (
        <LoadingState message="Loading API connection status, data quality audit, and model evaluation reports..." />
      ) : (
        <>
          {/* External API & Source Status Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-4 gap-4">
            {sources.map((src) => (
              <Card key={src.source_key} interactive>
                <CardHeader className="pb-2 flex flex-row items-start justify-between gap-2">
                  <div>
                    <CardTitle className="text-sm">{src.source_name}</CardTitle>
                    <p className="text-[11px] text-muted-foreground mt-0.5">{src.dataset_category}</p>
                  </div>
                  {statusBadge(src.status)}
                </CardHeader>
                <CardContent className="space-y-1.5 text-xs text-muted-foreground">
                  <div className="flex justify-between">
                    <span>Records Retrieved:</span>
                    <strong className="font-mono tabular-nums text-foreground">{src.record_count}</strong>
                  </div>
                  <div className="flex justify-between">
                    <span>Latest Obs. Date:</span>
                    <strong className="font-mono text-foreground">{src.latest_observation_date || "—"}</strong>
                  </div>
                  <div className="flex justify-between">
                    <span>Last Checked:</span>
                    <span className="font-mono">
                      {src.last_checked ? src.last_checked.slice(0, 16).replace("T", " ") : "—"}
                    </span>
                  </div>
                  {src.error_message && (
                    <p className="pt-2 text-[11px] text-warning tone-warning rounded-lg p-2 border leading-relaxed">
                      {src.error_message}
                    </p>
                  )}
                </CardContent>
              </Card>
            ))}
          </div>

          {/* Data Quality + CSV/XLSX Upload */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <Card className="lg:col-span-2">
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <Database className="h-4 w-4 text-primary" /> Data Quality Report
                </CardTitle>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Missing dates are tracked separately from market closures, and unusual price spikes are flagged without
                  altering raw records.
                </p>
              </CardHeader>
              <CardContent className="grid grid-cols-2 sm:grid-cols-3 gap-4 text-sm tabular-nums">
                <div className="rounded-lg bg-muted/70 border border-border/70 p-3.5">
                  <div className="text-xs text-muted-foreground">Overall Quality Score</div>
                  <div className="font-display text-2xl font-bold text-primary mt-0.5">
                    {dq?.data_quality_score ?? "—"}%
                  </div>
                </div>
                <div className="rounded-lg bg-muted/70 border border-border/70 p-3.5">
                  <div className="text-xs text-muted-foreground">Actual Reported Days</div>
                  <div className="font-display text-2xl font-bold text-foreground mt-0.5">
                    {dq?.actual_observations ?? 0}
                  </div>
                </div>
                <div className="rounded-lg bg-muted/70 border border-border/70 p-3.5">
                  <div className="text-xs text-muted-foreground">Missing Calendar Days</div>
                  <div className="font-display text-2xl font-bold text-foreground mt-0.5">
                    {dq?.missing_record_pct ?? 0}%
                  </div>
                </div>
                <div className="rounded-lg bg-muted/70 border border-border/70 p-3.5">
                  <div className="text-xs text-muted-foreground">Unusual Price Spikes Flagged</div>
                  <div className="font-display text-xl font-bold text-foreground mt-0.5">{dq?.outliers_flagged ?? 0}</div>
                </div>
                <div className="rounded-lg bg-muted/70 border border-border/70 p-3.5">
                  <div className="text-xs text-muted-foreground">Duplicate Rows Cleaned</div>
                  <div className="font-display text-xl font-bold text-foreground mt-0.5">{dq?.duplicates_removed ?? 0}</div>
                </div>
                <div className="rounded-lg bg-muted/70 border border-border/70 p-3.5">
                  <div className="text-xs text-muted-foreground">Date Span</div>
                  <div className="font-mono text-xs sm:text-sm font-semibold text-foreground mt-1">
                    {dq?.date_coverage?.start} → {dq?.date_coverage?.end}
                  </div>
                </div>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="flex items-center gap-2">
                  <FileSpreadsheet className="h-4 w-4 text-primary" /> Import Market Dataset (.CSV / .XLSX)
                </CardTitle>
              </CardHeader>
              <CardContent className="space-y-3 text-xs text-muted-foreground">
                <p className="leading-relaxed">
                  Upload AGMARKNET downloads or local sheets with columns:{" "}
                  <code className="font-mono text-foreground">
                    state, district, market, commodity, arrival_date, min_price, max_price, modal_price
                  </code>
                  .
                </p>
                <label className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-border bg-muted/40 p-6 cursor-pointer hover:border-primary transition-colors min-h-[120px]">
                  <Upload className="h-6 w-6 text-primary mb-2" />
                  <span className="font-semibold text-sm text-foreground">
                    {uploading ? "Checking & Importing File..." : "Choose .CSV or .XLSX File"}
                  </span>
                  <input
                    type="file"
                    accept=".csv,.xlsx,.xls"
                    className="hidden"
                    onChange={handleFileUpload}
                    disabled={uploading}
                  />
                </label>
              </CardContent>
            </Card>
          </div>

          {/* Economic Backtest */}
          <Card>
            <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
              <div>
                <CardTitle>Historical Strategy Backtest &amp; ±30% Cost Sensitivity</CardTitle>
                <p className="text-xs text-muted-foreground mt-0.5">
                  {bt?.source_disclosure} Simulated gain in past data is not proof of guaranteed higher income.
                </p>
              </div>
              <Button variant="outline" size="sm" onClick={handleRunBacktest} disabled={backtesting}>
                {backtesting ? "Running Backtest..." : "Re-run Economic Backtest"}
              </Button>
            </CardHeader>
            <CardContent>
              {bt?.baseline_assumptions ? (
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs sm:text-sm tabular-nums">
                  <div className="rounded-lg border border-border bg-muted/40 p-4 space-y-2">
                    <div className="font-display font-semibold text-foreground">
                      Strategy Comparison ({bt.baseline_assumptions.quantity_quintals ?? 25}q Lot)
                    </div>
                    <div className="flex justify-between text-muted-foreground">
                      <span>A. Sell Origin Mandi Today:</span>
                      <strong className="text-foreground">{formatINR(bt.baseline_assumptions.mean_a_net)}/q</strong>
                    </div>
                    <div className="flex justify-between text-muted-foreground">
                      <span>B. Best Nearby Mandi Today:</span>
                      <strong className="text-foreground">{formatINR(bt.baseline_assumptions.mean_b_net)}/q</strong>
                    </div>
                    <div className="flex justify-between text-primary font-bold">
                      <span>C. Mandi Mitra Advice:</span>
                      <strong>{formatINR(bt.baseline_assumptions.mean_c_net)}/q</strong>
                    </div>
                    <div className="flex justify-between pt-2 border-t border-border/70 text-xs text-muted-foreground">
                      <span>Avg Gain vs Origin (A):</span>
                      <strong className="text-foreground">
                        {formatINR(bt.baseline_assumptions.mean_gain_c_vs_a)}/q (
                        {formatINR(bt.baseline_assumptions.mean_lot_gain_c_vs_a)})
                      </strong>
                    </div>
                  </div>

                  <div className="rounded-lg border border-border bg-muted/40 p-4 space-y-2">
                    <div className="font-display font-semibold text-foreground">
                      Outcome Reliability ({bt.baseline_assumptions.cases} Dates)
                    </div>
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>Median Gain vs A / vs B:</span>
                      <strong className="text-foreground">
                        {formatINR(bt.baseline_assumptions.median_gain_c_vs_a)} /{" "}
                        {formatINR(bt.baseline_assumptions.median_gain_c_vs_b)}/q
                      </strong>
                    </div>
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>10th-Percentile Floor (P10):</span>
                      <strong className="text-foreground">{formatINR(bt.baseline_assumptions.p10_c_net)}/q</strong>
                    </div>
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>Better / Worse Than A:</span>
                      <strong className="text-foreground">
                        {bt.baseline_assumptions.cases_c_better_than_a ?? 0} /{" "}
                        {bt.baseline_assumptions.cases_c_worse_than_a ?? 0}
                      </strong>
                    </div>
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>Better / Worse Than B:</span>
                      <strong className="text-foreground">
                        {bt.baseline_assumptions.cases_c_better_than_b} /{" "}
                        <span className="text-destructive">{bt.baseline_assumptions.cases_c_worse_than_b}</span>
                      </strong>
                    </div>
                  </div>

                  <div className="rounded-lg border border-border bg-muted/40 p-4 space-y-2">
                    <div className="font-display font-semibold text-foreground">Transport &amp; Spoilage Sensitivity</div>
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>-30% Costs Avg C Net:</span>
                      <strong className="text-foreground">{formatINR(bt.sensitivity_minus_30_pct?.mean_c_net)}/q</strong>
                    </div>
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>-30% Gain vs Origin (A):</span>
                      <strong className="text-foreground">{formatINR(bt.sensitivity_minus_30_pct?.mean_gain_c_vs_a)}/q</strong>
                    </div>
                    <div className="flex justify-between pt-2 border-t border-border/70 text-xs text-muted-foreground">
                      <span>+30% Costs Avg C Net:</span>
                      <strong className="text-foreground">{formatINR(bt.sensitivity_plus_30_pct?.mean_c_net)}/q</strong>
                    </div>
                    <div className="flex justify-between text-xs text-muted-foreground">
                      <span>+30% Gain vs Origin (A):</span>
                      <strong className="text-foreground">{formatINR(bt.sensitivity_plus_30_pct?.mean_gain_c_vs_a)}/q</strong>
                    </div>
                  </div>
                </div>
              ) : (
                <EmptyState
                  title="Economic Backtest Not Generated Yet"
                  description='Click "Re-run Economic Backtest" to compare strategy returns across historical dates.'
                />
              )}
            </CardContent>
          </Card>

          {/* Editable Transport Rate Cards */}
          <Card>
            <CardHeader>
              <CardTitle className="flex items-center gap-2">
                <Truck className="h-4 w-4 text-primary" /> Transport Cost Quotes (Editable)
              </CardTitle>
              <p className="text-xs text-muted-foreground mt-0.5">
                Estimated routes are marked clearly. Press Edit on any route to save real local vehicle hire rates.
              </p>
            </CardHeader>
            <CardContent className="space-y-4">
              {editingCard && (
                <form
                  onSubmit={handleSaveRateCard}
                  className="rounded-xl border border-primary tone-primary p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3 text-xs"
                >
                  <div className="col-span-full font-display font-semibold text-sm text-primary">
                    Updating Route: {editingCard.origin_mandi} → {editingCard.destination_mandi}
                  </div>
                  <label className="space-y-1">
                    <span className="font-semibold text-muted-foreground">Distance (km)</span>
                    <input
                      type="number"
                      min={1}
                      step="0.5"
                      className="w-full min-h-[38px] rounded-lg border border-border px-3 bg-input text-foreground text-sm"
                      value={editingCard.distance_km}
                      onChange={(e) =>
                        setEditingCard({ ...editingCard, distance_km: Number(e.target.value), distance_is_estimated: false })
                      }
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-semibold text-muted-foreground">Truck Hire (₹/km)</span>
                    <input
                      type="number"
                      min={0}
                      step="1"
                      className="w-full min-h-[38px] rounded-lg border border-border px-3 bg-input text-foreground text-sm"
                      value={editingCard.per_km_cost}
                      onChange={(e) => setEditingCard({ ...editingCard, per_km_cost: Number(e.target.value) })}
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-semibold text-muted-foreground">Loading Cost (₹/q)</span>
                    <input
                      type="number"
                      min={0}
                      step="1"
                      className="w-full min-h-[38px] rounded-lg border border-border px-3 bg-input text-foreground text-sm"
                      value={editingCard.loading_cost_per_quintal}
                      onChange={(e) =>
                        setEditingCard({ ...editingCard, loading_cost_per_quintal: Number(e.target.value) })
                      }
                    />
                  </label>
                  <label className="space-y-1">
                    <span className="font-semibold text-muted-foreground">Transit Loss (%)</span>
                    <input
                      type="number"
                      min={0}
                      max={30}
                      step="0.1"
                      className="w-full min-h-[38px] rounded-lg border border-border px-3 bg-input text-foreground text-sm"
                      value={editingCard.transit_loss_pct}
                      onChange={(e) => setEditingCard({ ...editingCard, transit_loss_pct: Number(e.target.value) })}
                    />
                  </label>
                  <div className="flex items-end gap-2">
                    <Button type="submit" size="sm" disabled={savingQuote}>
                      {savingQuote ? "Saving..." : t.common.saveChanges}
                    </Button>
                    <Button type="button" variant="outline" size="sm" onClick={() => setEditingCard(null)}>
                      {t.common.cancel}
                    </Button>
                  </div>
                </form>
              )}

              <div className="overflow-x-auto scroll-x-smooth">
                <table className="w-full min-w-[680px] text-xs text-left">
                  <thead>
                    <tr className="border-b border-border text-muted-foreground uppercase tracking-wider">
                      <th className="py-2.5 pr-3">Route</th>
                      <th className="py-2.5 px-2">Vehicle</th>
                      <th className="py-2.5 px-2 text-right">Distance</th>
                      <th className="py-2.5 px-2 text-right">Rate (₹/km)</th>
                      <th className="py-2.5 px-2 text-right">Load+Unload</th>
                      <th className="py-2.5 px-2 text-right">Transit Loss</th>
                      <th className="py-2.5 px-2">Source</th>
                      <th className="py-2.5 pl-2 text-right">Edit</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border/60 tabular-nums">
                    {rateCards.map((c) => (
                      <tr key={`${c.origin_mandi}-${c.destination_mandi}`} className="hover:bg-muted/40 transition-colors">
                        <td className="py-2.5 pr-3 font-semibold text-foreground">
                          {c.origin_mandi} → {c.destination_mandi}
                        </td>
                        <td className="py-2.5 px-2 text-muted-foreground">{c.vehicle_type}</td>
                        <td className="py-2.5 px-2 text-right text-muted-foreground">
                          {c.distance_km} km {c.distance_is_estimated ? "(est)" : ""}
                        </td>
                        <td className="py-2.5 px-2 text-right text-foreground">{formatINR(c.per_km_cost)}</td>
                        <td className="py-2.5 px-2 text-right text-muted-foreground">
                          {formatINR(c.loading_cost_per_quintal + c.unloading_cost_per_quintal)}/q
                        </td>
                        <td className="py-2.5 px-2 text-right text-muted-foreground">{c.transit_loss_pct}%</td>
                        <td className="py-2.5 px-2">
                          <Badge variant={c.is_simulated ? "warning" : "success"}>
                            {c.is_simulated ? "ESTIMATED" : "VERIFIED QUOTE"}
                          </Badge>
                        </td>
                        <td className="py-2.5 pl-2 text-right">
                          <Button variant="ghost" size="sm" onClick={() => setEditingCard(c)}>
                            Edit
                          </Button>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </CardContent>
          </Card>

          {/* Model Evaluation Table */}
          <Card>
            <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
              <div>
                <CardTitle>Forecast Accuracy Summary (Out-of-Sample vs. Seasonal Baseline)</CardTitle>
                <p className="text-xs text-muted-foreground mt-0.5">
                  Direction accuracy uses ±2.5% UP/DOWN/STABLE movement. Baselines stay selected whenever ML does not
                  improve validation error.
                </p>
              </div>
              {uniqueEvalCrops.length > 0 && (
                <select
                  aria-label="Filter model evaluation by crop"
                  value={evalCropFilter}
                  onChange={(e) => setEvalCropFilter(e.target.value)}
                  className="min-h-[38px] rounded-lg border border-border bg-input px-3 text-xs font-semibold text-foreground"
                >
                  <option value="" className="bg-popover text-popover-foreground">
                    All Crops ({evalRows.length} rows)
                  </option>
                  {uniqueEvalCrops.map((c) => (
                    <option key={c} value={c} className="bg-popover text-popover-foreground">
                      {c}
                    </option>
                  ))}
                </select>
              )}
            </CardHeader>
            <CardContent className="overflow-x-auto max-h-96 scroll-x-smooth">
              <table className="w-full min-w-[660px] text-xs text-left">
                <thead>
                  <tr className="border-b border-border text-muted-foreground uppercase tracking-wider">
                    <th className="py-2.5 pr-3">Crop</th>
                    <th className="py-2.5 px-2">Mandi</th>
                    <th className="py-2.5 px-2 text-right">Horizon</th>
                    <th className="py-2.5 px-2">Selected Model</th>
                    <th className="py-2.5 px-2 text-right">Avg Error (MAPE)</th>
                    <th className="py-2.5 px-2 text-right">Trend Match %</th>
                    <th className="py-2.5 px-2 text-right">Baseline MAPE</th>
                    <th className="py-2.5 pl-2 text-right">Improvement</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border/60 tabular-nums">
                  {filteredEvalRows.slice(0, 60).map((r: any, i: number) => {
                    const snImp = r.improvement_vs_seasonal_naive_pct ?? r.baseline_improvement_pct ?? 0;
                    return (
                      <tr key={i} className="hover:bg-muted/40 transition-colors">
                        <td className="py-2 pr-3 font-semibold text-foreground">{r.crop}</td>
                        <td className="py-2 px-2 text-muted-foreground">{r.market}</td>
                        <td className="py-2 px-2 text-right font-mono text-muted-foreground">{r.horizon_days}d</td>
                        <td className="py-2 px-2 font-mono text-foreground">
                          {r.selected_model}{" "}
                          {!r.beats_baseline && <Badge variant="neutral">Baseline</Badge>}
                        </td>
                        <td className="py-2 px-2 text-right">{r.mape ?? r.smape}%</td>
                        <td className="py-2 px-2 text-right">{r.direction_accuracy}%</td>
                        <td className="py-2 px-2 text-right text-muted-foreground">{r.seasonal_naive_mape ?? "—"}%</td>
                        <td className="py-2 pl-2 text-right">
                          <Badge variant={snImp >= 0 ? "success" : "warning"}>
                            {snImp >= 0 ? "+" : ""}
                            {snImp}%
                          </Badge>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
