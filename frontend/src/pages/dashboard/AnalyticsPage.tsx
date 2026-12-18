import { useEffect, useState } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, Clock, ShieldAlert, TrendingUp, Users } from "lucide-react";
import { fetchAnalyticsSummary } from "../../api/analytics";
import { getApiErrorMessage } from "../../api/client";
import { Spinner } from "../../components/ui/Spinner";
import { useAuth } from "../../context/AuthContext";
import type { AnalyticsSummary } from "../../types";

export function AnalyticsPage() {
  const { user } = useAuth();
  const isOwner = user?.role === "OWNER";

  const [days, setDays] = useState(7);
  const [data, setData] = useState<AnalyticsSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!isOwner) {
      setLoading(false);
      return;
    }
    const load = async () => {
      setLoading(true);
      setError(null);
      try {
        const res = await fetchAnalyticsSummary(days);
        setData(res);
      } catch (err) {
        setError(getApiErrorMessage(err, "Failed to load analytics"));
      } finally {
        setLoading(false);
      }
    };
    void load();
  }, [days, isOwner]);

  if (!isOwner) {
    return (
      <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-8 text-center">
        <ShieldAlert className="h-10 w-10 text-amber-500 mx-auto mb-3" />
        <h1 className="text-xl font-bold">Owner Access Required</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Analytics dashboards are restricted to Business Owners.
        </p>
      </div>
    );
  }

  if (loading) return <Spinner label="Computing queue analytics..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold">Queue Analytics</h1>
          <p className="text-sm text-slate-500 dark:text-slate-400">
            Real throughput, wait durations, no-show rates, and peak hourly traffic.
          </p>
        </div>

        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 px-3 py-2 text-sm font-medium"
        >
          <option value={1}>Today</option>
          <option value={7}>Last 7 Days</option>
          <option value={30}>Last 30 Days</option>
        </select>
      </div>

      {error && (
        <div className="rounded-lg bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {data && (
        <>
          {/* KPI Cards */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                <span>Total Tokens</span>
                <Users className="h-4 w-4 text-brand-600" />
              </div>
              <p className="text-3xl font-extrabold mt-2">{data.total_tokens}</p>
              <p className="text-xs text-slate-400 mt-1">
                {data.completed_tokens} completed · {data.active_tokens} active
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                <span>No-Show Rate</span>
                <TrendingUp className="h-4 w-4 text-rose-500" />
              </div>
              <p className="text-3xl font-extrabold mt-2">{data.no_show_rate_percent}%</p>
              <p className="text-xs text-slate-400 mt-1">
                {data.no_show_tokens} no-shows · {data.cancelled_tokens} cancelled
              </p>
            </div>

            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                <span>Avg Wait Time</span>
                <Clock className="h-4 w-4 text-sky-500" />
              </div>
              <p className="text-3xl font-extrabold mt-2">{data.avg_wait_minutes}m</p>
              <p className="text-xs text-slate-400 mt-1">Join to service start</p>
            </div>

            <div className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5">
              <div className="flex items-center justify-between text-slate-500 text-xs font-medium">
                <span>Avg Service Time</span>
                <Activity className="h-4 w-4 text-emerald-500" />
              </div>
              <p className="text-3xl font-extrabold mt-2">{data.avg_service_minutes}m</p>
              <p className="text-xs text-slate-400 mt-1">Desk handling duration</p>
            </div>
          </div>

          {/* Charts */}
          <div className="grid gap-6 lg:grid-cols-2">
            <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6">
              <h2 className="text-base font-bold mb-4">Daily Token Outcomes</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.daily_volume}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="date" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Legend />
                    <Bar dataKey="completed" name="Completed" fill="#10b981" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="no_show" name="No-Show" fill="#f43f5e" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="cancelled" name="Cancelled" fill="#94a3b8" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </section>

            <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6">
              <h2 className="text-base font-bold mb-4">Peak Hours Traffic</h2>
              <div className="h-72">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={data.peak_hours}>
                    <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                    <XAxis dataKey="hour_label" tick={{ fontSize: 11 }} />
                    <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Area
                      type="monotone"
                      dataKey="count"
                      name="Tokens Issued"
                      stroke="#4f46e5"
                      fill="#6366f1"
                      fillOpacity={0.25}
                    />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </section>
          </div>

          {/* Service Breakdown */}
          <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6">
            <h2 className="text-base font-bold mb-4">Service Breakdown</h2>
            {data.by_service.length === 0 ? (
              <p className="text-sm text-slate-500">
                No tokens recorded in the selected date window yet.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full text-left text-sm">
                  <thead>
                    <tr className="border-b border-slate-200 dark:border-slate-800 text-xs text-slate-500">
                      <th className="py-2 pr-3">Service</th>
                      <th className="py-2 pr-3">Prefix</th>
                      <th className="py-2 pr-3">Total</th>
                      <th className="py-2 pr-3">Completed</th>
                      <th className="py-2">No-Show</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                    {data.by_service.map((row) => (
                      <tr key={row.code_prefix}>
                        <td className="py-2.5 pr-3 font-medium">{row.service_name}</td>
                        <td className="py-2.5 pr-3 font-mono">{row.code_prefix}</td>
                        <td className="py-2.5 pr-3">{row.total}</td>
                        <td className="py-2.5 pr-3 text-emerald-600 font-semibold">
                          {row.completed}
                        </td>
                        <td className="py-2.5 text-rose-600 font-semibold">{row.no_show}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>
        </>
      )}
    </div>
  );
}
