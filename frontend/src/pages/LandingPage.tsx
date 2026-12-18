import {
  ArrowRight,
  Bell,
  Clock,
  Monitor,
  Moon,
  QrCode,
  ShieldCheck,
  Sun,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";
import { useTheme } from "../context/ThemeContext";

export function LandingPage() {
  const { theme, toggleTheme } = useTheme();

  return (
    <div className="min-h-screen bg-slate-50 dark:bg-slate-950 text-slate-900 dark:text-slate-100">
      <header className="border-b border-slate-200 dark:border-slate-800 bg-white/80 dark:bg-slate-900/80 backdrop-blur sticky top-0 z-20">
        <div className="max-w-6xl mx-auto px-4 py-3.5 flex items-center justify-between">
          <div className="flex items-center gap-2 font-bold text-xl">
            <span className="inline-flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-white">
              <Clock className="h-5 w-5" />
            </span>
            <span>QueueWise</span>
          </div>
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={toggleTheme}
              aria-label="Toggle theme"
              className="p-2 rounded-lg text-slate-600 hover:bg-slate-100 dark:text-slate-300 dark:hover:bg-slate-800"
            >
              {theme === "dark" ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
            </button>
            <Link
              to="/login"
              className="px-3.5 py-2 text-sm font-medium rounded-lg text-slate-700 hover:bg-slate-100 dark:text-slate-200 dark:hover:bg-slate-800"
            >
              Staff Login
            </Link>
            <Link
              to="/register"
              className="px-4 py-2 text-sm font-semibold rounded-lg bg-brand-600 text-white hover:bg-brand-700 transition"
            >
              Register Business
            </Link>
          </div>
        </div>
      </header>

      <section className="max-w-6xl mx-auto px-4 py-16 md:py-24 text-center">
        <span className="inline-flex items-center gap-2 px-3 py-1 rounded-full text-xs font-semibold bg-brand-50 text-brand-700 dark:bg-brand-600/20 dark:text-brand-100 mb-6">
          Smart Virtual Queue Management
        </span>
        <h1 className="text-4xl md:text-6xl font-extrabold tracking-tight max-w-3xl mx-auto">
          Wait Anywhere. <span className="text-brand-600 dark:text-brand-500">Know Your Turn.</span>
        </h1>
        <p className="mt-5 text-lg text-slate-600 dark:text-slate-300 max-w-2xl mx-auto">
          Let customers join queues via QR code or link, step out safely, receive adaptive
          multi-stage return alerts, and confirm arrival with zero waiting-room chaos.
        </p>

        <div className="mt-8 flex flex-wrap items-center justify-center gap-4">
          <Link
            to="/q/citycare-diagnostics"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl bg-brand-600 text-white font-semibold hover:bg-brand-700 transition shadow-sm"
          >
            Clinic Demo (CityCare)
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            to="/q/stylecraft-salon"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl border border-brand-200 dark:border-brand-700 bg-brand-50/60 dark:bg-brand-600/15 text-brand-700 dark:text-brand-100 font-semibold hover:bg-brand-100/70 dark:hover:bg-brand-600/25 transition"
          >
            Salon Demo (StyleCraft)
            <ArrowRight className="h-4 w-4" />
          </Link>
          <Link
            to="/display/citycare-diagnostics"
            className="inline-flex items-center gap-2 px-6 py-3 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 font-semibold hover:bg-slate-50 dark:hover:bg-slate-800 transition"
          >
            <Monitor className="h-4 w-4" />
            Live Display Screen
          </Link>
        </div>

        <div className="mt-16 grid gap-6 md:grid-cols-3 text-left">
          <div className="p-6 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
            <Bell className="h-6 w-6 text-brand-600 mb-3" />
            <h3 className="font-bold text-lg">Dynamic Return Alerts</h3>
            <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">
              Multi-stage alerts (30, 15, 5 min) adapt in real time to counter speed and never
              auto-cancel on ETA expiry.
            </p>
          </div>
          <div className="p-6 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
            <Users className="h-6 w-6 text-brand-600 mb-3" />
            <h3 className="font-bold text-lg">Two-Step Arrival & Grace</h3>
            <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">
              Customers tap &ldquo;I&apos;m on my way&rdquo; and &ldquo;I&apos;ve arrived&rdquo;.
              Fair grace periods and one-tap tail rejoin keep queues moving.
            </p>
          </div>
          <div className="p-6 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900">
            <QrCode className="h-6 w-6 text-brand-600 mb-3" />
            <h3 className="font-bold text-lg">Zero-Login QR & Privacy</h3>
            <p className="mt-1.5 text-sm text-slate-600 dark:text-slate-400">
              Customers join in seconds with random UUID tracking links. Waiting-room screens
              never expose names or phone numbers.
            </p>
          </div>
        </div>

        <div className="mt-10 inline-flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
          <ShieldCheck className="h-4 w-4 text-emerald-500" />
          Concurrency-safe token dispatch powered by PostgreSQL row-level locking
        </div>
      </section>
    </div>
  );
}
