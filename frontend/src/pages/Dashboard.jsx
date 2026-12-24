import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowRight,
  Building2,
  ClipboardList,
  Clock,
  Eye,
  FileCheck2,
  FolderOpen,
  Lightbulb,
} from "lucide-react";
import { fetchDashboardSummary, getErrorMessage } from "../api/client";
import { useAuth } from "../context/AuthContext";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../components/States";

export default function Dashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    fetchDashboardSummary()
      .then((res) => {
        if (active) setData(res);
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

  if (loading) return <LoadingState message="Loading authorised investigation metrics..." />;

  const kpis = data
    ? [
        { label: "Accessible Properties", value: data.total_properties, icon: Building2, color: "text-[#2563EB] bg-[#EFF6FF] dark:bg-blue-950/50 dark:text-[#3B82F6]" },
        { label: "Active Investigations", value: data.active_investigations, icon: FileCheck2, color: "text-emerald-600 bg-emerald-50 dark:bg-emerald-950/40 dark:text-emerald-400" },
        { label: "Evidence Collected", value: data.total_evidence, icon: FolderOpen, color: "text-sky-600 bg-sky-50 dark:bg-sky-950/40 dark:text-sky-400" },
        { label: "Pending Evidence Reviews", value: data.pending_evidence_reviews ?? 0, icon: Eye, color: "text-amber-600 bg-amber-50 dark:bg-amber-950/40 dark:text-amber-400" },
        { label: "Contradictions Open", value: data.contradictions_requiring_review ?? data.detected_contradictions, icon: AlertTriangle, color: "text-rose-600 bg-rose-50 dark:bg-rose-950/40 dark:text-rose-400" },
        { label: "Unverified / Contested Events", value: data.unresolved_claims, icon: ClipboardList, color: "text-orange-600 bg-orange-50 dark:bg-orange-950/40 dark:text-orange-400" },
        { label: "High-Uncertainty Events", value: data.high_uncertainty_events ?? 0, icon: Clock, color: "text-rose-600 bg-rose-50 dark:bg-rose-950/40 dark:text-rose-400" },
        { label: "Evidence Recommendations", value: data.recommendations_count, icon: Lightbulb, color: "text-indigo-600 bg-indigo-50 dark:bg-indigo-950/40 dark:text-indigo-400" },
      ]
    : [];

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold">Investigation Overview</h2>
          <p className="text-sm text-muted">
            Signed in as <strong>{user?.full_name}</strong> ({user?.role?.replace(/_/g, " ")}). Metrics reflect only your authorised properties.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/evidence/upload" className="btn-secondary">Upload Evidence</Link>
          <Link to="/analysis" className="btn-primary">Open Analysis Workspace</Link>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      {/* Investigation KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {kpis.map((item) => {
          const Icon = item.icon;
          return (
            <div key={item.label} className="card p-4 flex items-center justify-between gap-3">
              <div>
                <p className="text-[11px] font-medium text-muted uppercase tracking-wide">{item.label}</p>
                <p className="text-2xl font-bold mt-1">{item.value}</p>
              </div>
              <div className={`w-10 h-10 rounded-lg flex items-center justify-center shrink-0 ${item.color}`}>
                <Icon className="w-5 h-5" />
              </div>
            </div>
          );
        })}
      </div>

      {/* Recent Evidence & Activity */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-sm font-semibold">Recent Evidence Submissions</h3>
            <Link to="/evidence" className="text-xs font-medium text-[#2563EB] dark:text-[#3B82F6] hover:underline flex items-center gap-1">
              View all <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
          {!data?.recent_evidence?.length ? (
            <EmptyState title="No evidence accessible" description="Evidence submitted to your authorised properties appears here." />
          ) : (
            <div className="divide-y divide-[#E2E8F0] dark:divide-[#30404F]">
              {data.recent_evidence.map((ev) => (
                <div key={ev.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <div className="text-sm font-medium truncate">
                      <span className="font-mono text-xs text-[#2563EB] dark:text-[#3B82F6] mr-1.5">{ev.evidence_code}</span>
                      {ev.original_filename}
                    </div>
                    <div className="text-xs text-muted">
                      {ev.evidence_category} · {ev.source_stakeholder} ·{" "}
                      {ev.date_label || ev.claimed_event_date || "Unknown date"}
                    </div>
                  </div>
                  <StatusBadge value={ev.processing_status} />
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5">
          <h3 className="text-sm font-semibold mb-4">Recent Investigation Activity</h3>
          {!data?.recent_activity?.length ? (
            <EmptyState title="No activity logged yet" description="Actions, reviews, and DAPCR runs are recorded in the audit log." />
          ) : (
            <div className="divide-y divide-[#E2E8F0] dark:divide-[#30404F]">
              {data.recent_activity.map((log) => (
                <div key={log.id} className="py-2.5">
                  <p className="text-sm">{log.message}</p>
                  <p className="text-[11px] text-muted mt-0.5">
                    {log.action.replace(/_/g, " ")}
                    {log.user_email ? ` · ${log.user_email}` : ""}
                    {" · "}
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
