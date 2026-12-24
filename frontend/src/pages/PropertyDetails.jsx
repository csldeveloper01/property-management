import React, { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  Clock,
  FileText,
  FolderOpen,
  Play,
  Plus,
  Upload,
} from "lucide-react";
import {
  fetchClaims,
  fetchContradictions,
  fetchProperty,
  fetchPropertyEvidence,
  fetchRecommendations,
  getErrorMessage,
  runAnalysis,
} from "../api/client";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "../components/States";

export default function PropertyDetails() {
  const { id } = useParams();
  const [prop, setProp] = useState(null);
  const [evidence, setEvidence] = useState([]);
  const [claims, setClaims] = useState([]);
  const [contradictions, setContradictions] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadAll = async () => {
    setLoading(true);
    try {
      const [p, ev, cl, ct, rc] = await Promise.all([
        fetchProperty(id),
        fetchPropertyEvidence(id),
        fetchClaims(id),
        fetchContradictions(id),
        fetchRecommendations(id),
      ]);
      setProp(p);
      setEvidence(ev);
      setClaims(cl);
      setContradictions(ct);
      setRecommendations(rc);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, [id]);

  const handleAnalyze = async () => {
    setAnalyzing(true);
    setError("");
    setSuccess("");
    try {
      const res = await runAnalysis(id);
      setSuccess(
        `DAPCR analysis completed: ${res.events_count} event(s), ${res.contradictions_count} contradiction(s), ${res.recommendations_count} recommendation(s).`
      );
      await loadAll();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  if (loading) return <LoadingState message="Loading property details..." />;
  if (!prop) return <ErrorBanner message={error || "Property not found."} />;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3">
        <div>
          <Link to="/properties" className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-navy-700 mb-2">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to Properties
          </Link>
          <div className="flex items-center gap-2.5 flex-wrap">
            <h2 className="text-xl font-bold text-slate-900">{prop.name}</h2>
            <StatusBadge value={prop.status} />
          </div>
          <p className="text-sm text-slate-500 mt-0.5">{prop.address} · {prop.property_type}</p>
          {prop.description && <p className="text-sm text-slate-600 mt-2 max-w-3xl">{prop.description}</p>}
        </div>
        <div className="flex flex-wrap gap-2">
          <Link to={`/evidence/upload?propertyId=${prop.id}`} className="btn-secondary">
            <Upload className="w-4 h-4" /> Upload Evidence
          </Link>
          <button onClick={handleAnalyze} disabled={analyzing} className="btn-primary">
            <Play className="w-4 h-4" /> {analyzing ? "Analysing..." : "Run DAPCR Analysis"}
          </button>
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      {/* Quick Navigation Actions */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Link to={`/analysis?propertyId=${prop.id}`} className="card p-4 hover:border-navy-300 transition-colors">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Contradictions</span>
            <AlertTriangle className="w-4 h-4 text-rose-500" />
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-1">{contradictions.length}</div>
        </Link>
        <Link to={`/evidence?propertyId=${prop.id}`} className="card p-4 hover:border-navy-300 transition-colors">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Evidence Records</span>
            <FolderOpen className="w-4 h-4 text-navy-600" />
          </div>
          <div className="text-2xl font-bold text-slate-900 mt-1">{evidence.length}</div>
        </Link>
        <Link to={`/timeline?propertyId=${prop.id}`} className="card p-4 hover:border-navy-300 transition-colors">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>View Timeline</span>
            <Clock className="w-4 h-4 text-sky-600" />
          </div>
          <div className="text-sm font-semibold text-navy-700 mt-2">Open DAPCR Timeline →</div>
        </Link>
        <Link to={`/reports?propertyId=${prop.id}`} className="card p-4 hover:border-navy-300 transition-colors">
          <div className="flex items-center justify-between text-xs text-slate-500">
            <span>Dispute Report</span>
            <FileText className="w-4 h-4 text-emerald-600" />
          </div>
          <div className="text-sm font-semibold text-navy-700 mt-2">Generate PDF Report →</div>
        </Link>
      </div>

      {/* Evidence Summary */}
      <div className="card p-5">
        <div className="flex items-center justify-between mb-3">
          <h3 className="text-sm font-semibold text-slate-900">Evidence Records ({evidence.length})</h3>
          <Link to={`/evidence/upload?propertyId=${prop.id}`} className="text-xs font-medium text-navy-700 hover:underline flex items-center gap-1">
            <Plus className="w-3.5 h-3.5" /> Add Evidence
          </Link>
        </div>
        {evidence.length === 0 ? (
          <EmptyState title="No evidence uploaded yet" description="Upload PDFs or photographs for this property." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="text-left text-xs text-slate-500 border-b border-slate-200">
                  <th className="py-2 pr-3">Code</th>
                  <th className="py-2 pr-3">Filename</th>
                  <th className="py-2 pr-3">Category</th>
                  <th className="py-2 pr-3">Stakeholder</th>
                  <th className="py-2 pr-3">Claimed Event Date</th>
                  <th className="py-2">Status</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {evidence.map((ev) => (
                  <tr key={ev.id}>
                    <td className="py-2.5 pr-3 font-mono text-xs text-navy-700">{ev.evidence_code}</td>
                    <td className="py-2.5 pr-3 font-medium text-slate-900">{ev.original_filename}</td>
                    <td className="py-2.5 pr-3 text-slate-600">{ev.evidence_category}</td>
                    <td className="py-2.5 pr-3 text-slate-600">{ev.source_stakeholder}</td>
                    <td className="py-2.5 pr-3 text-slate-600">
                      {ev.date_label || ev.claimed_event_date || (
                        <span className="text-amber-700 font-medium">Unknown date</span>
                      )}
                    </td>
                    <td className="py-2.5"><StatusBadge value={ev.processing_status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {/* Structured Claims & Recommendations */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Condition Claims ({claims.length})</h3>
          {claims.length === 0 ? (
            <EmptyState title="No claims recorded" description="Add structured claims in Evidence Analysis." />
          ) : (
            <div className="space-y-2.5">
              {claims.map((c) => (
                <div key={c.id} className="rounded-lg border border-slate-200 p-3">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-xs font-mono font-semibold text-navy-700">
                      {c.claim_code} · {c.source_evidence_code || `E${c.source_evidence_id}`}
                    </span>
                    <StatusBadge value={c.polarity} />
                  </div>
                  <p className="text-xs text-slate-800">{c.description}</p>
                  <p className="text-[11px] text-slate-500 mt-1">
                    {c.claimant} · {c.location} · {c.date_label || c.claimed_event_date || "Unknown date"}
                  </p>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">
            Evidence Recommendations ({recommendations.length})
          </h3>
          {recommendations.length === 0 ? (
            <EmptyState title="No recommendations yet" description="Run DAPCR analysis to detect missing evidence." />
          ) : (
            <div className="space-y-2.5">
              {recommendations.map((r) => (
                <div key={r.id} className="rounded-lg border border-slate-200 p-3">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <span className="text-xs font-semibold text-slate-900">{r.suggested_evidence_type}</span>
                    <StatusBadge value={r.priority} />
                  </div>
                  <p className="text-xs text-slate-600">{r.reason}</p>
                  <p className="text-[11px] text-slate-500 mt-1">{r.expected_relevance}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
