import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Building2,
  ClipboardList,
  Clock,
  Eye,
  FileText,
  FolderOpen,
  Plus,
  Upload,
} from "lucide-react";
import {
  fetchDashboardSummary,
  fetchInvestigations,
  fetchProperties,
  getErrorMessage,
} from "../api/client";
import { useAuth } from "../context/AuthContext";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../components/States";

export default function Dashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [investigations, setInvestigations] = useState([]);
  const [properties, setProperties] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    Promise.all([
      fetchDashboardSummary(),
      fetchInvestigations().catch(() => []),
      fetchProperties().catch(() => []),
    ])
      .then(([summary, invs, props]) => {
        if (!active) return;
        setData(summary);
        setInvestigations(invs);
        setProperties(props);
      })
      .catch((err) => {
        if (active) setError(getErrorMessage(err, "Failed to load dashboard metrics."));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  if (loading) return <LoadingState message="Loading operational dashboard..." />;

  const propById = Object.fromEntries(properties.map((p) => [p.id, p]));
  const todayStr = new Date().toLocaleDateString(undefined, {
    weekday: "long",
    year: "numeric",
    month: "long",
    day: "numeric",
  });

  const kpis = data
    ? [
        { label: "Total Properties", value: data.total_properties, icon: Building2, tone: "text-[#285B91]" },
        { label: "Active Investigations", value: data.active_investigations, icon: ClipboardList, tone: "text-[#15803D]" },
        { label: "Evidence Records", value: data.total_evidence, icon: FolderOpen, tone: "text-[#285B91]" },
        { label: "Pending Reviews", value: data.pending_evidence_reviews ?? 0, icon: Eye, tone: "text-[#D97706]" },
        { label: "Open Contradictions", value: data.contradictions_requiring_review ?? data.detected_contradictions, icon: AlertTriangle, tone: "text-[#DC2626]" },
        { label: "Unverified Events", value: data.unresolved_claims, icon: Clock, tone: "text-[#D97706]" },
      ]
    : [];

  const statusBreakdown = Object.entries(data?.event_status_breakdown || {});
  const categoryBreakdown = Object.entries(data?.evidence_category_breakdown || {});

  return (
    <div className="space-y-6">
      {/* Section A — Page Header */}
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3 pb-4 border-b border-[#E2E8F0] dark:border-[#334155]">
        <div>
          <p className="text-xs font-medium text-muted uppercase tracking-wider">{todayStr}</p>
          <h1 className="text-xl font-semibold text-[#1E293B] dark:text-white mt-0.5">
            Welcome back, {user?.full_name}
          </h1>
          <p className="text-sm text-muted">
            Operational overview for role{" "}
            <span className="font-medium text-[#285B91] dark:text-blue-400">
              {user?.role?.replace(/_/g, " ")}
            </span>
            . All metrics reflect live authorised database records.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/evidence/upload" className="btn-secondary">
            <Upload className="w-4 h-4" /> Upload Evidence
          </Link>
          <Link to="/investigations" className="btn-primary">
            <Plus className="w-4 h-4" /> Investigations
          </Link>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      {/* Section B — Key Metrics */}
      <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-6 gap-3.5">
        {kpis.map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.label} className="card p-4">
              <div className="flex items-center justify-between text-muted mb-2">
                <span className="text-[11px] font-medium uppercase tracking-wide">{item.label}</span>
                <Icon className={`w-4 h-4 shrink-0 ${item.tone}`} />
              </div>
              <div className="text-2xl font-bold tabular-nums">{item.value}</div>
            </div>
          );
        })}
      </div>

      {/* Section C — Investigation & Evidence Breakdown */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-5">
          <h2 className="text-sm font-semibold mb-1">Reconstructed Event Status Distribution</h2>
          <p className="text-xs text-muted mb-4">Live DAPCR event support classification</p>
          {statusBreakdown.length === 0 ? (
            <EmptyState title="No analysed events" description="Run DAPCR analysis on a property to populate status metrics." />
          ) : (
            <div className="space-y-3">
              {statusBreakdown.map(([status, count]) => {
                const total = Math.max(1, statusBreakdown.reduce((acc, [, n]) => acc + n, 0));
                const pct = Math.round((count / total) * 100);
                const barColor =
                  status === "SUPPORTED"
                    ? "bg-[#15803D]"
                    : status === "CONTRADICTED"
                    ? "bg-[#DC2626]"
                    : status === "PARTIALLY_SUPPORTED"
                    ? "bg-[#D97706]"
                    : "bg-slate-500";
                return (
                  <div key={status} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium">{status.replace(/_/g, " ")}</span>
                      <span className="text-muted tabular-nums">
                        {count} ({pct}%)
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-700 overflow-hidden">
                      <div className={`h-full rounded-full ${barColor}`} style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        <div className="card p-5">
          <h2 className="text-sm font-semibold mb-1">Evidence Inventory by Category</h2>
          <p className="text-xs text-muted mb-4">Submitted files grouped by evidence type</p>
          {categoryBreakdown.length === 0 ? (
            <EmptyState title="No evidence uploaded" description="Upload documents or photographs to view category counts." />
          ) : (
            <div className="space-y-3">
              {categoryBreakdown.map(([category, count]) => {
                const total = Math.max(1, categoryBreakdown.reduce((acc, [, n]) => acc + n, 0));
                const pct = Math.round((count / total) * 100);
                return (
                  <div key={category} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-medium">{category}</span>
                      <span className="text-muted tabular-nums">
                        {count} ({pct}%)
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-slate-100 dark:bg-slate-700 overflow-hidden">
                      <div className="h-full rounded-full bg-[#285B91]" style={{ width: `${pct}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Section D — Recent Investigations Table */}
      <div className="card overflow-hidden">
        <div className="px-5 py-4 border-b border-[#E2E8F0] dark:border-[#334155] flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold">Recent Investigations</h2>
            <p className="text-xs text-muted">Active property condition disputes within your access scope</p>
          </div>
          <Link to="/investigations" className="text-xs font-medium text-[#285B91] dark:text-blue-400 hover:underline inline-flex items-center gap-1">
            View all <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>
        {investigations.length === 0 ? (
          <div className="p-5">
            <EmptyState title="No investigations found" description="Create an investigation from the Investigations page." />
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 border-b border-[#E2E8F0] dark:border-[#334155]">
                <tr className="text-left text-xs font-medium text-muted uppercase tracking-wide">
                  <th className="py-2.5 px-4">Reference</th>
                  <th className="py-2.5 px-4">Property</th>
                  <th className="py-2.5 px-4">Title</th>
                  <th className="py-2.5 px-4">Evidence</th>
                  <th className="py-2.5 px-4">Contradictions</th>
                  <th className="py-2.5 px-4">Status</th>
                  <th className="py-2.5 px-4">Updated</th>
                  <th className="py-2.5 px-4 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0] dark:divide-[#334155]">
                {investigations.slice(0, 6).map((inv) => {
                  const p = propById[inv.property_id];
                  return (
                    <tr key={inv.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                      <td className="py-3 px-4 font-mono text-xs font-semibold text-[#285B91] dark:text-blue-400">
                        {inv.investigation_code || `INV-${inv.id}`}
                      </td>
                      <td className="py-3 px-4 text-xs font-medium">{p?.name || `Property #${inv.property_id}`}</td>
                      <td className="py-3 px-4 font-medium">{inv.title}</td>
                      <td className="py-3 px-4 tabular-nums">{p?.evidence_count ?? "—"}</td>
                      <td className="py-3 px-4 tabular-nums text-[#DC2626] font-medium">
                        {p?.contradiction_count ?? "—"}
                      </td>
                      <td className="py-3 px-4"><StatusBadge value={inv.status} /></td>
                      <td className="py-3 px-4 text-xs text-muted">
                        {new Date(inv.updated_at).toLocaleDateString()}
                      </td>
                      <td className="py-3 px-4 text-right">
                        <Link
                          to={`/properties/${inv.property_id}`}
                          className="text-xs font-medium text-[#285B91] dark:text-blue-400 hover:underline"
                        >
                          Open →
                        </Link>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Section E — Pending Actions & Recent Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-5">
          <h2 className="text-sm font-semibold mb-3">Pending Actions</h2>
          <div className="space-y-2.5 text-sm">
            <Link
              to="/evidence"
              className="flex items-center justify-between p-3 rounded-md border border-[#E2E8F0] dark:border-[#334155] hover:bg-slate-50 dark:hover:bg-slate-800/50"
            >
              <span className="inline-flex items-center gap-2.5">
                <Eye className="w-4 h-4 text-[#D97706]" />
                Evidence awaiting human review
              </span>
              <span className="font-semibold tabular-nums">{data?.pending_evidence_reviews ?? 0}</span>
            </Link>
            <Link
              to="/analysis?tab=contradictions"
              className="flex items-center justify-between p-3 rounded-md border border-[#E2E8F0] dark:border-[#334155] hover:bg-slate-50 dark:hover:bg-slate-800/50"
            >
              <span className="inline-flex items-center gap-2.5">
                <AlertTriangle className="w-4 h-4 text-[#DC2626]" />
                Contradictions requiring review
              </span>
              <span className="font-semibold tabular-nums">
                {data?.contradictions_requiring_review ?? data?.detected_contradictions ?? 0}
              </span>
            </Link>
            <Link
              to="/analysis?tab=recommendations"
              className="flex items-center justify-between p-3 rounded-md border border-[#E2E8F0] dark:border-[#334155] hover:bg-slate-50 dark:hover:bg-slate-800/50"
            >
              <span className="inline-flex items-center gap-2.5">
                <FileText className="w-4 h-4 text-[#285B91]" />
                Outstanding evidence recommendations
              </span>
              <span className="font-semibold tabular-nums">{data?.recommendations_count ?? 0}</span>
            </Link>
          </div>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between mb-3">
            <h2 className="text-sm font-semibold">Recent Activity</h2>
            <Link to="/activity" className="text-xs font-medium text-[#285B91] dark:text-blue-400 hover:underline">
              Full log →
            </Link>
          </div>
          {!data?.recent_activity?.length ? (
            <EmptyState title="No recent activity" description="Audit entries appear here as users interact with the system." />
          ) : (
            <div className="divide-y divide-[#E2E8F0] dark:divide-[#334155]">
              {data.recent_activity.slice(0, 5).map((log) => (
                <div key={log.id} className="py-2.5">
                  <p className="text-xs font-medium">{log.message}</p>
                  <p className="text-[11px] text-muted mt-0.5">
                    {log.action.replace(/_/g, " ")}
                    {log.user_email ? ` · ${log.user_email}` : ""} ·{" "}
                    {new Date(log.created_at).toLocaleString()}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
