import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, ClipboardCheck, Clock, Eye, FileSearch, FileText, Lightbulb } from "lucide-react";
import { fetchDashboardSummary, fetchInspections, fetchInvestigations, getErrorMessage } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../../components/States";

export default function ReviewerDashboard({ user }) {
  const [summary, setSummary] = useState(null);
  const [investigations, setInvestigations] = useState([]);
  const [inspections, setInspections] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      fetchDashboardSummary(),
      fetchInvestigations().catch(() => []),
      fetchInspections().catch(() => []),
    ])
      .then(([s, invs, ins]) => {
        setSummary(s);
        setInvestigations(invs);
        setInspections(ins);
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingState message="Loading reviewer command centre..." />;

  const awaitingInspectionReview = inspections.filter((i) =>
    ["SUBMITTED", "UNDER_REVIEW"].includes(i.status)
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3 pb-4 border-b border-[#E2E8F0] dark:border-[#334155]">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#285B91] dark:text-blue-400">
            Reviewer / Manager Workspace
          </span>
          <h1 className="text-xl font-semibold mt-0.5">Investigation Review Queue</h1>
          <p className="text-sm text-muted">Examine evidence, resolve contradictions, validate field inspections, and run DAPCR.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/analysis" className="btn-primary"><FileSearch className="w-4 h-4" /> DAPCR Analysis</Link>
          <Link to="/reports" className="btn-secondary"><FileText className="w-4 h-4" /> Dispute Reports</Link>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3.5">
        <Link to="/evidence" className="card p-4 hover:border-[#285B91]">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Pending Reviews <Eye className="w-4 h-4 text-[#D97706]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{summary?.pending_evidence_reviews ?? 0}</div>
        </Link>
        <Link to="/analysis?tab=contradictions" className="card p-4 hover:border-[#DC2626]">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Contradictions <AlertTriangle className="w-4 h-4 text-[#DC2626]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums text-[#DC2626]">{summary?.contradictions_requiring_review ?? 0}</div>
        </Link>
        <Link to="/timeline" className="card p-4 hover:border-[#285B91]">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Unverified Events <Clock className="w-4 h-4 text-[#D97706]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{summary?.unresolved_claims ?? 0}</div>
        </Link>
        <Link to="/inspections" className="card p-4 hover:border-[#285B91]">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Inspections Due <ClipboardCheck className="w-4 h-4 text-[#285B91]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{awaitingInspectionReview.length}</div>
        </Link>
        <Link to="/analysis?tab=recommendations" className="card p-4 hover:border-[#285B91]">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Recommendations <Lightbulb className="w-4 h-4 text-[#15803D]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{summary?.recommendations_count ?? 0}</div>
        </Link>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-5 space-y-3">
          <h2 className="text-sm font-semibold">Assigned Investigations ({investigations.length})</h2>
          {investigations.length === 0 ? (
            <EmptyState title="No investigations assigned" />
          ) : (
            <div className="divide-y divide-[#E2E8F0] dark:divide-[#334155]">
              {investigations.map((inv) => (
                <div key={inv.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div>
                    <div className="text-sm font-medium">{inv.title}</div>
                    <div className="text-xs font-mono text-muted">{inv.investigation_code}</div>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge value={inv.status} />
                    <Link
                      to={`/analysis?propertyId=${inv.property_id}&investigationId=${inv.id}`}
                      className="btn-secondary !px-2.5 !py-1 !text-xs"
                    >
                      Analyse
                    </Link>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold">Submitted Inspections Awaiting Review</h2>
            <Link to="/inspections" className="text-xs text-[#285B91] dark:text-blue-400 hover:underline">Open queue →</Link>
          </div>
          {awaitingInspectionReview.length === 0 ? (
            <EmptyState title="No inspections pending review" description="Submitted inspector reports appear here for validation." />
          ) : (
            <div className="divide-y divide-[#E2E8F0] dark:divide-[#334155]">
              {awaitingInspectionReview.map((i) => (
                <div key={i.id} className="py-2.5 flex items-center justify-between gap-3">
                  <div>
                    <div className="text-sm font-medium">{i.title}</div>
                    <div className="text-xs text-muted">{i.inspection_code} · {i.inspector_email}</div>
                  </div>
                  <StatusBadge value={i.status} />
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
