import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Building2, FileText, FolderOpen, Upload } from "lucide-react";
import { fetchAllEvidence, fetchInvestigations, fetchProperties, getErrorMessage } from "../../api/client";
import StatusBadge from "../../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState } from "../../components/States";

export default function OwnerDashboard({ user }) {
  const [properties, setProperties] = useState([]);
  const [investigations, setInvestigations] = useState([]);
  const [evidence, setEvidence] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([
      fetchProperties(),
      fetchInvestigations().catch(() => []),
      fetchAllEvidence().catch(() => []),
    ])
      .then(([p, inv, ev]) => {
        setProperties(p);
        setInvestigations(inv);
        setEvidence(ev);
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingState message="Loading owner portfolio..." />;

  return (
    <div className="space-y-6">
      <div className="flex flex-col sm:flex-row sm:items-end sm:justify-between gap-3 pb-4 border-b border-[#E2E8F0] dark:border-[#334155]">
        <div>
          <span className="text-[11px] font-semibold uppercase tracking-wider text-[#285B91] dark:text-blue-400">
            Property Owner Portal
          </span>
          <h1 className="text-xl font-semibold mt-0.5">My Portfolio — {user.full_name}</h1>
          <p className="text-sm text-muted">Track linked properties, submit ownership-side records, and view authorised reports.</p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to="/evidence/upload" className="btn-primary"><Upload className="w-4 h-4" /> Submit Owner Evidence</Link>
          <Link to="/reports" className="btn-secondary"><FileText className="w-4 h-4" /> View Reports</Link>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Linked Properties <Building2 className="w-4 h-4 text-[#285B91]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{properties.length}</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Active Investigations <FileText className="w-4 h-4 text-[#D97706]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{investigations.length}</div>
        </div>
        <div className="card p-4">
          <div className="text-[11px] font-medium uppercase text-muted flex justify-between">Evidence Records <FolderOpen className="w-4 h-4 text-[#15803D]" /></div>
          <div className="text-2xl font-bold mt-2 tabular-nums">{evidence.length}</div>
        </div>
      </div>

      <div className="card p-5 space-y-3">
        <h2 className="text-sm font-semibold">My Linked Properties</h2>
        {properties.length === 0 ? (
          <EmptyState title="No properties linked to your account" description="Ask an Administrator to assign your property." />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
            {properties.map((p) => (
              <div key={p.id} className="rounded-lg border border-[#E2E8F0] dark:border-[#334155] p-4 flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <h3 className="text-sm font-semibold">{p.name}</h3>
                    <StatusBadge value={p.status} />
                  </div>
                  <p className="text-xs text-muted mt-0.5">{p.address}</p>
                </div>
                <div className="flex items-center justify-between text-xs pt-2 border-t border-[#E2E8F0] dark:border-[#334155]">
                  <span className="text-muted">{p.evidence_count ?? 0} evidence · {p.investigation_count ?? 0} investigations</span>
                  <Link to={`/properties/${p.id}`} className="text-[#285B91] dark:text-blue-400 font-medium hover:underline">
                    Open →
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
