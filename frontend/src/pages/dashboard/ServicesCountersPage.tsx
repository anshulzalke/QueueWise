import { FormEvent, useEffect, useState } from "react";
import { Plus, Power, Trash2, UserPlus } from "lucide-react";
import { createStaff, listStaff, updateStaff } from "../../api/auth";
import {
  createCounter,
  createService,
  deleteCounter,
  deleteService,
  listCounters,
  listServices,
  toggleCounter,
  updateService,
} from "../../api/business";
import { getApiErrorMessage } from "../../api/client";
import { Spinner } from "../../components/ui/Spinner";
import { useAuth } from "../../context/AuthContext";
import type { Counter, Service, User, UserRole } from "../../types";

export function ServicesCountersPage() {
  const { user } = useAuth();
  const isOwner = user?.role === "OWNER";

  const [services, setServices] = useState<Service[]>([]);
  const [counters, setCounters] = useState<Counter[]>([]);
  const [staffList, setStaffList] = useState<User[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // Service form state
  const [svcName, setSvcName] = useState("");
  const [svcPrefix, setSvcPrefix] = useState("");
  const [svcAvg, setSvcAvg] = useState(10);

  // Counter form state
  const [ctrName, setCtrName] = useState("");
  const [ctrServiceId, setCtrServiceId] = useState<string>("");
  const [ctrStaffId, setCtrStaffId] = useState<string>("");

  // Staff form state
  const [staffName, setStaffName] = useState("");
  const [staffEmail, setStaffEmail] = useState("");
  const [staffPassword, setStaffPassword] = useState("");
  const [staffRole, setStaffRole] = useState<UserRole>("STAFF");

  const loadAll = async () => {
    setLoading(true);
    setError(null);
    try {
      const [svcData, ctrData, stfData] = await Promise.all([
        listServices(),
        listCounters(),
        listStaff(),
      ]);
      setServices(svcData);
      setCounters(ctrData);
      setStaffList(stfData);
    } catch (err) {
      setError(getApiErrorMessage(err, "Failed to load configuration"));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    void loadAll();
  }, []);

  const handleCreateService = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const created = await createService({
        name: svcName,
        code_prefix: svcPrefix,
        avg_service_minutes: svcAvg,
        is_active: true,
      });
      setServices((prev) => [...prev, created]);
      setSvcName("");
      setSvcPrefix("");
      setSvcAvg(10);
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not create service"));
    }
  };

  const handleToggleService = async (svc: Service) => {
    setError(null);
    try {
      const updated = await updateService(svc.id, { is_active: !svc.is_active });
      setServices((prev) => prev.map((item) => (item.id === svc.id ? updated : item)));
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not update service"));
    }
  };

  const handleDeleteService = async (svcId: number) => {
    setError(null);
    try {
      await deleteService(svcId);
      await loadAll();
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not delete service"));
    }
  };

  const handleCreateCounter = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const created = await createCounter({
        name: ctrName,
        service_id: ctrServiceId ? Number(ctrServiceId) : null,
        assigned_staff_id: ctrStaffId ? Number(ctrStaffId) : null,
        is_active: true,
      });
      setCounters((prev) => [...prev, created]);
      setCtrName("");
      setCtrServiceId("");
      setCtrStaffId("");
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not create counter"));
    }
  };

  const handleToggleCounter = async (ctrId: number) => {
    setError(null);
    try {
      const updated = await toggleCounter(ctrId);
      setCounters((prev) => prev.map((item) => (item.id === ctrId ? updated : item)));
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not toggle counter"));
    }
  };

  const handleDeleteCounter = async (ctrId: number) => {
    setError(null);
    try {
      await deleteCounter(ctrId);
      setCounters((prev) => prev.filter((item) => item.id !== ctrId));
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not delete counter"));
    }
  };

  const handleCreateStaff = async (e: FormEvent) => {
    e.preventDefault();
    setError(null);
    try {
      const created = await createStaff({
        name: staffName,
        email: staffEmail,
        password: staffPassword,
        role: staffRole,
      });
      setStaffList((prev) => [...prev, created]);
      setStaffName("");
      setStaffEmail("");
      setStaffPassword("");
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not create staff user"));
    }
  };

  const handleToggleStaff = async (member: User) => {
    setError(null);
    try {
      const updated = await updateStaff(member.id, { is_active: !member.is_active });
      setStaffList((prev) => prev.map((u) => (u.id === member.id ? updated : u)));
    } catch (err) {
      setError(getApiErrorMessage(err, "Could not update staff member"));
    }
  };

  if (loading) return <Spinner label="Loading services & counters..." />;

  return (
    <div className="space-y-8">
      <div>
        <h1 className="text-2xl font-bold">Services, Counters & Staff</h1>
        <p className="text-sm text-slate-500 dark:text-slate-400 mt-1">
          Configure queues, token prefixes, service times, and active service counters.
        </p>
      </div>

      {error && (
        <div className="rounded-lg bg-rose-50 dark:bg-rose-950/60 border border-rose-200 dark:border-rose-900 px-4 py-3 text-sm text-rose-700 dark:text-rose-300">
          {error}
        </div>
      )}

      {/* Services Section */}
      <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6">
        <h2 className="text-lg font-bold mb-4">Services</h2>

        {isOwner && (
          <form onSubmit={handleCreateService} className="grid gap-3 md:grid-cols-4 mb-6">
            <input
              type="text"
              required
              placeholder="Service name (e.g. Blood Lab)"
              value={svcName}
              onChange={(e) => setSvcName(e.target.value)}
              className="md:col-span-2 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <input
              type="text"
              required
              maxLength={10}
              placeholder="Prefix (e.g. L)"
              value={svcPrefix}
              onChange={(e) => setSvcPrefix(e.target.value.toUpperCase())}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <div className="flex gap-2">
              <input
                type="number"
                required
                min={1}
                max={240}
                value={svcAvg}
                onChange={(e) => setSvcAvg(Number(e.target.value))}
                title="Default minutes per token"
                className="w-24 rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="flex-1 inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold px-3 py-2"
              >
                <Plus className="h-4 w-4" /> Add
              </button>
            </div>
          </form>
        )}

        {services.length === 0 ? (
          <p className="text-sm text-slate-500">No services configured yet.</p>
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {services.map((svc) => (
              <div key={svc.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <span className="inline-flex items-center justify-center h-9 w-12 rounded-lg bg-brand-50 dark:bg-brand-600/20 text-brand-700 dark:text-brand-100 font-mono font-bold text-sm">
                    {svc.code_prefix}
                  </span>
                  <div>
                    <p className="font-semibold text-sm">{svc.name}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Default duration: {svc.avg_service_minutes} min
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2.5 py-0.5 rounded-full text-xs font-medium ${
                      svc.is_active
                        ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                        : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                    }`}
                  >
                    {svc.is_active ? "Active" : "Inactive"}
                  </span>
                  {isOwner && (
                    <>
                      <button
                        type="button"
                        onClick={() => handleToggleService(svc)}
                        className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
                        title={svc.is_active ? "Deactivate" : "Activate"}
                      >
                        <Power className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDeleteService(svc.id)}
                        className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                        title="Delete"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Counters Section */}
      <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6">
        <h2 className="text-lg font-bold mb-4">Counters</h2>

        {isOwner && (
          <form onSubmit={handleCreateCounter} className="grid gap-3 md:grid-cols-4 mb-6">
            <input
              type="text"
              required
              placeholder="Counter name (e.g. Desk 1)"
              value={ctrName}
              onChange={(e) => setCtrName(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <select
              value={ctrServiceId}
              onChange={(e) => setCtrServiceId(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              <option value="">Any Service</option>
              {services.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.name} ({s.code_prefix})
                </option>
              ))}
            </select>
            <select
              value={ctrStaffId}
              onChange={(e) => setCtrStaffId(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              <option value="">Unassigned Staff</option>
              {staffList.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name} ({u.role})
                </option>
              ))}
            </select>
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold px-3 py-2"
            >
              <Plus className="h-4 w-4" /> Add Counter
            </button>
          </form>
        )}

        {counters.length === 0 ? (
          <p className="text-sm text-slate-500">No counters configured yet.</p>
        ) : (
          <div className="divide-y divide-slate-200 dark:divide-slate-800">
            {counters.map((ctr) => {
              const svc = services.find((s) => s.id === ctr.service_id);
              const staff = staffList.find((u) => u.id === ctr.assigned_staff_id);
              return (
                <div key={ctr.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="font-semibold text-sm">{ctr.name}</p>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      Service: {svc ? svc.name : "Any"} · Staff:{" "}
                      {staff ? staff.name : "Unassigned"}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span
                      className={`px-2.5 py-0.5 rounded-full text-xs font-medium ${
                        ctr.is_active
                          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                          : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                      }`}
                    >
                      {ctr.is_active ? "Active" : "Paused"}
                    </span>
                    <button
                      type="button"
                      onClick={() => handleToggleCounter(ctr.id)}
                      className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
                      title="Toggle counter active status"
                    >
                      <Power className="h-4 w-4" />
                    </button>
                    {isOwner && (
                      <button
                        type="button"
                        onClick={() => handleDeleteCounter(ctr.id)}
                        className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                        title="Delete counter"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </section>

      {/* Staff Section */}
      <section className="rounded-2xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-6">
        <h2 className="text-lg font-bold mb-4">Team Members</h2>

        {isOwner && (
          <form onSubmit={handleCreateStaff} className="grid gap-3 md:grid-cols-5 mb-6">
            <input
              type="text"
              required
              placeholder="Full name"
              value={staffName}
              onChange={(e) => setStaffName(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <input
              type="email"
              required
              placeholder="Email"
              value={staffEmail}
              onChange={(e) => setStaffEmail(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <input
              type="password"
              required
              minLength={8}
              placeholder="Password (8+ chars)"
              value={staffPassword}
              onChange={(e) => setStaffPassword(e.target.value)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            />
            <select
              value={staffRole}
              onChange={(e) => setStaffRole(e.target.value as UserRole)}
              className="rounded-lg border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-950 px-3 py-2 text-sm"
            >
              <option value="STAFF">STAFF</option>
              <option value="OWNER">OWNER</option>
            </select>
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-brand-600 hover:bg-brand-700 text-white text-sm font-semibold px-3 py-2"
            >
              <UserPlus className="h-4 w-4" /> Invite
            </button>
          </form>
        )}

        <div className="divide-y divide-slate-200 dark:divide-slate-800">
          {staffList.map((member) => (
            <div key={member.id} className="py-3 flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="font-semibold text-sm">{member.name}</p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  {member.email} · {member.role}
                </p>
              </div>
              <div className="flex items-center gap-2">
                <span
                  className={`px-2.5 py-0.5 rounded-full text-xs font-medium ${
                    member.is_active
                      ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                      : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                  }`}
                >
                  {member.is_active ? "Active" : "Disabled"}
                </span>
                {isOwner && member.id !== user?.id && (
                  <button
                    type="button"
                    onClick={() => handleToggleStaff(member)}
                    className="p-2 rounded-lg border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-800"
                    title={member.is_active ? "Disable account" : "Enable account"}
                  >
                    <Power className="h-4 w-4" />
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
