import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Building2, Clock, FileText, FolderOpen, Upload } from "lucide-react";
import { fetchAllEvidence, fetchProperties, getErrorMessage } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../../components/States";

export default function TenantDashboard({ user }) {
  const [properties, setProperties] = useState([]);
  const [evidence, setEvidence] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([fetchProperties(), fetchAllEvidence().catch(() => [])])
      .then(([p, ev]) => {
        setProperties(p);
        setEvidence(ev);
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingState message="Loading tenant portal..." />;

  const myProperty = properties[0];

  return (
    <div className="space-y-6">
      <div className="rounded-lg bg-[#172B45] text-white p-6 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-blue-300">
            Tenant Condition Portal
          </span>
          <h1 className="text-xl font-semibold mt-1">Hello, {user.full_name}</h1>
          <p className="text-sm text-slate-300 mt-1">
            Report property condition issues, submit photographs or statements, and track updates.
          </p>
        </div>
        <Link
          to={myProperty ? `/evidence/upload?propertyId=${myProperty.id}` : "/evidence/upload"}
          className="inline-flex items-center gap-2 rounded-md bg-white text-[#172B45] px-4 py-2.5 text-sm font-semibold hover:bg-slate-100 shrink-0"
        >
          <Upload className="w-4 h-4" /> Report a Condition
        </Link>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="card p-5 space-y-1">
          <div className="text-[11px] font-medium uppercase text-muted flex items-center gap-1.5">
            <Building2 className="w-3.5 h-3.5 text-[#285B91]" /> My Linked Property
          </div>
          {myProperty ? (
            <>
              <div className="text-sm font-semibold pt-1">{myProperty.name}</div>
              <div className="text-xs text-muted">{myProperty.address}</div>
            </>
          ) : (
            <p className="text-xs text-muted pt-1">Not yet assigned to a property.</p>
          )}
        </div>

        <Link to="/timeline" className="card p-5 hover:border-[#285B91] space-y-1">
          <div className="text-[11px] font-medium uppercase text-muted flex items-center gap-1.5">
            <Clock className="w-3.5 h-3.5 text-[#D97706]" /> Investigation Updates
          </div>
          <div className="text-sm font-semibold pt-1">View Timeline →</div>
          <div className="text-xs text-muted">Track permitted condition events</div>
        </Link>

        <Link to="/reports" className="card p-5 hover:border-[#285B91] space-y-1">
          <div className="text-[11px] font-medium uppercase text-muted flex items-center gap-1.5">
            <FileText className="w-3.5 h-3.5 text-[#15803D]" /> Authorised Reports
          </div>
          <div className="text-sm font-semibold pt-1">Open Reports →</div>
          <div className="text-xs text-muted">Download permitted PDF summaries</div>
        </Link>
      </div>

      <div className="card p-5 space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold inline-flex items-center gap-1.5">
            <FolderOpen className="w-4 h-4 text-[#285B91]" /> My Evidence Submissions ({evidence.length})
          </h2>
          <Link to="/evidence" className="text-xs text-[#285B91] dark:text-blue-400 hover:underline">View all →</Link>
        </div>
        {evidence.length === 0 ? (
          <EmptyState
            title="No submissions yet"
            description="Click 'Report a Condition' above to upload photographs, statements, or documents."
          />
        ) : (
          <div className="divide-y divide-[#E2E8F0] dark:divide-[#334155]">
            {evidence.slice(0, 6).map((ev) => (
              <div key={ev.id} className="py-2.5 flex items-center justify-between gap-3">
                <div>
                  <div className="text-sm font-medium">{ev.original_filename}</div>
                  <div className="text-xs text-muted">
                    {ev.evidence_category} · Event date: {ev.date_label || ev.claimed_event_date || "Unknown"}
                  </div>
                </div>
                <StatusBadge value={ev.processing_status} />
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
