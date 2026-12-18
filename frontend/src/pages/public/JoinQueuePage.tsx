import { FormEvent, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertCircle, Clock, Moon, PauseCircle, Sun, Users } from "lucide-react";
import { getApiErrorMessage } from "../../api/client";
import { fetchPublicBusiness, joinPublicQueue } from "../../api/public";
import { Spinner } from "../../components/ui/Spinner";
import { useTheme } from "../../context/ThemeContext";
import type { PublicBusinessInfo } from "../../types";

export function JoinQueuePage() {
  const { businessSlug } = useParams<{ businessSlug: string }>();
  const navigate = useNavigate();
  const { theme, toggleTheme } = useTheme();

  const [business, setBusiness] = useState<PublicBusinessInfo | null>(null);
  const [selectedServiceId, setSelectedServiceId] = useState<number | null>(null);
  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("");
  const [customerMeta, setCustomerMeta] = useState<Record<string, string>>({});
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const load = async () => {
      if (!businessSlug) return;
      setLoading(true);
      setError(null);
      try {
        const data = await fetchPublicBusiness(businessSlug);
        setBusiness(data);
        if (data.services.length > 0) {
          setSelectedServiceId(data.services[0].id);
        }
        setCustomerPhone("");
        setCustomerMeta({});
      } catch (err) {
        setError(getApiErrorMessage(err, "Unable to load business queue"));
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, [businessSlug]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (!businessSlug || !selectedServiceId || !business) return;
    setError(null);
    setSubmitting(true);

    const formCfg = business.form_config;
    const cleanedMeta: Record<string, string> = {};
    for (const f of formCfg.extra_fields) {
      const val = (customerMeta[f.key] ?? "").trim();
      if (val) {
        cleanedMeta[f.key] = val;
      }
    }

    try {
      const token = await joinPublicQueue(businessSlug, {
        service_id: selectedServiceId,
        customer_name: customerName,
        customer_phone:
          formCfg.show_phone && customerPhone.trim() ? customerPhone.trim() : undefined,
        customer_meta: cleanedMeta,
      });
      navigate(`/track/${token.public_tracking_id}`);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not join queue"));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Spinner label="Loading queue options..." />
      </div>
    );
  }

  const formConfig = business?.form_config ?? {
    service_label: "Service",
    show_phone: true,
    require_phone: false,
    extra_fields: [],
  };
  const serviceLabel = formConfig.service_label || "Service";

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 p-4 md:p-8">
      <div className="max-w-xl mx-auto">
        <div className="flex items-center justify-between mb-6">
          <Link to="/" className="inline-flex items-center gap-2 font-bold text-lg">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white">
              <Clock className="h-4 w-4" />
            </span>
            QueueWise
          </Link>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className="p-2 rounded-lg text-slate-600 hover:bg-slate-200/60 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>

        {!business ? (
          <div className="rounded-2xl border border-rose-200 dark:border-rose-900 bg-white dark:bg-slate-900 p-8 text-center">
            <AlertCircle className="h-10 w-10 text-rose-500 mx-auto mb-3" />
            <h1 className="text-xl font-bold">Queue Not Found</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              {error || "Please check your QR code or link and try again."}
            </p>
          </div>
        ) : (
          <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 md:p-8 shadow-sm space-y-6">
            <div>
              <p className="text-xs font-semibold uppercase tracking-wider text-brand-600">
                Join Virtual Queue
              </p>
              <h1 className="text-2xl font-bold mt-1">{business.name}</h1>
              <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
                Wait Anywhere. Know Your Turn.
              </p>
            </div>

            {!business.is_open && (
              <div className="rounded-xl border border-rose-200 dark:border-rose-900 bg-rose-50 dark:bg-rose-950/50 p-4 flex items-start gap-3 text-sm text-rose-800 dark:text-rose-200">
                <AlertCircle className="h-5 w-5 shrink-0 mt-0.5" />
                <div>
                  <p className="font-semibold">Registrations Closed</p>
                  <p className="text-xs mt-0.5 opacity-90">
                    New queue entries are currently paused by the desk. Please check back later.
                  </p>
                </div>
              </div>
            )}

            {business.is_paused && (
              <div className="rounded-xl border border-amber-200 dark:border-amber-900 bg-amber-50 dark:bg-amber-950/50 p-4 flex items-start gap-3 text-sm text-amber-800 dark:text-amber-200">
                <PauseCircle className="h-5 w-5 shrink-0 mt-0.5" />
                <div>
                  <p className="font-semibold">Queue Temporarily Paused</p>
                  <p className="text-xs mt-0.5 opacity-90">
                    Service is momentarily paused. You can still reserve a spot if open.
                  </p>
                </div>
              </div>
            )}

            {error && (
              <div className="rounded-lg bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300">
                {error}
              </div>
            )}

            {business.services.length === 0 ? (
              <p className="text-sm text-slate-500">
                No active services are available right now.
              </p>
            ) : (
              <form onSubmit={handleSubmit} className="space-y-5">
                <div>
                  <label className="block text-sm font-semibold mb-2">
                    Select {serviceLabel}
                  </label>
                  <div className="space-y-2.5">
                    {business.services.map((svc) => {
                      const active = selectedServiceId === svc.id;
                      return (
                        <button
                          key={svc.id}
                          type="button"
                          onClick={() => setSelectedServiceId(svc.id)}
                          className={`w-full text-left p-4 rounded-xl border transition flex items-center justify-between gap-3 ${
                            active
                              ? "border-brand-600 bg-brand-50/70 dark:bg-brand-600/15 ring-1 ring-brand-600"
                              : "border-slate-200 dark:border-slate-800 hover:border-slate-300 dark:hover:border-slate-700"
                          }`}
                        >
                          <div>
                            <p className="font-semibold text-sm">{svc.name}</p>
                            <p className="text-xs text-slate-500 dark:text-slate-400 mt-0.5 inline-flex items-center gap-1.5">
                              <Users className="h-3.5 w-3.5" />
                              {svc.waiting_count} waiting · ~{svc.avg_service_minutes} min/visit
                            </p>
                          </div>
                          <div className="text-right shrink-0">
                            <span className="text-sm font-bold text-brand-600 dark:text-brand-400">
                              ~{svc.estimated_wait_minutes}m
                            </span>
                            <p className="text-[11px] text-slate-400">est. wait</p>
                          </div>
                        </button>
                      );
                    })}
                  </div>
                </div>

                <div>
                  <label className="block text-sm font-medium mb-1">
                    Your Name <span className="text-rose-500">*</span>
                  </label>
                  <input
                    type="text"
                    required
                    minLength={2}
                    value={customerName}
                    onChange={(e) => setCustomerName(e.target.value)}
                    placeholder="e.g. Aarav Patel"
                    className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-600"
                  />
                </div>

                {formConfig.show_phone && (
                  <div>
                    <label className="block text-sm font-medium mb-1">
                      Mobile Number{" "}
                      {formConfig.require_phone ? (
                        <span className="text-rose-500">*</span>
                      ) : (
                        <span className="text-slate-400 font-normal">(optional)</span>
                      )}
                    </label>
                    <input
                      type="tel"
                      required={formConfig.require_phone}
                      minLength={formConfig.require_phone ? 7 : undefined}
                      value={customerPhone}
                      onChange={(e) => setCustomerPhone(e.target.value)}
                      placeholder="e.g. +91 98765 43210"
                      className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-600"
                    />
                    <p className="text-xs text-slate-400 mt-1">
                      Used only by staff to identify your visit; never shown on public screens.
                    </p>
                  </div>
                )}

                {formConfig.extra_fields.map((field) => (
                  <div key={field.key}>
                    <label className="block text-sm font-medium mb-1">
                      {field.label}{" "}
                      {field.required ? (
                        <span className="text-rose-500">*</span>
                      ) : (
                        <span className="text-slate-400 font-normal">(optional)</span>
                      )}
                    </label>
                    <input
                      type={field.type}
                      required={field.required}
                      value={customerMeta[field.key] ?? ""}
                      onChange={(e) =>
                        setCustomerMeta((prev) => ({
                          ...prev,
                          [field.key]: e.target.value,
                        }))
                      }
                      placeholder={`Enter ${field.label.toLowerCase()}`}
                      className="w-full rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-brand-600"
                    />
                  </div>
                ))}

                <button
                  type="submit"
                  disabled={!business.is_open || !selectedServiceId || submitting}
                  className="w-full rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white font-semibold py-3 text-sm transition shadow-sm"
                >
                  {submitting ? "Generating token..." : "Get Token"}
                </button>
              </form>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
