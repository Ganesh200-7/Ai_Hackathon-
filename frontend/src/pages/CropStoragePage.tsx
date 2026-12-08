import React, { useEffect, useState } from "react";
import { AlertTriangle, ExternalLink, RefreshCw, Save, ShieldCheck } from "lucide-react";
import { api } from "@/services/api";
import type { CropProfile } from "@/types/api";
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
  InputField,
  LoadingState,
  SelectField,
} from "@/components/ui/primitives";

export function CropStoragePage() {
  const { t } = useLanguage();
  const [crops, setCrops] = useState<CropProfile[]>([]);
  const [selectedName, setSelectedName] = useState("Tomato");
  const [editStorageType, setEditStorageType] = useState("");
  const [editCost, setEditCost] = useState("");
  const [editLoss, setEditLoss] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saveMsg, setSaveMsg] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    api
      .getCrops()
      .then((res) => {
        if (!active) return;
        const list = res.crops || [];
        setCrops(list);
        if (list.length > 0 && !list.some((c) => c.crop_name === selectedName)) {
          setSelectedName(list[0].crop_name);
        }
      })
      .catch((e) => {
        if (active) setError(e.message || "Could not load crop storage profiles.");
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [reloadTick]);

  const current = crops.find((c) => c.crop_name === selectedName) || crops[0];

  useEffect(() => {
    if (current && current.storage_types.length > 0) {
      const st = current.storage_types[1] || current.storage_types[0];
      setEditStorageType(st.type);
      setEditCost(String(st.default_cost_per_quintal_per_day));
      setEditLoss(String(st.default_loss_pct_for_horizon));
      setSaveMsg(null);
    }
  }, [selectedName, crops.length]);

  const costNum = Number(editCost);
  const lossNum = Number(editLoss);
  const costErr = editCost === "" || Number.isNaN(costNum) || costNum < 0 ? "Cost cannot be negative." : "";
  const lossErr =
    editLoss === "" || Number.isNaN(lossNum) || lossNum < 0 || lossNum > 60
      ? "Enter spoilage % between 0 and 60."
      : "";

  async function handleSaveAssumption(e: React.FormEvent) {
    e.preventDefault();
    if (!current || costErr || lossErr) return;
    setSaving(true);
    setError(null);
    setSaveMsg(null);
    try {
      const res = await api.updateCropConfig({
        crop_name: current.crop_name,
        storage_type: editStorageType,
        default_cost_per_quintal_per_day: costNum,
        default_loss_pct_for_horizon: lossNum,
      });
      setCrops((prev) => prev.map((c) => (c.crop_name === res.crop.crop_name ? res.crop : c)));
      setSaveMsg(`Saved local storage quote for ${current.crop_name} (${editStorageType}).`);
    } catch (err: any) {
      setError(err.message || "Failed to save storage changes.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <div className="eyebrow mb-1">05 · Perishability &amp; Storage</div>
        <h1 className="font-display text-2xl sm:text-3xl font-bold text-foreground tracking-tight">
          {t.nav.cropStorage}
        </h1>
        <p className="text-sm text-muted-foreground mt-1 max-w-3xl">
          Understand how long each harvested crop can safely be stored, moisture safety rules, and edit your local
          godown or cold-storage charges. Fresh Green Chilli and Dry Chilli are kept strictly separate.
        </p>
      </div>

      {error && (
        <AlertBanner
          variant="danger"
          title="Could not load or update storage settings"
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
        <LoadingState message="Loading crop shelf-life and safe storage rules..." />
      ) : crops.length === 0 ? (
        <EmptyState
          icon="alert"
          title="No Crop Storage Profiles Loaded"
          description="Could not load crop storage profiles from the backend."
        />
      ) : (
        <>
          {/* Crop Selection Filter Chips */}
          <div className="flex flex-wrap gap-2">
            {crops.map((c) => (
              <button
                type="button"
                key={c.crop_name}
                onClick={() => setSelectedName(c.crop_name)}
                className={`min-h-[40px] px-4 py-2 rounded-lg text-xs sm:text-sm font-semibold border transition-all ${
                  c.crop_name === selectedName
                    ? "bg-primary text-primary-foreground border-primary shadow-[0_0_20px_-8px_var(--primary)]"
                    : "bg-card text-muted-foreground border-border hover:text-foreground hover:border-primary/40"
                }`}
              >
                {c.crop_name}
              </button>
            ))}
          </div>

          {current && (
            <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
              <div className="lg:col-span-2 space-y-5">
                <Card>
                  <CardHeader className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2">
                    <div>
                      <CardTitle className="text-xl">
                        {current.crop_name} — <span className="font-normal text-muted-foreground">{current.telugu_name}</span>
                      </CardTitle>
                      <p className="text-xs text-muted-foreground mt-1">{current.crop_category}</p>
                    </div>
                    <div className="flex flex-wrap gap-2">
                      <Badge variant={current.perishability === "HIGH" ? "danger" : "default"}>
                        Spoilage Risk: {current.perishability.replace(/_/g, " ")}
                      </Badge>
                      <Badge variant={current.verification_status.includes("VERIFIED") ? "success" : "warning"}>
                        {current.verification_status.replace(/_/g, " ")}
                      </Badge>
                    </div>
                  </CardHeader>
                  <CardContent className="space-y-4 text-sm">
                    <div>
                      <div className="eyebrow mb-1">Safe Shelf-Life Guidance</div>
                      <p className="text-foreground leading-relaxed">{current.shelf_life_guidance}</p>
                    </div>
                    <div>
                      <div className="eyebrow mb-1">Handling &amp; Quality Care</div>
                      <p className="text-muted-foreground leading-relaxed">{current.important_quality_conditions}</p>
                    </div>

                    {current.requires_moisture_check && (
                      <AlertBanner variant="warning" title="Moisture Safety Check Required Before Storage">
                        Only store when moisture is at or below <strong>{current.safe_moisture_pct}%</strong>. Unknown
                        moisture triggers <strong>CHECK MOISTURE</strong>; excess moisture triggers{" "}
                        <strong>DRY FIRST</strong>.
                      </AlertBanner>
                    )}

                    <div className="space-y-2">
                      {current.warnings.map((w, i) => (
                        <div
                          key={i}
                          className="flex items-start gap-2.5 text-xs sm:text-sm text-foreground tone-warning border rounded-lg px-3.5 py-2.5"
                        >
                          <AlertTriangle className="h-4 w-4 shrink-0 text-warning mt-0.5" />
                          <span>{w}</span>
                        </div>
                      ))}
                    </div>

                    <div className="pt-3 border-t border-border/70 text-xs text-muted-foreground space-y-1">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <ShieldCheck className="h-4 w-4 text-primary shrink-0" />
                        <span>Agricultural Reference: {current.source_name}</span>
                        {current.source_url && (
                          <a
                            href={current.source_url}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-0.5 font-semibold text-primary hover:underline"
                          >
                            Source Link <ExternalLink className="h-3 w-3" />
                          </a>
                        )}
                      </div>
                      <p>
                        <strong className="text-foreground">Cost Notice:</strong> {current.assumptions_note}
                      </p>
                    </div>
                  </CardContent>
                </Card>

                {/* Storage Options Grid */}
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  {current.storage_types.map((st) => (
                    <Card key={st.type} interactive>
                      <CardHeader className="pb-2 flex flex-row items-center justify-between gap-2">
                        <CardTitle className="text-sm">{st.type}</CardTitle>
                        <Badge variant={st.cost_is_assumed ? "warning" : "success"}>
                          {st.cost_is_assumed ? "Estimated Charge" : "Your Local Rate"}
                        </Badge>
                      </CardHeader>
                      <CardContent className="space-y-2 text-xs sm:text-sm text-muted-foreground tabular-nums">
                        <div className="flex justify-between">
                          <span>Max Safe Storage:</span>
                          <strong className="text-foreground">{st.max_holding_days} days</strong>
                        </div>
                        <div className="flex justify-between">
                          <span>Typical Spoilage Range:</span>
                          <strong className="text-foreground">
                            {st.expected_loss_pct_min}% – {st.expected_loss_pct_max}%
                          </strong>
                        </div>
                        <div className="flex justify-between">
                          <span>Planning Loss Used:</span>
                          <strong className="text-foreground">{st.default_loss_pct_for_horizon}%</strong>
                        </div>
                        <div className="flex justify-between">
                          <span>Daily Storage Charge:</span>
                          <strong className="text-primary">{formatINR(st.default_cost_per_quintal_per_day, 1)}/q/day</strong>
                        </div>
                        <p className="pt-2 border-t border-border/70 text-xs text-muted-foreground leading-relaxed">
                          {st.conditions}
                        </p>
                      </CardContent>
                    </Card>
                  ))}
                </div>
              </div>

              {/* Local Cost Configurator */}
              <Card className="h-fit">
                <CardHeader>
                  <CardTitle className="text-base">Enter Your Local Storage Charges</CardTitle>
                  <p className="text-xs text-muted-foreground mt-0.5">
                    Replace estimated godown/cold-room charges with your actual local rates for better advice.
                  </p>
                </CardHeader>
                <CardContent>
                  <form onSubmit={handleSaveAssumption} className="space-y-4">
                    <SelectField
                      id="storage-edit-type"
                      required
                      label="Storage Method"
                      value={editStorageType}
                      onChange={(val) => {
                        setEditStorageType(val);
                        const found = current.storage_types.find((s) => s.type === val);
                        if (found) {
                          setEditCost(String(found.default_cost_per_quintal_per_day));
                          setEditLoss(String(found.default_loss_pct_for_horizon));
                        }
                      }}
                      options={current.storage_types.map((s) => ({ value: s.type, label: s.type }))}
                    />

                    <InputField
                      id="storage-edit-cost"
                      required
                      label="Daily Charge (₹ per quintal per day)"
                      hint="Rent paid to local godown or cold storage per 100 kg daily."
                      type="number"
                      step="0.5"
                      min={0}
                      errorText={costErr}
                      value={editCost}
                      onChange={setEditCost}
                    />
                    <InputField
                      id="storage-edit-loss"
                      required
                      label="Expected Weight / Spoilage Loss (%)"
                      hint="Estimated shrink or spoilage during the holding period."
                      type="number"
                      step="0.5"
                      min={0}
                      max={60}
                      errorText={lossErr}
                      value={editLoss}
                      onChange={setEditLoss}
                    />
                    <Button type="submit" className="w-full" disabled={saving || Boolean(costErr) || Boolean(lossErr)}>
                      <Save className="h-4 w-4" />
                      {saving ? "Saving..." : t.common.saveChanges}
                    </Button>
                    {saveMsg && <AlertBanner variant="success">{saveMsg}</AlertBanner>}
                  </form>
                </CardContent>
              </Card>
            </div>
          )}
        </>
      )}
    </div>
  );
}
