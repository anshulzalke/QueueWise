import { FormEvent, useEffect, useState } from "react";
import { Copy, Download, QrCode, Save } from "lucide-react";
import {
  fetchBusiness,
  fetchBusinessQrBlob,
  updateBusinessSettings,
  updateQueueStatus,
} from "../../api/business";
import { getApiErrorMessage } from "../../api/client";
import { Spinner } from "../../components/ui/Spinner";
import { useAuth } from "../../context/AuthContext";
import type { Business, FormConfig } from "../../types";

const FORM_PRESETS: Record<"salon" | "clinic", { title: string; subtitle: string; config: FormConfig }> = {
  salon: {
    title: "Salon (Minimal)",
    subtitle: "Service + Name only. No phone number or extra fields.",
    config: {
      service_label: "Service",
      show_phone: false,
      require_phone: false,
      extra_fields: [],
    },
  },
  clinic: {
    title: "Clinic / Hospital",
    subtitle: "Department + Name + optional Phone + optional Age.",
    config: {
      service_label: "Department",
      show_phone: true,
      require_phone: false,
      extra_fields: [{ key: "age", label: "Age", type: "number", required: false }],
    },
  },
};

export function SettingsPage() {
  const { user, refreshAuth } = useAuth();
  const isOwner = user?.role === "OWNER";

  const [business, setBusiness] = useState<Business | null>(null);
  const [name, setName] = useState("");
  const [gracePeriod, setGracePeriod] = useState(5);
  const [alertIntervals, setAlertIntervals] = useState("30, 15, 5");
  const [maxRejoin, setMaxRejoin] = useState(2);
  const [workingHours, setWorkingHours] = useState<Record<string, string>>({});
  const [formConfig, setFormConfig] = useState<FormConfig>(FORM_PRESETS.clinic.config);
  const [qrPreviewUrl, setQrPreviewUrl] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let objectUrl: string | null = null;
    const load = async () => {
      setLoading(true);
      try {
        const [data, qrBlob] = await Promise.all([
          fetchBusiness(),
          fetchBusinessQrBlob("png"),
        ]);
        setBusiness(data);
        setName(data.name);
        setGracePeriod(data.grace_period_minutes);
        setAlertIntervals(data.alert_intervals_json.join(", "));
        setMaxRejoin(data.max_rejoin_attempts);
        setWorkingHours(data.working_hours_json || {});
        if (data.form_config) {
          setFormConfig(data.form_config);
        }
        objectUrl = URL.createObjectURL(qrBlob);
        setQrPreviewUrl(objectUrl);
      } catch (err) {
        setError(getApiErrorMessage(err, "Failed to load settings"));
      } finally {
        setLoading(false);
      }
    };
    void load();
    return () => {
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, []);

  const handleSave = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSaving(true);
    try {
      const parsedIntervals = alertIntervals
        .split(",")
        .map((s) => Number(s.trim()))
        .filter((n) => !Number.isNaN(n) && n > 0);

      const updated = await updateBusinessSettings({
        name,
        grace_period_minutes: gracePeriod,
        alert_intervals_json: parsedIntervals,
        max_rejoin_attempts: maxRejoin,
        working_hours_json: workingHours,
        form_config: formConfig,
      });
      setBusiness(updated);
      setAlertIntervals(updated.alert_intervals_json.join(", "));
      await refreshAuth();
      setMessage("Settings saved successfully.");
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not update settings"));
    } finally {
      setSaving(false);
    }
  };

  const handleToggleQueueStatus = async (field: "is_paused" | "is_open") => {
    if (!business) return;
    setError(null);
    try {
      const updated = await updateQueueStatus({ [field]: !business[field] });
      setBusiness(updated);
      await refreshAuth();
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to update queue status"));
    }
  };

  const handleDownloadQr = async (fmt: "png" | "svg") => {
    if (!business) return;
    try {
      const blob = await fetchBusinessQrBlob(fmt);
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${business.slug}-queue-qr.${fmt}`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not download QR code"));
    }
  };

  const handleCopyJoinUrl = async () => {
    if (!business) return;
    const url = `${window.location.origin}/q/${business.slug}`;
    await navigator.clipboard.writeText(url);
    setCopied(true);
    window.setTimeout(() => setCopied(false), 2000);
  };

  const handleApplyPreset = async (presetKey: "salon" | "clinic") => {
    if (!isOwner) return;
    setError(null);
    setMessage(null);
    setSaving(true);
    const nextConfig = FORM_PRESETS[presetKey].config;
    try {
      const updated = await updateBusinessSettings({ form_config: nextConfig });
      setBusiness(updated);
      setFormConfig(updated.form_config);
      setMessage(`Applied "${FORM_PRESETS[presetKey].title}" join form preset.`);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not update form preset"));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <Spinner label="Loading business settings..." />;

  const days = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];
  const joinUrl = business ? `${window.location.origin}/q/${business.slug}` : "";

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold">Settings, QR Code &amp; Queue Policies</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Configure grace periods, dynamic return alert stages, rejoin limits, and shareable QR.
        </p>
      </div>

      {error && (
        <div className="rounded-lg bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-lg bg-emerald-50 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-900 px-4 py-3 text-sm text-emerald-700 dark:text-emerald-300">
          {message}
        </div>
      )}

      {business && (
        <div className="grid gap-6 lg:grid-cols-2">
          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
            <h2 className="text-lg font-bold">Operational Controls</h2>
            <div className="flex flex-wrap gap-3">
              <button
                type="button"
                onClick={() => handleToggleQueueStatus("is_open")}
                className={`px-4 py-2 rounded-lg text-sm font-semibold border transition ${
                  business.is_open
                    ? "border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300"
                    : "border-rose-300 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300"
                }`}
              >
                Registrations: {business.is_open ? "OPEN" : "CLOSED"}
              </button>
              <button
                type="button"
                onClick={() => handleToggleQueueStatus("is_paused")}
                className={`px-4 py-2 rounded-lg text-sm font-semibold border transition ${
                  business.is_paused
                    ? "border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300"
                    : "border-slate-300 bg-slate-50 text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                }`}
              >
                Queue State: {business.is_paused ? "PAUSED" : "ACTIVE"}
              </button>
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500 mb-1">Customer Join Link</p>
              <div className="flex items-center gap-2">
                <code className="flex-1 truncate rounded-lg bg-slate-100 dark:bg-slate-950 px-3 py-2 text-xs font-mono">
                  {joinUrl}
                </code>
                <button
                  type="button"
                  onClick={handleCopyJoinUrl}
                  className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                >
                  <Copy className="h-3.5 w-3.5" />
                  {copied ? "Copied" : "Copy"}
                </button>
              </div>
            </div>
          </section>

          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 flex flex-wrap items-center gap-6">
            {qrPreviewUrl ? (
              <img
                src={qrPreviewUrl}
                alt={`QR code for ${business.name}`}
                className="h-32 w-32 rounded-xl border border-slate-200 bg-white p-1.5"
              />
            ) : (
              <div className="h-32 w-32 rounded-xl border border-dashed border-slate-300 flex items-center justify-center">
                <QrCode className="h-8 w-8 text-slate-400" />
              </div>
            )}
            <div className="flex-1 min-w-[180px] space-y-3">
              <div>
                <h2 className="text-lg font-bold">Check-In QR Code</h2>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Print and place at reception so walk-in customers can scan and wait anywhere.
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  onClick={() => void handleDownloadQr("png")}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold"
                >
                  <Download className="h-3.5 w-3.5" /> Download PNG
                </button>
                <button
                  type="button"
                  onClick={() => void handleDownloadQr("svg")}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-semibold hover:bg-slate-50 dark:hover:bg-slate-800"
                >
                  <Download className="h-3.5 w-3.5" /> Download SVG
                </button>
              </div>
            </div>
          </section>
        </div>
      )}

      {business && (
        <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-lg font-bold">QR Join Form Preset</h2>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Choose what walk-in customers see when scanning your QR code at{" "}
                <code className="font-mono">/q/{business.slug}</code>.
              </p>
            </div>
            <span className="text-xs font-medium px-2.5 py-1 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300">
              Label: {formConfig.service_label} · Phone:{" "}
              {formConfig.show_phone
                ? formConfig.require_phone
                  ? "Required"
                  : "Optional"
                : "Hidden"}{" "}
              · Extra fields: {formConfig.extra_fields.length}
            </span>
          </div>

          <div className="grid gap-3 md:grid-cols-2">
            {(["salon", "clinic"] as const).map((key) => {
              const preset = FORM_PRESETS[key];
              const isSelected =
                formConfig.service_label === preset.config.service_label &&
                formConfig.show_phone === preset.config.show_phone &&
                formConfig.extra_fields.length === preset.config.extra_fields.length;
              return (
                <button
                  key={key}
                  type="button"
                  disabled={!isOwner || saving}
                  onClick={() => void handleApplyPreset(key)}
                  className={`text-left p-4 rounded-xl border transition disabled:opacity-60 ${
                    isSelected
                      ? "border-brand-600 bg-brand-50/70 dark:bg-brand-600/15 ring-1 ring-brand-600"
                      : "border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <p className="font-semibold text-sm">{preset.title}</p>
                    {isSelected && (
                      <span className="text-[11px] font-semibold text-brand-600 dark:text-brand-400">
                        Active
                      </span>
                    )}
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                    {preset.subtitle}
                  </p>
                </button>
              );
            })}
          </div>
        </section>
      )}

      <form
        onSubmit={handleSave}
        className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 space-y-5"
      >
        <h2 className="text-lg font-bold">Queue Policies</h2>

        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="block text-sm font-medium mb-1">Business Name</label>
            <input
              type="text"
              disabled={!isOwner}
              value={name}
              onChange={(e) => setName(e.target.value)}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm disabled:opacity-60"
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Grace Period (minutes)</label>
            <input
              type="number"
              min={1}
              max={60}
              disabled={!isOwner}
              value={gracePeriod}
              onChange={(e) => setGracePeriod(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm disabled:opacity-60"
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">
              Alert Intervals (comma-separated minutes)
            </label>
            <input
              type="text"
              disabled={!isOwner}
              value={alertIntervals}
              onChange={(e) => setAlertIntervals(e.target.value)}
              placeholder="30, 15, 5"
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm disabled:opacity-60"
            />
          </div>
          <div>
            <label className="block text-sm font-medium mb-1">Max Rejoin Attempts</label>
            <input
              type="number"
              min={0}
              max={10}
              disabled={!isOwner}
              value={maxRejoin}
              onChange={(e) => setMaxRejoin(Number(e.target.value))}
              className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm disabled:opacity-60"
            />
          </div>
        </div>

        <div>
          <h3 className="text-sm font-semibold mb-2">Working Hours</h3>
          <div className="grid gap-3 sm:grid-cols-2 md:grid-cols-4">
            {days.map((day) => (
              <div key={day}>
                <label className="block text-xs uppercase text-slate-500 mb-1">{day}</label>
                <input
                  type="text"
                  disabled={!isOwner}
                  value={workingHours[day] ?? ""}
                  onChange={(e) =>
                    setWorkingHours((prev) => ({ ...prev, [day]: e.target.value }))
                  }
                  placeholder="09:00-18:00"
                  className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-2.5 py-1.5 text-sm disabled:opacity-60"
                />
              </div>
            ))}
          </div>
        </div>

        {isOwner ? (
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-lg bg-brand-600 hover:bg-brand-700 disabled:opacity-60 text-white font-semibold px-4 py-2 text-sm transition"
          >
            <Save className="h-4 w-4" />
            {saving ? "Saving..." : "Save Policies"}
          </button>
        ) : (
          <p className="text-xs text-slate-500">
            Only business owners can modify queue policy settings.
          </p>
        )}
      </form>
    </div>
  );
}
