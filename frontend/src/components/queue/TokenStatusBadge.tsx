import type { TokenStatus } from "../../types";

const STATUS_STYLES: Record<TokenStatus, { label: string; classes: string }> = {
  WAITING: {
    label: "Waiting",
    classes: "bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300",
  },
  ON_THE_WAY: {
    label: "On the Way",
    classes: "bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300",
  },
  ARRIVED: {
    label: "Arrived",
    classes: "bg-teal-100 text-teal-800 dark:bg-teal-950 dark:text-teal-300",
  },
  CALLED: {
    label: "Called",
    classes: "bg-brand-100 text-brand-700 dark:bg-brand-600/30 dark:text-brand-100",
  },
  GRACE_PERIOD: {
    label: "Grace Period",
    classes: "bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300",
  },
  SERVING: {
    label: "Serving Now",
    classes: "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300",
  },
  COMPLETED: {
    label: "Completed",
    classes: "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-400",
  },
  NO_SHOW: {
    label: "No-Show",
    classes: "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300",
  },
  CANCELLED: {
    label: "Cancelled",
    classes: "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-500",
  },
};

export function TokenStatusBadge({ status }: { status: TokenStatus }) {
  const cfg = STATUS_STYLES[status];
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${cfg.classes}`}
    >
      {cfg.label}
    </span>
  );
}
