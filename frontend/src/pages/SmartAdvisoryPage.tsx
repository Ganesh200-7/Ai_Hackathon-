import React, { useEffect, useState } from "react";
import {
  Check,
  CheckCircle2,
  Copy,
  MessageSquare,
  ShieldAlert,
  Sparkles,
  Truck,
  Warehouse,
} from "lucide-react";
import { api } from "@/services/api";
import type { AdvisoryRequestPayload, AdvisoryResponse, CropProfile } from "@/types/api";
import { formatINR } from "@/lib/utils";
import { useLanguage } from "@/context/LanguageContext";
import { formatActionHeading } from "@/i18n/translations";
import { useMarketSelection } from "@/hooks/useMarketSelection";
import {
  AlertBanner,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  ConfidenceBadge,
  FreshnessBadge,
  InputField,
  LoadingState,
  SelectField,
  SourceBadge,
} from "@/components/ui/primitives";

const DEFAULT_FORM: AdvisoryRequestPayload = {
  crop: "Tomato",
  variety: "",
  current_mandi: "Kurnool",
  quantity_quintals: 25,
  buyer_offer_per_quintal: null,
  selling_deadline_days: null,
  urgency_level: "moderate",
  storage_available: false,
  storage_type: "",
  storage_cost_per_quintal_per_day: null,
  storage_loss_pct_override: null,
  groundnut_moisture_status: "unknown",
  groundnut_moisture_pct: null,
  preferred_mandis: [],
  allow_partial_sell: true,
};

