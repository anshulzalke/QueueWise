import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import {
  AlertCircle,
  Bell,
  CheckCircle2,
  Clock,
  MapPin,
  Moon,
  Navigation,
  PauseCircle,
  RefreshCw,
  RotateCcw,
  Sun,
  XCircle,
} from "lucide-react";
import { getApiErrorMessage } from "../../api/client";
import {
  fetchTrackedToken,
  rejoinPublicQueue,
  sendCustomerAction,
} from "../../api/public";
import { GraceCountdown } from "../../components/queue/GraceCountdown";
import { TokenStatusBadge } from "../../components/queue/TokenStatusBadge";
import { Spinner } from "../../components/ui/Spinner";
import { ToastContainer, type ToastItem } from "../../components/ui/ToastContainer";
import { useTheme } from "../../context/ThemeContext";
import { useBrowserNotifications } from "../../hooks/useBrowserNotifications";
import { useWebSocket, type WebSocketMessage } from "../../hooks/useWebSocket";
import type { PublicToken } from "../../types";

interface AlertPayload {
  title: string;
  message: string;
}

export function TrackTokenPage() {
  const { publicTrackingId } = useParams<{ publicTrackingId: string }>();
  const navigate = useNavigate();
  const { theme, toggleTheme } = useTheme();
  const { supported, permission, requestPermission, sendBrowserNotification } =
    useBrowserNotifications();

  const [token, setToken] = useState<PublicToken | null>(null);
  const [loading, setLoading] = useState(true);
  const [acting, setActing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback(
    (title: string, message: string) => {
      const id = `${Date.now()}-${Math.random()}`;
      setToasts((prev) => [...prev, { id, title, message }]);
      sendBrowserNotification(title, message);
      window.setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, 8000);
    },
    [sendBrowserNotification]
  );

  const loadToken = useCallback(
    async (silent = false) => {
      if (!publicTrackingId) return;
      if (!silent) setLoading(true);
      try {
        const data = await fetchTrackedToken(publicTrackingId);
        setToken(data);
        setError(null);
      } catch (err) {
        setError(getApiErrorMessage(err, "Unable to load token details"));
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [publicTrackingId]
  );

  useEffect(() => {
    void loadToken(false);
  }, [loadToken]);

  const handleWsMessage = useCallback(
    (msg: WebSocketMessage) => {
      if (msg.event === "token.updated" && msg.data) {
        setToken(msg.data as PublicToken);
      } else if (msg.event === "notification.alert" && msg.data) {
        const alert = msg.data as AlertPayload;
        pushToast(alert.title, alert.message);
      }
    },
    [pushToast]
  );

  const { connected } = useWebSocket(
    publicTrackingId ? `/ws/track/${publicTrackingId}` : null,
    handleWsMessage
  );

  const handleAction = async (action: "on_the_way" | "arrived" | "cancel") => {
    if (!publicTrackingId || !token) return;
    setActing(true);
    setError(null);
    try {
      const updated = await sendCustomerAction(publicTrackingId, action, token.version);
      setToken(updated);
    } catch (err) {
      setError(getApiErrorMessage(err, "Action failed"));
      await loadToken(true);
    } finally {
      setActing(false);
    }
  };

  const handleRejoin = async () => {
    if (!publicTrackingId) return;
    setActing(true);
    setError(null);
    try {
      const newToken = await rejoinPublicQueue(publicTrackingId);
      pushToast(
        `Rejoined as ${newToken.token_number}`,
        "You have been placed at the end of the active queue."
      );
      navigate(`/track/${newToken.public_tracking_id}`);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not rejoin queue"));
    } finally {
      setActing(false);
    }
  };

  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Spinner label="Loading your live token..." />
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 p-4 md:p-8">
      <div className="max-w-xl mx-auto space-y-5">
        <div className="flex items-center justify-between">
          <Link to="/" className="inline-flex items-center gap-2 font-bold text-lg">
            <span className="inline-flex h-8 w-8 items-center justify-center rounded-lg bg-brand-600 text-white">
              <Clock className="h-4 w-4" />
            </span>
            QueueWise
          </Link>
          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium ${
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
              {connected ? "Live" : "Connecting"}
            </span>
            <button
              type="button"
              onClick={() => void loadToken(true)}
              aria-label="Refresh status"
              className="p-2 rounded-lg text-slate-600 hover:bg-slate-200/60 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              <RefreshCw className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="p-2 rounded-lg text-slate-600 hover:bg-slate-200/60 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
          </div>
        </div>

        {!token ? (
          <div className="rounded-2xl border border-rose-200 dark:border-rose-900 bg-white dark:bg-slate-900 p-8 text-center">
            <AlertCircle className="h-10 w-10 text-rose-500 mx-auto mb-3" />
            <h1 className="text-xl font-bold">Token Not Found</h1>
            <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
              {error || "This tracking link is invalid or unavailable."}
            </p>
          </div>
        ) : (
          <>
            {supported && permission === "default" && (
              <div className="rounded-xl border border-brand-200 dark:border-brand-700/60 bg-brand-50/70 dark:bg-brand-600/15 p-3.5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 text-xs">
                  <Bell className="h-4 w-4 text-brand-600 shrink-0" />
                  <span>Enable browser alerts so you know the moment your turn approaches.</span>
                </div>
                <button
                  type="button"
                  onClick={() => void requestPermission()}
                  className="shrink-0 px-3 py-1.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold"
                >
                  Enable Alerts
                </button>
              </div>
            )}

            {token.is_paused && (
              <div className="rounded-xl border border-amber-200 dark:border-amber-900 bg-amber-50 dark:bg-amber-950/50 p-4 flex items-start gap-3 text-sm text-amber-800 dark:text-amber-200">
                <PauseCircle className="h-5 w-5 shrink-0 mt-0.5" />
                <div>
                  <p className="font-semibold">Queue Temporarily Paused</p>
                  <p className="text-xs mt-0.5">
                    ETA updates are frozen until the desk resumes service.
                  </p>
                </div>
              </div>
            )}

            {error && (
              <div className="rounded-lg bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 px-3.5 py-2.5 text-sm text-rose-700 dark:text-rose-300">
                {error}
              </div>
            )}

            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6 md:p-8 shadow-sm text-center space-y-5">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                  {token.business_name} · {token.service_name}
                </p>
                <div className="mt-3 text-5xl md:text-6xl font-black tracking-tight font-mono text-brand-600 dark:text-brand-400">
                  {token.token_number}
                </div>
                <div className="mt-3 flex items-center justify-center gap-2 flex-wrap">
                  <TokenStatusBadge status={token.status} />
                  {token.grace_expires_at && token.status === "GRACE_PERIOD" && (
                    <GraceCountdown expiresAt={token.grace_expires_at} />
                  )}
                </div>
              </div>

              {token.counter_name && (
                <div className="rounded-xl bg-brand-50 dark:bg-brand-600/20 px-4 py-3 text-sm font-semibold text-brand-700 dark:text-brand-100">
                  Assigned Counter: {token.counter_name}
                </div>
              )}

              {["WAITING", "ON_THE_WAY", "ARRIVED"].includes(token.status) && (
                <div className="grid grid-cols-2 gap-3 text-left">
                  <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4">
                    <p className="text-xs text-slate-500 dark:text-slate-400">Ahead of You</p>
                    <p className="text-2xl font-bold mt-1">
                      {token.queue_ahead_count}{" "}
                      <span className="text-xs font-normal text-slate-400">
                        {token.queue_ahead_count === 1 ? "person" : "people"}
                      </span>
                    </p>
                  </div>
                  <div className="rounded-xl border border-slate-200 dark:border-slate-800 p-4">
                    <p className="text-xs text-slate-500 dark:text-slate-400">Estimated Wait</p>
                    <p className="text-2xl font-bold mt-1">
                      {token.estimated_wait_minutes}{" "}
                      <span className="text-xs font-normal text-slate-400">min</span>
                    </p>
                    <p className="text-[11px] text-slate-400 mt-0.5">
                      Window: {token.eta_window_min}–{token.eta_window_max} min
                    </p>
                  </div>
                </div>
              )}

              <div className="space-y-2.5 pt-2">
                {token.status === "WAITING" && (
                  <button
                    type="button"
                    disabled={acting}
                    onClick={() => handleAction("on_the_way")}
                    className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-sky-600 hover:bg-sky-700 disabled:opacity-50 text-white font-semibold py-3 text-sm transition"
                  >
                    <Navigation className="h-4 w-4" />
                    I&apos;m on My Way
                  </button>
                )}

                {["WAITING", "ON_THE_WAY", "CALLED", "GRACE_PERIOD"].includes(token.status) && (
                  <button
                    type="button"
                    disabled={acting}
                    onClick={() => handleAction("arrived")}
                    className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 text-white font-semibold py-3 text-sm transition"
                  >
                    <MapPin className="h-4 w-4" />
                    I&apos;ve Arrived at Venue
                  </button>
                )}

                {["WAITING", "ON_THE_WAY", "ARRIVED", "CALLED", "GRACE_PERIOD"].includes(
                  token.status
                ) && (
                  <button
                    type="button"
                    disabled={acting}
                    onClick={() => handleAction("cancel")}
                    className="w-full inline-flex items-center justify-center gap-2 rounded-xl border border-slate-300 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800 disabled:opacity-50 text-slate-700 dark:text-slate-300 font-medium py-2.5 text-sm transition"
                  >
                    <XCircle className="h-4 w-4" />
                    Cancel My Token
                  </button>
                )}

                {token.status === "COMPLETED" && (
                  <div className="rounded-xl bg-emerald-50 dark:bg-emerald-950/40 p-4 text-emerald-800 dark:text-emerald-200 text-sm flex items-center justify-center gap-2">
                    <CheckCircle2 className="h-5 w-5" />
                    Visit completed. Thank you for using QueueWise!
                  </div>
                )}

                {token.status === "NO_SHOW" && (
                  <div className="rounded-xl bg-rose-50 dark:bg-rose-950/40 p-4 text-rose-800 dark:text-rose-200 text-sm space-y-3">
                    <div>
                      <p className="font-semibold">Marked as No-Show</p>
                      <p className="text-xs opacity-90 mt-0.5">
                        Rejoins used: {token.rejoin_count} / {token.max_rejoin_attempts}
                      </p>
                    </div>
                    {token.can_rejoin ? (
                      <button
                        type="button"
                        disabled={acting}
                        onClick={handleRejoin}
                        className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white font-semibold py-2.5 text-sm transition"
                      >
                        <RotateCcw className="h-4 w-4" />
                        Rejoin Queue (Back of Line)
                      </button>
                    ) : (
                      <p className="text-xs font-medium">
                        {token.rejoin_count >= token.max_rejoin_attempts
                          ? "Maximum rejoin attempts reached for this visit."
                          : "Queue registrations are currently closed."}
                      </p>
                    )}
                  </div>
                )}
              </div>

              <p className="text-[11px] text-slate-400">
                Hello {token.customer_first_name} · Last updated{" "}
                {new Date(token.last_updated_at).toLocaleTimeString()}
              </p>
            </div>

            {token.events.length > 0 && (
              <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
                <h2 className="text-sm font-bold mb-3">Status Timeline</h2>
                <div className="space-y-2.5">
                  {token.events.map((ev, idx) => (
                    <div key={idx} className="flex items-start justify-between gap-3 text-xs">
                      <div>
                        <span className="font-semibold">{ev.to_status}</span>
                        {ev.note && (
                          <p className="text-slate-500 dark:text-slate-400">{ev.note}</p>
                        )}
                      </div>
                      <span className="text-slate-400 shrink-0">
                        {new Date(ev.created_at).toLocaleTimeString()}
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>

      <ToastContainer
        toasts={toasts}
        onDismiss={(id) => setToasts((prev) => prev.filter((t) => t.id !== id))}
      />
    </div>
  );
}
