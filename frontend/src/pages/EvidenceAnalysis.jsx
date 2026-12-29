import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { AlertTriangle, GitBranch, Lightbulb, Play, Plus } from "lucide-react";
import {
  createClaim,
  fetchClaims,
  fetchContradictions,
  fetchProperties,
  fetchPropertyEvidence,
  fetchRecommendations,
  fetchRelationshipGraph,
  fetchRelationships,
  getErrorMessage,
  reviewContradiction,
  runAnalysis,
  updateRecommendation,
} from "../api/client";
import { useAuth } from "../context/AuthContext";
import RelationshipGraph from "../components/RelationshipGraph";
import Modal from "../components/Modal";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "../components/States";

export default function EvidenceAnalysis() {
  const { isReviewerOrAdmin } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [properties, setProperties] = useState([]);
  const [selectedPropId, setSelectedPropId] = useState(searchParams.get("propertyId") || "");
  const activeInvId = searchParams.get("investigationId") || "";

  const [evidence, setEvidence] = useState([]);
  const [claims, setClaims] = useState([]);
  const [contradictions, setContradictions] = useState([]);
  const [relationships, setRelationships] = useState([]);
  const [recommendations, setRecommendations] = useState([]);
  const [graph, setGraph] = useState({ nodes: [], edges: [] });
  const [stages, setStages] = useState([]);

  const [activeTab, setActiveTab] = useState(searchParams.get("tab") || "contradictions");
  useEffect(() => {
    const t = searchParams.get("tab");
    if (t && ["contradictions", "graph", "claims", "relationships", "recommendations"].includes(t)) {
      setActiveTab(t);
    }
  }, [searchParams]);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [claimModalOpen, setClaimModalOpen] = useState(false);
  const [claimForm, setClaimForm] = useState({
    source_evidence_id: "",
    claimant: "Tenant",
    location: "",
    condition_type: "",
    polarity: "PRESENT",
    description: "",
    claimed_event_date: "",
    date_label: "",
  });

  useEffect(() => {
    fetchProperties()
      .then((list) => {
        setProperties(list);
        if (!selectedPropId && list.length > 0) {
          setSelectedPropId(String(list[0].id));
        }
      })
      .catch((err) => setError(getErrorMessage(err)));
  }, []);

  const loadData = async (pid) => {
    if (!pid) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const invIdParam = activeInvId || undefined;
      const [ev, cl, ct, rl, rc, gr] = await Promise.all([
        fetchPropertyEvidence(pid, invIdParam),
        fetchClaims(pid, invIdParam),
        fetchContradictions(pid, invIdParam),
        fetchRelationships(pid, invIdParam),
        fetchRecommendations(pid, invIdParam),
        fetchRelationshipGraph(pid, invIdParam).catch(() => ({ nodes: [], edges: [] })),
      ]);
      setEvidence(ev);
      setClaims(cl);
      setContradictions(ct);
      setRelationships(rl);
      setRecommendations(rc);
      setGraph(gr);
      if (ev.length > 0 && !claimForm.source_evidence_id) {
        setClaimForm((f) => ({ ...f, source_evidence_id: String(ev[0].id) }));
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedPropId) {
      const params = { propertyId: selectedPropId };
      if (activeInvId) params.investigationId = activeInvId;
      setSearchParams(params, { replace: true });
      loadData(selectedPropId);
    }
  }, [selectedPropId]);

  const handleRunAnalysis = async () => {
    if (!selectedPropId) return;
    setAnalyzing(true);
    setError("");
    setSuccess("");
    try {
      const res = await runAnalysis(selectedPropId, activeInvId || undefined);
      setStages(res.stage_summary || []);
      setContradictions(res.contradictions || []);
      setRelationships(res.relationships || []);
      setRecommendations(res.recommendations || []);
      setSuccess(
        `DAPCR 8-stage analysis complete: ${res.contradictions_count} contradiction(s), ${res.relationships_count} relationship(s), ${res.recommendations_count} recommendation(s).`
      );
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const handleCreateClaim = async (e) => {
    e.preventDefault();
    setError("");
    try {
      await createClaim(selectedPropId, {
        ...claimForm,
        source_evidence_id: Number(claimForm.source_evidence_id),
        claimed_event_date: claimForm.claimed_event_date || null,
        date_label: claimForm.date_label || null,
      });
      setClaimModalOpen(false);
      setClaimForm({
        source_evidence_id: evidence[0] ? String(evidence[0].id) : "",
        claimant: "Tenant",
        location: "",
        condition_type: "",
        polarity: "PRESENT",
        description: "",
        claimed_event_date: "",
        date_label: "",
      });
      setSuccess("Structured condition claim created. Run DAPCR analysis to update findings.");
      await loadData(selectedPropId);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const evCode = (id) => evidence.find((e) => e.id === id)?.evidence_code || `E${id}`;
  const refLabel = (type, id) => {
    if (!type || !id) return "—";
    if (type === "evidence") return evCode(id);
    if (type === "claim") return claims.find((c) => c.id === id)?.claim_code || `CL${id}`;
    return `${type}#${id}`;
  };

  const tabs = [
    { id: "contradictions", label: `Contradictions (${contradictions.length})`, icon: AlertTriangle },
    { id: "graph", label: `Relationship Graph (${graph?.nodes?.length || 0})`, icon: GitBranch },
    { id: "claims", label: `Condition Claims (${claims.length})`, icon: Plus },
    { id: "relationships", label: `Relationships (${relationships.length})`, icon: GitBranch },
    { id: "recommendations", label: `Recommendations (${recommendations.length})`, icon: Lightbulb },
  ];

  const handleUpdateRecStatus = async (rec, newStatus) => {
    try {
      const updated = await updateRecommendation(rec.id, { status: newStatus });
      setRecommendations((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setSuccess(`Updated ${rec.recommendation_code} status to ${newStatus}.`);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const handleUpdateContraStatus = async (ct, newStatus) => {
    try {
      const updated = await reviewContradiction(ct.id, {
        resolution_status: newStatus,
        reviewer_annotations: ct.reviewer_annotations || `Marked ${newStatus} by reviewer.`,
      });
      setContradictions((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setSuccess(`Updated ${ct.contradiction_code} to ${newStatus}.`);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Evidence Analysis & Contradiction Review</h2>
          <p className="text-sm text-slate-500">
            Structure condition claims, execute deterministic DAPCR analysis, inspect conflicts and missing evidence.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => {
              if (evidence.length > 0) setClaimForm((f) => ({ ...f, source_evidence_id: String(evidence[0].id) }));
              setClaimModalOpen(true);
            }}
            disabled={!selectedPropId || evidence.length === 0}
            className="btn-secondary"
          >
            <Plus className="w-4 h-4" /> Add Claim
          </button>
          <button onClick={handleRunAnalysis} disabled={analyzing || !selectedPropId} className="btn-primary">
            <Play className="w-4 h-4" /> {analyzing ? "Running DAPCR..." : "Run DAPCR Analysis"}
          </button>
        </div>
      </div>

      <div className="card p-4 flex flex-col sm:flex-row sm:items-center gap-3">
        <label className="text-xs font-medium text-slate-600 shrink-0">Active Property:</label>
        <select
          className="input max-w-md"
          value={selectedPropId}
          onChange={(e) => setSelectedPropId(e.target.value)}
        >
          {properties.map((p) => (
            <option key={p.id} value={p.id}>{p.name}</option>
          ))}
        </select>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      {stages.length > 0 && (
        <div className="card p-4 bg-navy-50/50 border-navy-100">
          <h3 className="text-xs font-semibold text-navy-800 uppercase tracking-wide mb-2">
            Latest DAPCR Pipeline Execution (8 Stages)
          </h3>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-2">
            {stages.map((s) => (
              <div key={s.stage} className="bg-white rounded-lg border border-navy-100 p-2.5 text-xs">
                <div className="font-semibold text-navy-800">{s.stage}. {s.name}</div>
                <div className="text-slate-600 mt-0.5">{s.detail}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-1 border-b border-slate-200 overflow-x-auto">
        {tabs.map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.id;
          return (
            <button
              key={t.id}
              onClick={() => setActiveTab(t.id)}
              className={`flex items-center gap-2 px-4 py-2.5 text-sm font-medium border-b-2 whitespace-nowrap transition-colors ${
                active
                  ? "border-navy-700 text-navy-800"
                  : "border-transparent text-slate-500 hover:text-slate-800"
              }`}
            >
              <Icon className="w-4 h-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      {loading ? (
        <LoadingState message="Loading analysis data..." />
      ) : (
        <>
          {activeTab === "graph" && <RelationshipGraph graph={graph} />}

          {activeTab === "contradictions" && (
            contradictions.length === 0 ? (
              <EmptyState title="No contradictions detected" description="Run DAPCR analysis after adding condition claims." />
            ) : (
              <div className="space-y-3">
                {contradictions.map((ct) => (
                  <div
                    key={ct.id}
                    className={`card p-5 border-l-4 ${
                      ct.severity === "HIGH" ? "border-l-rose-500" : ct.severity === "MEDIUM" ? "border-l-amber-500" : "border-l-sky-500"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 mb-2">
                      <div className="flex items-center gap-2 flex-wrap">
                        <span className="font-mono text-xs font-bold text-slate-700">{ct.contradiction_code}</span>
                        <StatusBadge value={ct.severity} />
                        <span className="text-xs font-medium text-slate-500 bg-slate-100 px-2 py-0.5 rounded">
                          {ct.category.replace(/_/g, " ")}
                        </span>
                      </div>
                      <div className="text-xs text-slate-500">
                        Linked Evidence:{" "}
                        <strong className="font-mono text-navy-700">
                          {(ct.evidence_ids || []).map(evCode).join(", ") || "None"}
                        </strong>
                      </div>
                    </div>
                    <h4 className="text-sm font-semibold text-slate-900">{ct.title}</h4>
                    <p className="text-sm text-slate-700 mt-1 leading-relaxed">{ct.explanation}</p>
                    <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500 mt-2.5">
                      <div className="flex flex-wrap gap-4">
                        {ct.location && <span>Location: <strong>{ct.location}</strong></span>}
                        {ct.condition_type && <span>Condition: <strong>{ct.condition_type}</strong></span>}
                        {ct.detection_rule && <span>Rule: <code className="text-[11px]">{ct.detection_rule}</code></span>}
                      </div>
                      {isReviewerOrAdmin && (
                        <select
                          className="input !w-auto !py-1 !text-xs"
                          value={ct.resolution_status || "OPEN"}
                          onChange={(e) => handleUpdateContraStatus(ct, e.target.value)}
                        >
                          <option value="OPEN">OPEN</option>
                          <option value="UNDER_REVIEW">UNDER REVIEW</option>
                          <option value="RESOLVED">RESOLVED</option>
                          <option value="DISMISSED">DISMISSED</option>
                        </select>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )
          )}

          {activeTab === "claims" && (
            claims.length === 0 ? (
              <EmptyState title="No structured claims yet" description="Create claims from uploaded evidence records." />
            ) : (
              <div className="card overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-slate-50 border-b border-slate-200">
                      <tr className="text-left text-xs text-slate-500">
                        <th className="py-3 px-4">Code</th>
                        <th className="py-3 px-4">Source</th>
                        <th className="py-3 px-4">Claimant</th>
                        <th className="py-3 px-4">Location / Condition</th>
                        <th className="py-3 px-4">Polarity</th>
                        <th className="py-3 px-4">Event Date</th>
                        <th className="py-3 px-4">Description</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {claims.map((c) => (
                        <tr key={c.id}>
                          <td className="py-3 px-4 font-mono text-xs font-semibold text-navy-700">{c.claim_code}</td>
                          <td className="py-3 px-4 font-mono text-xs text-slate-600">{c.source_evidence_code || evCode(c.source_evidence_id)}</td>
                          <td className="py-3 px-4 text-slate-800">{c.claimant}</td>
                          <td className="py-3 px-4 text-slate-700">{c.location} · <span className="text-slate-500">{c.condition_type}</span></td>
                          <td className="py-3 px-4"><StatusBadge value={c.polarity} /></td>
                          <td className="py-3 px-4 text-xs">{c.date_label || c.claimed_event_date || <span className="text-amber-700 font-medium">Unknown</span>}</td>
                          <td className="py-3 px-4 text-xs text-slate-700 max-w-xs">{c.description}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )
          )}

          {activeTab === "relationships" && (
            relationships.length === 0 ? (
              <EmptyState title="No relationships generated" description="Run DAPCR analysis to construct explainable evidence links." />
            ) : (
              <div className="card overflow-hidden">
                <div className="overflow-x-auto">
                  <table className="w-full text-sm">
                    <thead className="bg-slate-50 border-b border-slate-200">
                      <tr className="text-left text-xs text-slate-500">
                        <th className="py-3 px-4">Source</th>
                        <th className="py-3 px-4">Relationship</th>
                        <th className="py-3 px-4">Target</th>
                        <th className="py-3 px-4">Explanation</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {relationships.map((r) => (
                        <tr key={r.id}>
                          <td className="py-3 px-4 font-mono text-xs font-semibold text-navy-700">
                            {refLabel(r.source_type, r.source_id)}
                          </td>
                          <td className="py-3 px-4"><StatusBadge value={r.relationship_type} /></td>
                          <td className="py-3 px-4 font-mono text-xs text-slate-700">
                            {refLabel(r.target_type, r.target_id)}
                          </td>
                          <td className="py-3 px-4 text-xs text-slate-700">{r.explanation}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )
          )}

          {activeTab === "recommendations" && (
            recommendations.length === 0 ? (
              <EmptyState title="No recommendations yet" description="Run DAPCR analysis to identify missing or useful evidence." />
            ) : (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {recommendations.map((rec) => (
                  <div key={rec.id} className="card p-5 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-mono text-xs font-bold text-slate-500">{rec.recommendation_code}</span>
                      <StatusBadge value={rec.priority} />
                    </div>
                    <h4 className="text-sm font-semibold text-slate-900">{rec.suggested_evidence_type}</h4>
                    <p className="text-xs text-slate-700"><strong>Reason:</strong> {rec.reason}</p>
                    <p className="text-xs text-slate-600"><strong>Expected relevance:</strong> {rec.expected_relevance}</p>
                    <div className="flex items-center justify-between pt-2 border-t border-[#E2E8F0] dark:border-[#30404F]">
                      {rec.related_event_code ? (
                        <span className="text-[11px] text-slate-500">Event: <span className="font-mono">{rec.related_event_code}</span></span>
                      ) : <span />}
                      {isReviewerOrAdmin ? (
                        <select
                          className="input !w-auto !py-1 !text-xs"
                          value={rec.status || "OPEN"}
                          onChange={(e) => handleUpdateRecStatus(rec, e.target.value)}
                        >
                          <option value="OPEN">OPEN</option>
                          <option value="REQUESTED">REQUESTED</option>
                          <option value="OBTAINED">OBTAINED</option>
                          <option value="NOT_AVAILABLE">NOT AVAILABLE</option>
                        </select>
                      ) : (
                        <span className="text-[11px] font-medium text-muted">{rec.status || "OPEN"}</span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )
          )}
        </>
      )}

      {/* Add Claim Modal */}
      <Modal open={claimModalOpen} title="Add Structured Condition Claim" onClose={() => setClaimModalOpen(false)}>
        <form onSubmit={handleCreateClaim} className="space-y-3.5">
          <div>
            <label className="label">Source Evidence *</label>
            <select
              required
              className="input"
              value={claimForm.source_evidence_id}
              onChange={(e) => setClaimForm({ ...claimForm, source_evidence_id: e.target.value })}
            >
              {evidence.map((e) => (
                <option key={e.id} value={e.id}>
                  {e.evidence_code} — {e.original_filename}
                </option>
              ))}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Claimant *</label>
              <input
                required
                className="input"
                placeholder="Tenant / Property owner / Inspector"
                value={claimForm.claimant}
                onChange={(e) => setClaimForm({ ...claimForm, claimant: e.target.value })}
              />
            </div>
            <div>
              <label className="label">Claim Polarity *</label>
              <select
                className="input"
                value={claimForm.polarity}
                onChange={(e) => setClaimForm({ ...claimForm, polarity: e.target.value })}
              >
                <option value="PRESENT">PRESENT (damage exists)</option>
                <option value="ABSENT">ABSENT (undamaged)</option>
                <option value="REPAIRED">REPAIRED (repair documented)</option>
                <option value="UNKNOWN">UNKNOWN</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Property Location *</label>
              <input
                required
                className="input"
                placeholder="e.g., Bedroom wall"
                value={claimForm.location}
                onChange={(e) => setClaimForm({ ...claimForm, location: e.target.value })}
              />
            </div>
            <div>
              <label className="label">Condition Type *</label>
              <input
                required
                className="input"
                placeholder="e.g., Wall crack"
                value={claimForm.condition_type}
                onChange={(e) => setClaimForm({ ...claimForm, condition_type: e.target.value })}
              />
            </div>
          </div>
          <div>
            <label className="label">Claim Description *</label>
            <textarea
              required
              className="input"
              rows={3}
              placeholder="e.g., Crack existed on the bedroom wall before tenant occupancy."
              value={claimForm.description}
              onChange={(e) => setClaimForm({ ...claimForm, description: e.target.value })}
            />
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Claimed Event Date (Optional)</label>
              <input
                type="date"
                className="input"
                value={claimForm.claimed_event_date}
                onChange={(e) => setClaimForm({ ...claimForm, claimed_event_date: e.target.value })}
              />
            </div>
            <div>
              <label className="label">Date Label (Optional)</label>
              <input
                className="input"
                placeholder="e.g., January 1"
                value={claimForm.date_label}
                onChange={(e) => setClaimForm({ ...claimForm, date_label: e.target.value })}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setClaimModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-primary">Create Claim</button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