export function SmartAdvisoryPage() {
  const { lang, t } = useLanguage();
  const { filters, stateName, setStateName, stateMarkets } = useMarketSelection("Tomato", "Kurnool", "Andhra Pradesh");

  const [crops, setCrops] = useState<CropProfile[]>([]);
  const [form, setForm] = useState<AdvisoryRequestPayload>(DEFAULT_FORM);
  const [result, setResult] = useState<AdvisoryResponse | null>(null);
  const [smsLang, setSmsLang] = useState<"telugu" | "english">("telugu");
  const [copied, setCopied] = useState(false);
  const [copyError, setCopyError] = useState(false);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .getCrops()
      .then((c) => setCrops(c.crops || []))
      .catch((e) => setError(e.message));
    handleRunAdvisory(DEFAULT_FORM);
  }, []);

  const currentCropProfile = crops.find((c) => c.crop_name === form.crop);
  const storageOptions = currentCropProfile?.storage_types || [];
  const validCropsForSelectedMandi = filters?.market_commodities?.[form.current_mandi];
  const pairWarning =
    validCropsForSelectedMandi && validCropsForSelectedMandi.length > 0 && !validCropsForSelectedMandi.includes(form.crop);

  const qtyInvalid = !form.quantity_quintals || form.quantity_quintals <= 0;

  async function handleRunAdvisory(payloadToRun: AdvisoryRequestPayload) {
    if (!payloadToRun.quantity_quintals || payloadToRun.quantity_quintals <= 0) {
      setError("Quantity must be greater than 0 quintals.");
      return;
    }
    setLoading(true);
    setError(null);
    try {
      const res = await api.runAdvisory(payloadToRun);
      setResult(res);
    } catch (e: any) {
      setError(e.message || "Failed to generate selling advice.");
    } finally {
      setLoading(false);
    }
  }

  function applyDemoScenario(scenario: "tomato" | "onion" | "groundnut") {
    let next: AdvisoryRequestPayload;
    if (scenario === "tomato") {
      next = {
        ...DEFAULT_FORM,
        crop: "Tomato",
        current_mandi: "Kurnool",
        quantity_quintals: 25,
        urgency_level: "moderate",
        storage_available: false,
        storage_type: "",
        allow_partial_sell: false,
      };
    } else if (scenario === "onion") {
      next = {
        ...DEFAULT_FORM,
        crop: "Onion",
        current_mandi: "Kurnool",
        quantity_quintals: 40,
        urgency_level: "flexible",
        storage_available: true,
        storage_type: "Basic Ventilated Structure",
        allow_partial_sell: true,
      };
    } else {
      next = {
        ...DEFAULT_FORM,
        crop: "Groundnut",
        current_mandi: "Kurnool",
        quantity_quintals: 30,
        urgency_level: "flexible",
        storage_available: true,
        storage_type: "Dry Sack Godown (<=8% Moisture)",
        groundnut_moisture_status: "unknown",
        groundnut_moisture_pct: null,
      };
    }
    setStateName("Andhra Pradesh");
    setForm(next);
    handleRunAdvisory(next);
  }

  async function handleCopySms() {
    if (!result?.sms_summary) return;
    setCopyError(false);
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(result.sms_summary[smsLang]);
      } else {
        throw new Error("Clipboard unavailable");
      }
      setCopied(true);
      setTimeout(() => setCopied(false), 1800);
    } catch {
      setCopyError(true);
    }
  }

  const actionColor = (action: string) => {
    if (action === "WAIT") return "border-success tone-success text-foreground";
    if (action === "SELL AT ANOTHER MANDI") return "border-primary tone-primary text-foreground";
    if (action === "PARTIAL SELL") return "border-info tone-info text-foreground";
    if (action === "CHECK MOISTURE" || action === "DRY FIRST") return "border-warning tone-warning text-foreground";
    if (action.includes("INSUFFICIENT")) return "border-destructive tone-danger text-foreground";
    return "border-border surface-card text-foreground";
  };

  const plainActionSummary = (res: AdvisoryResponse) => {
    const a = res.recommended_action;
    if (a === "WAIT") {
      return `Hold safely for ${res.recommended_wait_days ?? 14} days — expected net profit beats selling today after storage cost and weight loss.`;
    }
    if (a === "SELL AT ANOTHER MANDI") {
      return `Take your crop to ${res.best_alternative_mandi?.market || "another nearby mandi"} today — it pays better even after truck hire and transit losses.`;
    }
    if (a === "PARTIAL SELL") {
      return "Sell half your crop now for guaranteed cash and store half safely to benefit if prices rise.";
    }
    if (a === "CHECK MOISTURE") {
      return "Test groundnut moisture before storing — storing damp pods above 8% moisture causes fungal spoilage.";
    }
    if (a === "DRY FIRST") {
      return "Dry your pods safely under clean shade/sun below 8% moisture before storing or bagging.";
    }
    if (a.includes("INSUFFICIENT")) {
      return "Not enough verified market records exist for this crop-mandi pair yet — verify local rates directly before selling.";
    }
    return `Sell today at ${res.current_mandi} — waiting or hauling farther adds costs without enough expected gain.`;
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-4">
        <div>
          <div className="eyebrow mb-1">04 · Decision Engine</div>
          <h1 className="font-display text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
            {t.advisory.title}
          </h1>
          <p className="text-sm text-muted-foreground mt-1 max-w-3xl">{t.advisory.subtitle}</p>
        </div>

        {/* 3 Realistic Demonstration Scenarios */}
        <div className="flex flex-wrap items-center gap-2 shrink-0">
          <span className="text-xs font-semibold text-muted-foreground">Quick Examples:</span>
          <Button variant="outline" size="sm" onClick={() => applyDemoScenario("tomato")}>
            1. Tomato (No Storage)
          </Button>
          <Button variant="outline" size="sm" onClick={() => applyDemoScenario("onion")}>
            2. Onion (Stored)
          </Button>
          <Button variant="outline" size="sm" onClick={() => applyDemoScenario("groundnut")}>
            3. Groundnut (Moisture Check)
          </Button>
        </div>
      </div>

      {error && (
        <AlertBanner variant="danger" title="Please Check Your Input or Connection">
          {error}
        </AlertBanner>
      )}

      {pairWarning && (
        <AlertBanner variant="warning" title="Crop & Mandi Notice">
          <strong>{form.current_mandi}</strong> typically trades{" "}
          <strong>{validCropsForSelectedMandi?.join(", ")}</strong> in the loaded dataset. You can still check it or
          choose a traded crop/mandi.
        </AlertBanner>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
        {/* Farmer Input Form */}
        <Card className="xl:col-span-4">
          <CardHeader>
            <CardTitle>{t.advisory.formTitle}</CardTitle>
            <p className="text-xs text-muted-foreground mt-0.5">{t.advisory.formSubtitle}</p>
          </CardHeader>
          <CardContent>
            <form
              noValidate
              className="space-y-4"
              onSubmit={(e) => {
                e.preventDefault();
                handleRunAdvisory(form);
              }}
            >
              <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-1 gap-3.5">
                {filters?.states && filters.states.length > 1 && (
                  <SelectField
                    id="advisory-state"
                    label={t.common.state}
                    value={stateName}
                    onChange={(s) => {
                      setStateName(s);
                      const mList = filters.state_markets?.[s] || [];
                      if (mList.length > 0 && !mList.includes(form.current_mandi)) {
                        setForm((prev) => ({ ...prev, current_mandi: mList[0] }));
                      }
                    }}
                    options={filters.states.map((s) => ({ value: s, label: s }))}
                  />
                )}

                <SelectField
                  id="advisory-crop"
                  required
                  label={t.advisory.cropLabel}
                  value={form.crop}
                  onChange={(val) =>
                    setForm((prev) => ({
                      ...prev,
                      crop: val,
                      storage_type: "",
                      groundnut_moisture_status: val === "Groundnut" ? "unknown" : "dry_safe",
                    }))
                  }
                  options={(filters?.commodities || ["Tomato", "Onion", "Groundnut", "Potato", "Dry Chilli", "Paddy"]).map(
                    (c) => ({ value: c, label: c })
                  )}
                />

                <SelectField
                  id="advisory-mandi"
                  required
                  label={t.advisory.mandiLabel}
                  value={form.current_mandi}
                  onChange={(val) => setForm((prev) => ({ ...prev, current_mandi: val }))}
                  options={(stateMarkets.length ? stateMarkets : ["Kurnool", "Adoni", "Pune", "Nashik"]).map((m) => ({
                    value: m,
                    label: m,
                  }))}
                />

                <InputField
                  id="advisory-quantity"
                  required
                  label={t.advisory.quantityLabel}
                  hint="1 quintal = 100 kg (10 quintals = 1 tonne)"
                  type="number"
                  min={1}
                  max={5000}
                  step="0.5"
                  placeholder={t.advisory.quantityPlaceholder}
                  errorText={qtyInvalid ? "Quantity must be greater than 0 quintals." : ""}
                  value={form.quantity_quintals}
                  onChange={(val) => setForm((prev) => ({ ...prev, quantity_quintals: Number(val) }))}
                />

                <InputField
                  id="advisory-offer"
                  label={t.advisory.offerLabel}
                  hint={t.advisory.offerHelp}
                  type="number"
                  min={0}
                  placeholder="Optional (₹/quintal)"
                  value={form.buyer_offer_per_quintal ?? ""}
                  onChange={(val) =>
                    setForm((prev) => ({
                      ...prev,
                      buyer_offer_per_quintal: val === "" ? null : Number(val),
                    }))
                  }
                />

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <SelectField
                    id="advisory-urgency"
                    required
                    label={t.advisory.urgencyLabel}
                    value={form.urgency_level}
                    onChange={(val) => setForm((prev) => ({ ...prev, urgency_level: val as any }))}
                    options={[
                      { value: "immediate", label: "Need cash today (Immediate)" },
                      { value: "moderate", label: "Can wait up to 2 weeks" },
                      { value: "flexible", label: "Can hold 3–4+ weeks if profitable" },
                    ]}
                  />
                  <InputField
                    id="advisory-deadline"
                    label={t.advisory.deadlineLabel}
                    type="number"
                    min={0}
                    max={180}
                    placeholder="Optional"
                    value={form.selling_deadline_days ?? ""}
                    onChange={(val) =>
                      setForm((prev) => ({
                        ...prev,
                        selling_deadline_days: val === "" ? null : Number(val),
                      }))
                    }
                  />
                </div>
              </div>

              <div className="rounded-lg border border-border p-4 space-y-3 bg-muted/50">
                <label className="flex items-center justify-between gap-3 text-sm font-semibold text-foreground cursor-pointer min-h-[36px]">
                  <span>{t.advisory.storageToggle}</span>
                  <input
                    type="checkbox"
                    checked={form.storage_available}
                    onChange={(e) =>
                      setForm((prev) => ({
                        ...prev,
                        storage_available: e.target.checked,
                        storage_type:
                          e.target.checked && storageOptions.length > 1
                            ? storageOptions[1].type
                            : storageOptions[0]?.type || "",
                      }))
                    }
                    className="h-5 w-5 accent-primary rounded shrink-0"
                  />
                </label>

                {form.storage_available && (
                  <>
                    <SelectField
                      id="advisory-storage-type"
                      label={t.advisory.storageTypeLabel}
                      value={form.storage_type || (storageOptions[1]?.type || storageOptions[0]?.type || "")}
                      onChange={(val) => setForm((prev) => ({ ...prev, storage_type: val }))}
                      options={storageOptions.map((s) => ({
                        value: s.type,
                        label: `${s.type} (max ${s.max_holding_days} days)`,
                      }))}
                    />
                    <InputField
                      id="advisory-storage-cost"
                      label={t.advisory.storageCostLabel}
                      hint="Leave blank to use default crop storage assumptions."
                      type="number"
                      min={0}
                      step="0.5"
                      placeholder="Auto default"
                      value={form.storage_cost_per_quintal_per_day ?? ""}
                      onChange={(val) =>
                        setForm((prev) => ({
                          ...prev,
                          storage_cost_per_quintal_per_day: val === "" ? null : Number(val),
                        }))
                      }
                    />
                  </>
                )}
              </div>

              {form.crop === "Groundnut" && (
                <div className="rounded-lg border border-warning tone-warning p-4 space-y-3">
                  <SelectField
                    id="advisory-moisture-status"
                    required
                    label="Groundnut Pod Moisture Check (Safety Gate)"
                    hint="Mandatory before safe godown storage to prevent aflatoxin/spoilage."
                    value={form.groundnut_moisture_status}
                    onChange={(val) => setForm((prev) => ({ ...prev, groundnut_moisture_status: val as any }))}
                    options={[
                      { value: "unknown", label: "Not tested yet (Unknown)" },
                      { value: "dry_safe", label: "Tested & safely dried (<= 8%)" },
                      { value: "needs_drying", label: "Needs sun drying first" },
                      { value: "damp", label: "Freshly harvested / Damp" },
                    ]}
                  />
                  <InputField
                    id="advisory-moisture-pct"
                    label="Measured Moisture % (Optional)"
                    type="number"
                    min={0}
                    max={40}
                    step="0.5"
                    placeholder="Safe threshold is 8% or less"
                    value={form.groundnut_moisture_pct ?? ""}
                    onChange={(val) =>
                      setForm((prev) => ({
                        ...prev,
                        groundnut_moisture_pct: val === "" ? null : Number(val),
                      }))
                    }
                  />
                </div>
              )}

              <label className="flex items-center justify-between gap-3 rounded-lg border border-border bg-muted/40 px-3.5 py-2.5 text-xs sm:text-sm font-medium text-foreground cursor-pointer min-h-[44px]">
                <span>{t.advisory.partialToggle}</span>
                <input
                  type="checkbox"
                  checked={form.allow_partial_sell}
                  onChange={(e) => setForm((prev) => ({ ...prev, allow_partial_sell: e.target.checked }))}
                  className="h-5 w-5 accent-primary rounded shrink-0"
                />
              </label>

              <Button type="submit" size="lg" className="w-full" disabled={loading}>
                <Sparkles className="h-4 w-4" />
                {loading ? t.advisory.submittingBtn : t.advisory.submitBtn}
              </Button>
            </form>
          </CardContent>
        </Card>

        {/* Results Panel */}
        <div className="xl:col-span-8 space-y-5">
          {loading ? (
            <LoadingState message="Calculating net returns, transport, and safe storage rules..." />
          ) : result ? (
            <>
              {/* Hero Decision Card */}
              <div className={`rounded-xl border-2 p-5 sm:p-6 shadow-card space-y-4 ${actionColor(result.recommended_action)}`}>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <ConfidenceBadge level={result.confidence} />
                    <SourceBadge sourceType={result.data_freshness?.source_type} />
                    <FreshnessBadge latestDate={result.data_freshness?.latest_date} />
                  </div>
                  <span className="font-mono text-xs font-semibold text-muted-foreground">
                    {result.crop} · {result.quantity_quintals} {t.common.quintals} · {result.current_mandi}
                  </span>
                </div>

                <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
                  <div className="space-y-1.5">
                    <div className="eyebrow">{t.advisory.whatToDo}</div>
                    <h2 className="font-display text-3xl sm:text-4xl font-bold tracking-tight text-foreground">
                      {formatActionHeading(result.recommended_action, lang)}
                    </h2>
                    <p className="text-sm font-medium text-foreground/85 max-w-xl leading-relaxed">
                      {plainActionSummary(result)}
                    </p>
                  </div>

                  <div className="flex gap-6 tabular-nums bg-card/85 rounded-lg px-4 py-3 border border-border shrink-0">
                    <div>
                      <div className="text-xs font-medium text-muted-foreground">Net / Quintal</div>
                      <div className="font-display text-2xl font-bold text-primary">
                        {formatINR(result.recommended_net_per_quintal)}
                      </div>
                    </div>
                    <div>
                      <div className="text-xs font-medium text-muted-foreground">Total Lot Value</div>
                      <div className="font-display text-2xl font-bold text-foreground">
                        {formatINR(result.recommended_total_lot_net)}
                      </div>
                    </div>
                  </div>
                </div>

                <div className="rounded-lg bg-card/85 border border-border px-4 py-3 text-xs sm:text-sm text-foreground/90">
                  <strong className="text-foreground">Break-Even Price Needed to Wait:</strong> {result.break_even_explanation}
                </div>
              </div>

              {/* Financial Options Side-by-Side */}
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                <Card interactive>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Option 1: Sell Today ({result.current_mandi})</CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs tabular-nums">
                    {result.sell_now_option ? (
                      <>
                        <div className="font-display text-2xl font-bold text-foreground">
                          {formatINR(result.sell_now_option.net_per_quintal)}
                          <span className="text-xs font-sans font-normal text-muted-foreground">/q</span>
                        </div>
                        <div className="text-muted-foreground font-medium">
                          Total Lot: {formatINR(result.sell_now_option.total_lot_net)}
                        </div>
                        <div className="pt-2 border-t border-border/70 space-y-1 text-muted-foreground">
                          <div className="flex justify-between">
                            <span>{result.sell_now_option.used_buyer_offer ? "Your Buyer Offer:" : "Mandi Price:"}</span>
                            <span className="text-foreground">{formatINR(result.sell_now_option.price_used_for_calculation)}</span>
                          </div>
                          <div className="flex justify-between">
                            <span>Transport + Handling:</span>
                            <span>
                              -
                              {formatINR(
                                result.sell_now_option.transport_per_quintal + result.sell_now_option.handling_per_quintal
                              )}
                            </span>
                          </div>
                          <div className="flex justify-between">
                            <span>Mandi Fees:</span>
                            <span>-{formatINR(result.sell_now_option.selling_expenses_per_quintal)}</span>
                          </div>
                        </div>
                      </>
                    ) : (
                      <div className="text-muted-foreground">No recent rate at {result.current_mandi}.</div>
                    )}
                  </CardContent>
                </Card>

                <Card interactive>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm flex items-center gap-1.5">
                      <Truck className="h-4 w-4 text-primary" />
                      Option 2: {result.best_alternative_mandi?.market || "Other Nearby Mandi"}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs tabular-nums">
                    {result.best_alternative_mandi ? (
                      <>
                        <div className="font-display text-2xl font-bold text-primary">
                          {formatINR(result.best_alternative_mandi.net_per_quintal)}
                          <span className="text-xs font-sans font-normal text-muted-foreground">/q</span>
                        </div>
                        <div className="text-muted-foreground font-medium">
                          Total Lot: {formatINR(result.best_alternative_mandi.total_lot_net)} (
                          {result.best_alternative_mandi.distance_km} km est.)
                        </div>
                        <div className="pt-2 border-t border-border/70 space-y-1 text-muted-foreground">
                          <div className="flex justify-between">
                            <span>Mandi Price:</span>
                            <span className="text-foreground">{formatINR(result.best_alternative_mandi.reported_modal_price)}</span>
                          </div>
                          <div className="flex justify-between">
                            <span>Transport + Handling:</span>
                            <span>
                              -
                              {formatINR(
                                result.best_alternative_mandi.transport_per_quintal +
                                  result.best_alternative_mandi.handling_per_quintal
                              )}
                            </span>
                          </div>
                          <div className="flex justify-between">
                            <span>Transit Loss ({result.best_alternative_mandi.transit_loss_pct}%):</span>
                            <span>Fees -{formatINR(result.best_alternative_mandi.selling_expenses_per_quintal)}</span>
                          </div>
                        </div>
                      </>
                    ) : (
                      <div className="text-muted-foreground">No other mandi comparisons available.</div>
                    )}
                  </CardContent>
                </Card>

                <Card interactive>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm flex items-center gap-1.5">
                      <Warehouse className="h-4 w-4 text-warning" />
                      Option 3: Store &amp; Wait
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs tabular-nums">
                    {result.wait_options.length > 0 ? (
                      <>
                        <div className="font-display text-2xl font-bold text-foreground">
                          {formatINR(result.wait_options[0].net_p50_per_quintal)}
                          <span className="text-xs font-sans font-normal text-muted-foreground">
                            /q ({result.wait_options[0].horizon_days}d est.)
                          </span>
                        </div>
                        <div className="text-muted-foreground font-medium">
                          Total Lot: {formatINR(result.wait_options[0].total_lot_p50)}
                        </div>
                        <div className="pt-2 border-t border-border/70 space-y-1 text-muted-foreground">
                          <div className="flex justify-between">
                            <span>Expected Future Rate:</span>
                            <span className="text-foreground">{formatINR(result.wait_options[0].p50_price)}</span>
                          </div>
                          <div className="flex justify-between">
                            <span>Storage Charge:</span>
                            <span>-{formatINR(result.wait_options[0].storage_cost_per_quintal)}</span>
                          </div>
                          <div className="flex justify-between">
                            <span>Expected Storage Loss:</span>
                            <span>{result.wait_options[0].storage_loss_pct}%</span>
                          </div>
                          <div className="flex justify-between">
                            <span>Possible Net Range:</span>
                            <span className="text-foreground">
                              {formatINR(result.wait_options[0].net_p10_per_quintal)}–
                              {formatINR(result.wait_options[0].net_p90_per_quintal)}
                            </span>
                          </div>
                        </div>
                      </>
                    ) : (
                      <div className="text-muted-foreground leading-relaxed">
                        Waiting is not safe or feasible for your crop shelf-life, urgency, or storage choice (max safe hold:{" "}
                        {result.storage_selected?.max_holding_days ?? 0} days).
                      </div>
                    )}
                  </CardContent>
                </Card>
              </div>

              {/* Partial Sell Breakdown */}
              {result.partial_sell_option && (
                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">Option 4: Split Strategy (50% Sell Now / 50% Store)</CardTitle>
                  </CardHeader>
                  <CardContent className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs tabular-nums">
                    <div className="rounded-lg bg-muted/70 border border-border/70 p-3">
                      <div className="text-muted-foreground">Sell Today ({result.partial_sell_option.sell_now_quintals} q)</div>
                      <div className="font-display font-bold text-base text-foreground mt-1">
                        {formatINR(result.partial_sell_option.sell_now_lot_net)}
                      </div>
                      <div className="text-muted-foreground">
                        at {result.partial_sell_option.sell_now_market} (
                        {formatINR(result.partial_sell_option.sell_now_net_per_quintal)}/q)
                      </div>
                    </div>
                    <div className="rounded-lg bg-muted/70 border border-border/70 p-3">
                      <div className="text-muted-foreground">
                        Store ({result.partial_sell_option.hold_quintals} q · {result.partial_sell_option.hold_horizon_days}d)
                      </div>
                      <div className="font-display font-bold text-base text-foreground mt-1">
                        {formatINR(result.partial_sell_option.hold_lot_net)}
                      </div>
                      <div className="text-muted-foreground">
                        Est. {formatINR(result.partial_sell_option.hold_net_per_quintal)}/q after storage
                      </div>
                    </div>
                    <div className="rounded-lg tone-primary border p-3">
                      <div className="text-primary font-semibold">Combined Estimated Return</div>
                      <div className="font-display font-bold text-lg text-primary mt-1">
                        {formatINR(result.partial_sell_option.combined_total_lot_net)}
                      </div>
                      <div className="text-foreground/90">
                        Average {formatINR(result.partial_sell_option.combined_net_per_quintal)}/q
                      </div>
                    </div>
                  </CardContent>
                </Card>
              )}

              {/* Expected Difference Summary */}
              {result.option_differences && (
                <Card>
                  <CardHeader className="pb-2">
                    <CardTitle className="text-sm">{t.advisory.expectedBenefit}</CardTitle>
                  </CardHeader>
                  <CardContent className="grid grid-cols-1 sm:grid-cols-3 gap-3 text-xs tabular-nums">
                    <div className="rounded-lg bg-muted/70 border border-border/70 p-3">
                      <div className="text-muted-foreground">Difference vs. Local Sell Today</div>
                      <div className="font-bold text-sm mt-1 text-foreground">
                        {result.option_differences.vs_sell_now_per_quintal !== null
                          ? `${result.option_differences.vs_sell_now_per_quintal >= 0 ? "+" : ""}${formatINR(
                              result.option_differences.vs_sell_now_per_quintal
                            )}/q (${formatINR(result.option_differences.vs_sell_now_total_lot)} total)`
                          : "—"}
                      </div>
                    </div>
                    <div className="rounded-lg bg-muted/70 border border-border/70 p-3">
                      <div className="text-muted-foreground">
                        Difference vs. {result.best_alternative_mandi?.market || "Other Mandi"}
                      </div>
                      <div className="font-bold text-sm mt-1 text-foreground">
                        {result.option_differences.vs_best_alternative_per_quintal !== null
                          ? `${result.option_differences.vs_best_alternative_per_quintal >= 0 ? "+" : ""}${formatINR(
                              result.option_differences.vs_best_alternative_per_quintal
                            )}/q (${formatINR(result.option_differences.vs_best_alternative_total_lot)} total)`
                          : "—"}
                      </div>
                    </div>
                    <div className="rounded-lg bg-muted/70 border border-border/70 p-3">
                      <div className="text-muted-foreground">Difference vs. Waiting</div>
                      <div className="font-bold text-sm mt-1 text-foreground">
                        {result.option_differences.vs_best_wait_per_quintal !== null
                          ? `${result.option_differences.vs_best_wait_per_quintal >= 0 ? "+" : ""}${formatINR(
                              result.option_differences.vs_best_wait_per_quintal
                            )}/q (${formatINR(result.option_differences.vs_best_wait_total_lot)} total)`
                          : "Waiting unsafe / not feasible"}
                      </div>
                    </div>
                  </CardContent>
                </Card>
              )}

              {/* Main Reasons & Risks */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <Card>
                  <CardHeader>
                    <CardTitle className="text-sm flex items-center gap-2">
                      <CheckCircle2 className="h-4 w-4 text-success" /> {t.advisory.whyTitle}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2.5 text-xs sm:text-sm text-foreground/90">
                    {result.reasons.map((r, i) => (
                      <p key={i} className="leading-relaxed">
                        • {r}
                      </p>
                    ))}
                  </CardContent>
                </Card>
                <Card>
                  <CardHeader>
                    <CardTitle className="text-sm flex items-center gap-2">
                      <ShieldAlert className="h-4 w-4 text-warning" /> {t.advisory.risksTitle}
                    </CardTitle>
                  </CardHeader>
                  <CardContent className="space-y-2 text-xs sm:text-sm text-muted-foreground">
                    {result.risks.map((r, i) => (
                      <p key={i} className="leading-relaxed text-warning">
                        • {r}
                      </p>
                    ))}
                    {result.assumptions_used.map((a, i) => (
                      <p key={`a-${i}`} className="leading-relaxed text-xs text-muted-foreground">
                        ◦ {a}
                      </p>
                    ))}
                  </CardContent>
                </Card>
              </div>

              {/* Bilingual Telugu / English SMS Summary */}
              <Card>
                <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                  <CardTitle className="text-sm flex items-center gap-2">
                    <MessageSquare className="h-4 w-4 text-primary" /> {t.advisory.smsTitle}
                  </CardTitle>
                  <div className="flex flex-wrap items-center gap-2">
                    <div className="inline-flex rounded-lg border border-border p-0.5 bg-muted text-xs">
                      <button
                        type="button"
                        onClick={() => setSmsLang("telugu")}
                        className={`min-h-[34px] px-3 rounded-md font-semibold transition-all ${
                          smsLang === "telugu"
                            ? "bg-card text-primary shadow-sm border border-border/80"
                            : "text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        తెలుగు (Telugu)
                      </button>
                      <button
                        type="button"
                        onClick={() => setSmsLang("english")}
                        className={`min-h-[34px] px-3 rounded-md font-semibold transition-all ${
                          smsLang === "english"
                            ? "bg-card text-primary shadow-sm border border-border/80"
                            : "text-muted-foreground hover:text-foreground"
                        }`}
                      >
                        English
                      </button>
                    </div>
                    <Button variant="outline" size="sm" onClick={handleCopySms}>
                      {copied ? <Check className="h-3.5 w-3.5 text-success" /> : <Copy className="h-3.5 w-3.5" />}
                      {copied ? t.advisory.copiedBtn : t.advisory.copyBtn}
                    </Button>
                  </div>
                </CardHeader>
                <CardContent className="space-y-2">
                  <pre className="whitespace-pre-wrap rounded-lg border border-border bg-sidebar text-foreground p-4 text-sm leading-relaxed font-mono">
                    {result.sms_summary[smsLang]}
                  </pre>
                  {copyError && (
                    <p className="text-xs text-warning">
                      Automatic copy is blocked by this browser tab — select and copy the text box above manually.
                    </p>
                  )}
                </CardContent>
              </Card>
            </>
          ) : null}
        </div>
      </div>
    </div>
  );
}
