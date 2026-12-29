import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { AlertCircle, CheckCircle2, ClipboardList, FileEdit, Send, Upload } from "lucide-react";
import { fetchInspections, getErrorMessage } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../../components/States";

export default function InspectorDashboard({ user }) {
  const [inspections, setInspections] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchInspections()
      .then(setInspections)
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingState message="Loading field inspection schedule..." />;

  const countBy = (statuses) => inspections.filter((i) => statuses.includes(i.status)).length;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3 pb-4 border-b border-[#E2E8F0] dark:border-[#334155]">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#285B91] dark:text-blue-400">
            Field Inspection Operations
          </span>
          <h1 className="text-xl font-semibold mt-0.5">My Assigned Inspections — {user.full_name}</h1>
          <p className="text-sm text-muted">Complete checklists, record observations, upload photographs, save drafts, and submit for review.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/inspections" className="btn-primary"><ClipboardList className="w-4 h-4" /> Open Inspections</Link>
          <Link to="/evidence/upload" className="btn-secondary"><Upload className="w-4 h-4" /> Upload Evidence</Link>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Assigned <ClipboardList className="w-4 h-4 text-[#285B91]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{countBy(["ASSIGNED", "IN_PROGRESS"])}</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Drafts <FileEdit className="w-4 h-4 text-[#D97706]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{countBy(["DRAFT"])}</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Revision Requested <AlertCircle className="w-4 h-4 text-[#DC2626]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums text-[#DC2626]">{countBy(["REVISION_REQUIRED"])}</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Submitted / Complete <CheckCircle2 className="w-4 h-4 text-[#15803D]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{countBy(["SUBMITTED", "UNDER_REVIEW", "ACCEPTED", "COMPLETED"])}</div>
        </div>
      </div>

      <div className="card overflow-hidden">
        <div className="px-5 py-3.5 border-b border-[#E2E8F0] dark:border-[#334155]">
          <h2 className="text-sm font-semibold">Inspection Queue ({inspections.length})</h2>
        </div>
        {inspections.length === 0 ? (
          <div className="p-5">
            <EmptyState title="No inspections assigned to you yet" description="Assigned field inspections will appear here with checklists and upload tools." />
          </div>
        ) : (
          <div className="divide-y divide-[#E2E8F0] dark:divide-[#334155]">
            {inspections.map((ins) => (
              <div key={ins.id} className="p-4 flex flex-wrap items-center justify-between gap-3 hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                <div>
                  <div className="font-mono text-xs font-semibold text-[#285B91] dark:text-blue-400">{ins.inspection_code}</div>
                  <div className="text-sm font-medium mt-0.5">{ins.title}</div>
                  <div className="text-xs text-muted">{ins.property_name || `Property #${ins.property_id}`}</div>
                </div>
                <div className="flex items-center gap-2.5">
                  <StatusBadge value={ins.status} />
                  <Link to="/inspections" className="btn-primary !px-3 !py-1.5 !text-xs">
                    <Send className="w-3.5 h-3.5" /> Open Workspace
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
