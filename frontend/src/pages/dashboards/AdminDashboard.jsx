import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Activity, Building2, ClipboardList, Settings, ShieldCheck, Users } from "lucide-react";
import { fetchAdminUsers, fetchAuditLogs, fetchDashboardSummary, fetchProperties, getErrorMessage } from "../../api/client";
import { EmptyState, ErrorBanner, LoadingState } from "../../components/States";

export default function AdminDashboard({ user }) {
  const [summary, setSummary] = useState(null);
  const [users, setUsers] = useState([]);
  const [properties, setProperties] = useState([]);
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      fetchDashboardSummary(),
      fetchAdminUsers().catch(() => []),
      fetchProperties().catch(() => []),
      fetchAuditLogs(8).catch(() => []),
    ])
      .then(([s, u, p, l]) => {
        setSummary(s);
        setUsers(u);
        setProperties(p);
        setLogs(l);
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingState message="Loading administrator overview..." />;

  const roleCounts = users.reduce((acc, u) => {
    acc[u.role] = (acc[u.role] || 0) + 1;
    return acc;
  }, {});

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3 pb-4 border-b border-[#E2E8F0] dark:border-[#334155]">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#285B91] dark:text-blue-400">
            Administration Console
          </span>
          <h1 className="text-xl font-semibold mt-0.5">Platform Overview — {user.full_name}</h1>
          <p className="text-sm text-muted">Manage users, RBAC roles, property assignments, and platform audit logs.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/admin/users" className="btn-primary"><Users className="w-4 h-4" /> Users & Assignments</Link>
          <Link to="/properties" className="btn-secondary"><Building2 className="w-4 h-4" /> Properties</Link>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex items-center justify-between">
            Total Users <Users className="w-4 h-4 text-[#285B91]" />
          </div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{users.length}</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex items-center justify-between">
            Active Users <ShieldCheck className="w-4 h-4 text-[#15803D]" />
          </div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{users.filter((u) => u.is_active).length}</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex items-center justify-between">
            Properties <Building2 className="w-4 h-4 text-[#285B91]" />
          </div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{summary?.total_properties ?? properties.length}</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex items-center justify-between">
            Active Investigations <ClipboardList className="w-4 h-4 text-[#D97706]" />
          </div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{summary?.active_investigations ?? 0}</div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="card p-5 space-y-3">
          <h2 className="text-sm font-semibold">Users by Role</h2>
          <div className="space-y-2 text-sm">
            {["ADMINISTRATOR", "REVIEWER", "PROPERTY_OWNER", "INSPECTOR", "TENANT"].map((r) => (
              <div key={r} className="flex items-center justify-between py-1.5 border-b border-[#E2E8F0] dark:border-[#334155] last:border-0">
                <span className="text-xs font-medium">{r.replace(/_/g, " ")}</span>
                <span className="font-semibold tabular-nums">{roleCounts[r] || 0}</span>
              </div>
            ))}
          </div>
          <Link to="/settings" className="btn-secondary w-full !text-xs mt-2">
            <Settings className="w-3.5 h-3.5" /> System Health & Config
          </Link>
        </div>

        <div className="card p-5 lg:col-span-2">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold inline-flex items-center gap-1.5">
              <Activity className="w-4 h-4 text-[#285B91]" /> Recent Administrative & System Activity
            </h2>
            <Link to="/activity" className="text-xs text-[#285B91] dark:text-blue-400 hover:underline">View all →</Link>
          </div>
          {logs.length === 0 ? (
            <EmptyState title="No audit logs yet" />
          ) : (
            <div className="divide-y divide-[#E2E8F0] dark:divide-[#334155]">
              {logs.map((l) => (
                <div key={l.id} className="py-2 flex items-start justify-between gap-3 text-xs">
                  <div>
                    <div className="font-medium">{l.message}</div>
                    <div className="text-muted mt-0.5">{l.action} · {l.user_email || "System"}</div>
                  </div>
                  <span className="text-muted whitespace-nowrap">{new Date(l.created_at).toLocaleString()}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
