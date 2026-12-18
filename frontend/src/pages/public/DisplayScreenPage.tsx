import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { AlertCircle, CheckCircle2, Clock, Moon, PauseCircle, Sun } from "lucide-react";
import { getApiErrorMessage } from "../../api/client";
import { fetchPublicDisplay } from "../../api/public";
import { TokenStatusBadge } from "../../components/queue/TokenStatusBadge";
import { Spinner } from "../../components/ui/Spinner";
import { useTheme } from "../../context/ThemeContext";
import { useWebSocket, type WebSocketMessage } from "../../hooks/useWebSocket";
import type { PublicDisplayData } from "../../types";

export function DisplayScreenPage() {
  const { businessSlug } = useParams<{ businessSlug: string }>();
  const { theme, toggleTheme } = useTheme();

  const [data, setData] = useState<PublicDisplayData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [clock, setClock] = useState(() => new Date());

  const loadDisplay = useCallback(
    async (silent = false) => {
      if (!businessSlug) return;
      if (!silent) setLoading(true);
      try {
        const res = await fetchPublicDisplay(businessSlug);
        setData(res);
        setError(null);
      } catch (err) {
        setError(getApiErrorMessage(err, "Unable to load display board"));
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [businessSlug]
  );

  useEffect(() => {
    void loadDisplay(false);
    const clockId = window.setInterval(() => setClock(new Date()), 1000);
    return () => window.clearInterval(clockId);
  }, [loadDisplay]);

  const handleWs = useCallback(
    (msg: WebSocketMessage) => {
      if (msg.event === "display.updated") {
        void loadDisplay(true);
      }
    },
    [loadDisplay]
  );

  const { connected } = useWebSocket(
    businessSlug ? `/ws/display/${businessSlug}` : null,
    handleWs
  );

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Spinner label="Loading waiting-room display..." />
      </div>
    );
  }

  if (!data) {
    return (
      <div className="min-h-screen flex items-center justify-center p-6">
        <div className="max-w-md w-full rounded-2xl border border-rose-200 dark:border-rose-900 bg-white dark:bg-slate-900 p-8 text-center">
          <AlertCircle className="h-10 w-10 text-rose-500 mx-auto mb-3" />
          <h1 className="text-xl font-bold">Display Unavailable</h1>
          <p className="text-sm text-slate-500 mt-1">{error || "Business not found."}</p>
        </div>
      </div>
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-slate-100 dark:bg-slate-950 text-slate-900 dark:text-slate-100 p-4 md:p-8">
      <header className="flex flex-wrap items-center justify-between gap-4 pb-6 border-b border-slate-200 dark:border-slate-800">
        <div className="flex items-center gap-3">
          <span className="inline-flex h-11 w-11 items-center justify-center rounded-xl bg-brand-600 text-white">
            <Clock className="h-6 w-6" />
          </span>
          <div>
            <h1 className="text-2xl md:text-3xl font-extrabold tracking-tight">
              {data.business_name}
            </h1>
            <p className="text-xs md:text-sm text-slate-500 dark:text-slate-400">
              Live Queue Status · Join at <span className="font-mono">/q/{data.business_slug}</span>
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          {data.is_paused && (
            <span className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-bold bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300">
              <PauseCircle className="h-4 w-4" /> Queue Paused
            </span>
          )}
          <span
            className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full text-xs font-semibold ${
              connected
                ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                : "bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                connected ? "bg-emerald-500 animate-pulse" : "bg-slate-400"
              }`}
            />
            {connected ? "Live" : "Syncing"}
          </span>
          <div className="text-right font-mono text-lg md:text-2xl font-bold px-3">
            {clock.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" })}
          </div>
          <button
            type="button"
            onClick={toggleTheme}
            aria-label="Toggle theme"
            className="p-2 rounded-lg text-slate-500 hover:bg-slate-200 dark:text-slate-400 dark:hover:bg-slate-800"
          >
            {theme === "dark" ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
          </button>
        </div>
      </header>

      <div className="flex-1 grid gap-6 lg:grid-cols-12 pt-6">
        {/* NOW SERVING (7 cols) */}
        <section className="lg:col-span-7 rounded-3xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 flex flex-col">
          <h2 className="text-sm font-bold uppercase tracking-widest text-brand-600 dark:text-brand-400 mb-4">
            Now Serving &amp; Called
          </h2>
          {data.now_serving.length === 0 ? (
            <div className="flex-1 flex items-center justify-center text-slate-400 text-lg py-12">
              No tokens currently at counters.
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2">
              {data.now_serving.map((item) => (
                <div
                  key={item.token_number}
                  className="rounded-2xl border-2 border-brand-500/40 bg-brand-50/50 dark:bg-brand-600/15 p-5 flex flex-col justify-between gap-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-4xl md:text-5xl font-black font-mono text-brand-600 dark:text-brand-400">
                      {item.token_number}
                    </span>
                    <TokenStatusBadge status={item.status} />
                  </div>
                  <div>
                    <p className="text-lg font-bold">{item.counter_name || "Counter Assigned"}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">{item.service_name}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* UP NEXT + RECENTLY COMPLETED (5 cols) */}
        <div className="lg:col-span-5 flex flex-col gap-6">
          <section className="flex-1 rounded-3xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6">
            <h2 className="text-sm font-bold uppercase tracking-widest text-slate-500 dark:text-slate-400 mb-4">
              Up Next ({data.up_next.length})
            </h2>
            {data.up_next.length === 0 ? (
              <p className="text-sm text-slate-400 py-6 text-center">Queue is currently empty.</p>
            ) : (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {data.up_next.map((item) => (
                  <div
                    key={item.token_number}
                    className="rounded-xl border border-slate-200 dark:border-slate-800 p-3 text-center"
                  >
                    <p className="text-xl font-extrabold font-mono">{item.token_number}</p>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate mt-0.5">
                      {item.service_name}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </section>

          <section className="rounded-3xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6">
            <h2 className="text-sm font-bold uppercase tracking-widest text-emerald-600 dark:text-emerald-400 mb-3 flex items-center gap-1.5">
              <CheckCircle2 className="h-4 w-4" />
              Recently Completed
            </h2>
            {data.recently_completed.length === 0 ? (
              <p className="text-xs text-slate-400">No completed tokens yet today.</p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {data.recently_completed.map((item) => (
                  <span
                    key={item.token_number}
                    className="inline-flex items-center gap-1.5 px-3 py-1 rounded-lg bg-emerald-50 dark:bg-emerald-950/50 text-emerald-800 dark:text-emerald-300 font-mono text-sm font-bold"
                  >
                    {item.token_number}
                  </span>
                ))}
              </div>
            )}
          </section>
        </div>
      </div>
    </div>
  );
}
