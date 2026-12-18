import { FormEvent, useCallback, useEffect, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  PauseCircle,
  PlayCircle,
  Plus,
  RefreshCw,
  UserCheck,
  Volume2,
  XCircle,
} from "lucide-react";
import { listCounters, listServices, updateQueueStatus } from "../../api/business";
import { getApiErrorMessage } from "../../api/client";
import {
  callNextToken,
  issueWalkInToken,
  listQueueTokens,
  transitionStaffToken,
} from "../../api/queue";
import { GraceCountdown } from "../../components/queue/GraceCountdown";
import { TokenStatusBadge } from "../../components/queue/TokenStatusBadge";
import { Spinner } from "../../components/ui/Spinner";
import { useAuth } from "../../context/AuthContext";
import { useWebSocket, type WebSocketMessage } from "../../hooks/useWebSocket";
import type { Counter, Service, StaffToken, TokenStatus } from "../../types";

export function QueueConsolePage() {
  const { business, refreshAuth } = useAuth();

  const [tokens, setTokens] = useState<StaffToken[]>([]);
  const [services, setServices] = useState<Service[]>([]);
  const [counters, setCounters] = useState<Counter[]>([]);
  const [selectedCounterId, setSelectedCounterId] = useState<number | "">("");
  const [filterServiceId, setFilterServiceId] = useState<number | "">("");
  const [activeOnly, setActiveOnly] = useState(true);

  const [loading, setLoading] = useState(true);
  const [busyAction, setBusyAction] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // Walk-in modal state
  const [showWalkIn, setShowWalkIn] = useState(false);
  const [walkInName, setWalkInName] = useState("");
  const [walkInPhone, setWalkInPhone] = useState("");
  const [walkInServiceId, setWalkInServiceId] = useState<number | "">("");
  const [walkInArrived, setWalkInArrived] = useState(true);

  const loadData = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true);
      try {
        const [tokData, svcData, ctrData] = await Promise.all([
          listQueueTokens({
            service_id: filterServiceId === "" ? undefined : Number(filterServiceId),
            active_only: activeOnly,
          }),
          listServices(),
          listCounters(),
        ]);
        setTokens(tokData);
        setServices(svcData);
        setCounters(ctrData);

        if (selectedCounterId === "" && ctrData.length > 0) {
          const firstActive = ctrData.find((c) => c.is_active) ?? ctrData[0];
          setSelectedCounterId(firstActive.id);
        }
        if (walkInServiceId === "" && svcData.length > 0) {
          const firstActiveSvc = svcData.find((s) => s.is_active) ?? svcData[0];
          setWalkInServiceId(firstActiveSvc.id);
        }
        setError(null);
      } catch (err) {
        setError(getApiErrorMessage(err, "Failed to load queue console"));
      } finally {
        if (!silent) setLoading(false);
      }
    },
    [activeOnly, filterServiceId, selectedCounterId, walkInServiceId]
  );

  useEffect(() => {
    void loadData(false);
  }, [loadData]);

  const jwtToken = localStorage.getItem("qw_token");
  const handleStaffWs = useCallback(
    (msg: WebSocketMessage) => {
      if (msg.event === "queue.updated") {
        void loadData(true);
      }
    },
    [loadData]
  );
  const { connected: wsConnected } = useWebSocket(
    jwtToken ? `/ws/staff?token=${encodeURIComponent(jwtToken)}` : null,
    handleStaffWs
  );

  const handleCallNext = async () => {
    if (selectedCounterId === "") return;
    setBusyAction(true);
    setError(null);
    try {
      await callNextToken(Number(selectedCounterId));
      await loadData(true);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not call next token"));
    } finally {
      setBusyAction(false);
    }
  };

  const handleTransition = async (
    token: StaffToken,
    toStatus: TokenStatus,
    note?: string
  ) => {
    setBusyAction(true);
    setError(null);
    try {
      await transitionStaffToken(token.id, {
        to_status: toStatus,
        note,
        expected_version: token.version,
      });
      await loadData(true);
    } catch (err) {
      setError(getApiErrorMessage(err, "Transition failed"));
      await loadData(true);
    } finally {
      setBusyAction(false);
    }
  };

  const handleWalkInSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (walkInServiceId === "") return;
    setBusyAction(true);
    setError(null);
    try {
      await issueWalkInToken({
        service_id: Number(walkInServiceId),
        customer_name: walkInName,
        customer_phone: walkInPhone.trim() ? walkInPhone.trim() : undefined,
        mark_arrived: walkInArrived,
      });
      setWalkInName("");
      setWalkInPhone("");
      setShowWalkIn(false);
      await loadData(true);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not issue walk-in token"));
    } finally {
      setBusyAction(false);
    }
  };

  const handleToggleQueue = async (field: "is_paused" | "is_open") => {
    if (!business) return;
    setBusyAction(true);
    setError(null);
    try {
      await updateQueueStatus({ [field]: !business[field] });
      await refreshAuth();
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not update queue state"));
    } finally {
      setBusyAction(false);
    }
  };

  if (loading) return <Spinner label="Loading receptionist console..." />;

  const deskTokens = tokens.filter((t) =>
    ["SERVING", "CALLED", "GRACE_PERIOD"].includes(t.status)
  );
  const waitingTokens = tokens.filter((t) =>
    ["ARRIVED", "ON_THE_WAY", "WAITING"].includes(t.status)
  );
  const historyTokens = tokens.filter((t) =>
    ["COMPLETED", "NO_SHOW", "CANCELLED"].includes(t.status)
  );

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Receptionist Queue Console</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Call next eligible tokens, verify arrivals, manage grace periods, and issue walk-ins.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs font-medium ${
              wsConnected
                ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                : "bg-slate-200 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
            }`}
          >
            <span
              className={`h-2 w-2 rounded-full ${
                wsConnected ? "bg-emerald-500 animate-pulse" : "bg-slate-400"
              }`}
            />
            {wsConnected ? "Live Sync" : "Reconnecting"}
          </span>
          {business && (
            <>
              <button
                type="button"
                disabled={busyAction}
                onClick={() => handleToggleQueue("is_paused")}
                className={`inline-flex items-center gap-1.5 px-3 py-2 rounded-lg text-xs font-semibold border transition ${
                  business.is_paused
                    ? "border-amber-300 bg-amber-50 text-amber-800 dark:border-amber-800 dark:bg-amber-950/50 dark:text-amber-300"
                    : "border-slate-300 bg-white text-slate-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                }`}
              >
                {business.is_paused ? (
                  <>
                    <PlayCircle className="h-4 w-4" /> Resume Queue
                  </>
                ) : (
                  <>
                    <PauseCircle className="h-4 w-4" /> Pause Queue
                  </>
                )}
              </button>
              <button
                type="button"
                disabled={busyAction}
                onClick={() => handleToggleQueue("is_open")}
                className={`px-3 py-2 rounded-lg text-xs font-semibold border transition ${
                  business.is_open
                    ? "border-emerald-300 bg-emerald-50 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/50 dark:text-emerald-300"
                    : "border-rose-300 bg-rose-50 text-rose-800 dark:border-rose-800 dark:bg-rose-950/50 dark:text-rose-300"
                }`}
              >
                {business.is_open ? "Registrations Open" : "Registrations Closed"}
              </button>
            </>
          )}
          <button
            type="button"
            onClick={() => setShowWalkIn((v) => !v)}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-xs font-semibold transition"
          >
            <Plus className="h-4 w-4" /> Walk-In Token
          </button>
          <button
            type="button"
            onClick={() => void loadData(true)}
            title="Refresh queue"
            className="p-2 rounded-lg border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800"
          >
            <RefreshCw className="h-4 w-4" />
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Walk-In Form */}
      {showWalkIn && (
        <form
          onSubmit={handleWalkInSubmit}
          className="rounded-2xl border border-brand-200 dark:border-brand-700/50 bg-white dark:bg-slate-900 p-5 space-y-4"
        >
          <div className="flex items-center justify-between">
            <h2 className="font-bold text-base">Issue Walk-In Token</h2>
            <button
              type="button"
              onClick={() => setShowWalkIn(false)}
              className="text-xs text-slate-400 hover:text-slate-600"
            >
              Close
            </button>
          </div>
          <div className="grid gap-3 md:grid-cols-4">
            <select
              required
              value={walkInServiceId}
              onChange={(e) => setWalkInServiceId(Number(e.target.value))}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              {services
                .filter((s) => s.is_active)
                .map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name} ({s.code_prefix})
                  </option>
                ))}
            </select>
            <input
              type="text"
              required
              minLength={2}
              placeholder="Customer name"
              value={walkInName}
              onChange={(e) => setWalkInName(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <input
              type="tel"
              placeholder="Mobile number (optional)"
              value={walkInPhone}
              onChange={(e) => setWalkInPhone(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <button
              type="submit"
              disabled={busyAction}
              className="rounded-lg bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white font-semibold px-4 py-2 text-sm"
            >
              Issue Token
            </button>
          </div>
          <label className="inline-flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
            <input
              type="checkbox"
              checked={walkInArrived}
              onChange={(e) => setWalkInArrived(e.target.checked)}
              className="rounded"
            />
            Mark immediately as Arrived (customer is present at desk)
          </label>
        </form>
      )}

      {/* Call Next Action Bar */}
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex flex-wrap items-center gap-3">
          <label className="text-sm font-semibold">Dispatch Counter:</label>
          <select
            value={selectedCounterId}
            onChange={(e) => setSelectedCounterId(Number(e.target.value))}
            className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
          >
            {counters.length === 0 && <option value="">No counters</option>}
            {counters.map((c) => (
              <option key={c.id} value={c.id} disabled={!c.is_active}>
                {c.name} {!c.is_active ? "(Paused)" : ""}
              </option>
            ))}
          </select>
        </div>

        <button
          type="button"
          disabled={busyAction || selectedCounterId === "" || counters.length === 0}
          onClick={handleCallNext}
          className="inline-flex items-center gap-2 rounded-xl bg-brand-600 hover:bg-brand-700 disabled:opacity-50 text-white font-semibold px-5 py-2.5 text-sm transition shadow-sm"
        >
          <Volume2 className="h-4 w-4" />
          Call Next Eligible Token
        </button>
      </div>

      {/* Active Desk Tokens (Called / Grace / Serving) */}
      <section className="space-y-3">
        <h2 className="text-base font-bold">Active Counters & Called Tokens ({deskTokens.length})</h2>
        {deskTokens.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-slate-300 dark:border-slate-800 p-6 text-center text-sm text-slate-500">
            No tokens currently called or serving. Click &ldquo;Call Next Eligible Token&rdquo; to
            begin.
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2">
            {deskTokens.map((tok) => (
              <div
                key={tok.id}
                className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4"
              >
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <div className="flex items-center gap-2.5">
                      <span className="text-2xl font-black font-mono text-brand-600 dark:text-brand-400">
                        {tok.token_number}
                      </span>
                      <TokenStatusBadge status={tok.status} />
                    </div>
                    <div className="flex flex-wrap items-center gap-1.5 mt-1">
                      <p className="font-semibold text-sm">{tok.customer_name}</p>
                      {Object.entries(tok.customer_meta || {}).map(([k, v]) => (
                        <span
                          key={k}
                          className="inline-flex items-center px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-[11px] font-medium text-slate-600 dark:text-slate-300"
                        >
                          {k}: {v}
                        </span>
                      ))}
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {tok.service_name} · {tok.counter_name || "Unassigned"}
                      {tok.customer_phone ? ` · ${tok.customer_phone}` : ""}
                    </p>
                  </div>

                  {tok.status === "GRACE_PERIOD" && tok.grace_expires_at && (
                    <GraceCountdown expiresAt={tok.grace_expires_at} />
                  )}
                </div>

                <div className="flex flex-wrap gap-2">
                  {tok.status === "CALLED" && (
                    <>
                      <button
                        type="button"
                        disabled={busyAction}
                        onClick={() => handleTransition(tok, "SERVING", "Started service at counter")}
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                      >
                        <PlayCircle className="h-3.5 w-3.5" /> Start Service
                      </button>
                      <button
                        type="button"
                        disabled={busyAction}
                        onClick={() =>
                          handleTransition(tok, "GRACE_PERIOD", "Grace period started")
                        }
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-500 hover:bg-amber-600 text-white text-xs font-semibold"
                      >
                        <Clock className="h-3.5 w-3.5" /> Start Grace
                      </button>
                      <button
                        type="button"
                        disabled={busyAction}
                        onClick={() =>
                          handleTransition(tok, "NO_SHOW", "Staff override no-show")
                        }
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-rose-300 text-rose-700 dark:border-rose-800 dark:text-rose-300 text-xs font-semibold"
                      >
                        <AlertTriangle className="h-3.5 w-3.5" /> No-Show
                      </button>
                    </>
                  )}

                  {tok.status === "GRACE_PERIOD" && (
                    <>
                      <button
                        type="button"
                        disabled={busyAction}
                        onClick={() =>
                          handleTransition(tok, "ARRIVED", "Staff verified arrival during grace")
                        }
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-semibold"
                      >
                        <UserCheck className="h-3.5 w-3.5" /> Verify Arrival
                      </button>
                      <button
                        type="button"
                        disabled={busyAction}
                        onClick={() =>
                          handleTransition(tok, "SERVING", "Started service from grace period")
                        }
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                      >
                        <PlayCircle className="h-3.5 w-3.5" /> Start Service
                      </button>
                      <button
                        type="button"
                        disabled={busyAction}
                        onClick={() =>
                          handleTransition(tok, "NO_SHOW", "Customer did not arrive within grace")
                        }
                        className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-rose-600 hover:bg-rose-700 text-white text-xs font-semibold"
                      >
                        <AlertTriangle className="h-3.5 w-3.5" /> Mark No-Show
                      </button>
                    </>
                  )}

                  {tok.status === "SERVING" && (
                    <button
                      type="button"
                      disabled={busyAction}
                      onClick={() => handleTransition(tok, "COMPLETED", "Service completed")}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-700 text-white text-xs font-semibold"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Complete Service
                    </button>
                  )}

                  <button
                    type="button"
                    disabled={busyAction}
                    onClick={() => handleTransition(tok, "CANCELLED", "Cancelled by staff")}
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-slate-300 dark:border-slate-700 text-xs font-medium hover:bg-slate-50 dark:hover:bg-slate-800"
                  >
                    <XCircle className="h-3.5 w-3.5" /> Cancel
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Waiting Pool */}
      <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h2 className="text-base font-bold">Waiting Queue ({waitingTokens.length})</h2>
          <div className="flex flex-wrap items-center gap-3">
            <select
              value={filterServiceId}
              onChange={(e) =>
                setFilterServiceId(e.target.value === "" ? "" : Number(e.target.value))
              }
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-1.5 text-xs"
            >
              <option value="">All Services</option>
              {services.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name}
                </option>
              ))}
            </select>
            <label className="inline-flex items-center gap-1.5 text-xs text-slate-600 dark:text-slate-300">
              <input
                type="checkbox"
                checked={activeOnly}
                onChange={(e) => setActiveOnly(e.target.checked)}
              />
              Active only
            </label>
          </div>
        </div>

        {waitingTokens.length === 0 ? (
          <p className="text-sm text-slate-500 py-4 text-center">
            No customers currently waiting in this view.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 text-xs text-slate-500">
                  <th className="py-2 pr-3">Token</th>
                  <th className="py-2 pr-3">Customer</th>
                  <th className="py-2 pr-3">Service</th>
                  <th className="py-2 pr-3">Status</th>
                  <th className="py-2 pr-3">Est. Wait</th>
                  <th className="py-2 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {waitingTokens.map((tok) => (
                  <tr key={tok.id}>
                    <td className="py-3 pr-3 font-mono font-bold">
                      {tok.token_number}
                      {tok.is_walk_in && (
                        <span className="ml-1.5 text-[10px] font-sans uppercase px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500">
                          Walk-in
                        </span>
                      )}
                    </td>
                    <td className="py-3 pr-3">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <p className="font-medium">{tok.customer_name}</p>
                        {Object.entries(tok.customer_meta || {}).map(([k, v]) => (
                          <span
                            key={k}
                            className="inline-flex items-center px-2 py-0.5 rounded-md bg-slate-100 dark:bg-slate-800 text-[11px] font-medium text-slate-600 dark:text-slate-300"
                          >
                            {k}: {v}
                          </span>
                        ))}
                      </div>
                      {tok.customer_phone && (
                        <p className="text-xs text-slate-400">{tok.customer_phone}</p>
                      )}
                    </td>
                    <td className="py-3 pr-3 text-xs">{tok.service_name}</td>
                    <td className="py-3 pr-3">
                      <TokenStatusBadge status={tok.status} />
                    </td>
                    <td className="py-3 pr-3 text-xs text-slate-500">
                      ~{tok.estimated_wait_minutes} min
                    </td>
                    <td className="py-3 text-right space-x-2">
                      {tok.status !== "ARRIVED" && (
                        <button
                          type="button"
                          disabled={busyAction}
                          onClick={() =>
                            handleTransition(tok, "ARRIVED", "Arrival verified by receptionist")
                          }
                          className="px-2.5 py-1 rounded-lg bg-teal-600 hover:bg-teal-700 text-white text-xs font-medium"
                        >
                          Verify Arrival
                        </button>
                      )}
                      <button
                        type="button"
                        disabled={busyAction}
                        onClick={() => handleTransition(tok, "CANCELLED", "Cancelled by staff")}
                        className="px-2.5 py-1 rounded-lg border border-slate-300 dark:border-slate-700 text-xs hover:bg-slate-50 dark:hover:bg-slate-800"
                      >
                        Cancel
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>

      {!activeOnly && historyTokens.length > 0 && (
        <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3">
          <h2 className="text-base font-bold">Today&apos;s Resolved Tokens ({historyTokens.length})</h2>
          <div className="divide-y divide-slate-200 dark:divide-slate-800 text-sm">
            {historyTokens.map((tok) => (
              <div key={tok.id} className="py-2.5 flex items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="font-mono font-bold">{tok.token_number}</span>
                  <span>{tok.customer_name}</span>
                  <span className="text-xs text-slate-400">{tok.service_name}</span>
                </div>
                <TokenStatusBadge status={tok.status} />
              </div>
            ))}
          </div>
        </section>
      )}
    </div>
  );
}
