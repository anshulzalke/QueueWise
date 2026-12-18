import { Loader2 } from "lucide-react";

export function Spinner({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="flex items-center justify-center gap-2 py-8 text-slate-500 dark:text-slate-400">
      <Loader2 className="h-5 w-5 animate-spin text-brand-600 dark:text-brand-500" />
      <span className="text-sm font-medium">{label}</span>
    </div>
  );
}
