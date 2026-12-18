import { useEffect, useState } from "react";
import { Timer } from "lucide-react";

export function GraceCountdown({ expiresAt }: { expiresAt: string }) {
  const [remainingSeconds, setRemainingSeconds] = useState(() =>
    Math.max(0, Math.floor((new Date(expiresAt).getTime() - Date.now()) / 1000))
  );

  useEffect(() => {
    const update = () => {
      const diff = Math.max(
        0,
        Math.floor((new Date(expiresAt).getTime() - Date.now()) / 1000)
      );
      setRemainingSeconds(diff);
    };
    update();
    const id = window.setInterval(update, 1000);
    return () => window.clearInterval(id);
  }, [expiresAt]);

  const mins = Math.floor(remainingSeconds / 60);
  const secs = remainingSeconds % 60;
  const formatted = `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;

  return (
    <span
      className={`inline-flex items-center gap-1.5 font-mono text-xs font-bold px-2.5 py-1 rounded-lg ${
        remainingSeconds === 0
          ? "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"
          : "bg-amber-100 text-amber-900 dark:bg-amber-950 dark:text-amber-300"
      }`}
    >
      <Timer className="h-3.5 w-3.5" />
      {remainingSeconds === 0 ? "Grace Expired" : `${formatted} left`}
    </span>
  );
}
