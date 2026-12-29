import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Calendar, HelpCircle, Play } from "lucide-react";
import {
  fetchProperties,
  fetchPropertyEvidence,
  fetchTimeline,
  getErrorMessage,
  runAnalysis,
} from "../api/client";
import StatusBadge from "../components/StatusBadge";
import UncertaintyBadge from "../components/UncertaintyBadge";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "../components/States";

const NODE_COLORS = {
  SUPPORTED: "bg-emerald-500 border-emerald-200",
  PARTIALLY_SUPPORTED: "bg-amber-500 border-amber-200",
  CONTRADICTED: "bg-rose-500 border-rose-200",
  UNVERIFIED: "bg-slate-500 border-slate-300",
};

export default function Timeline() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [properties, setProperties] = useState([]);
  const [selectedPropId, setSelectedPropId] = useState(searchParams.get("propertyId") || "");
  const activeInvId = searchParams.get("investigationId") || "";
  const [events, setEvents] = useState([]);
  const [evidence, setEvidence] = useState([]);
  const [loading, setLoading] = useState(true);
  const [analyzing, setAnalyzing] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    fetchProperties()
      .then((list) => {
        setProperties(list);
        if (!selectedPropId && list.length > 0) setSelectedPropId(String(list[0].id));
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
      const [tl, ev] = await Promise.all([
        fetchTimeline(pid, activeInvId || undefined),
        fetchPropertyEvidence(pid),
      ]);
      setEvents(tl);
      setEvidence(ev);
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

  const handleAnalyze = async () => {
    if (!selectedPropId) return;
    setAnalyzing(true);
    setError("");
    try {
      const res = await runAnalysis(selectedPropId, activeInvId || undefined);
      setEvents(res.events || []);
      setSuccess(`Reconstructed ${res.events_count} timeline event(s).`);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setAnalyzing(false);
    }
  };

  const evCode = (id) => evidence.find((e) => e.id === id)?.evidence_code || `E${id}`;
  const datedEvents = events.filter((e) => !e.is_date_unknown);
  const unknownEvents = events.filter((e) => e.is_date_unknown);

  const renderEventCard = (ev) => {
    const dotClass = NODE_COLORS[ev.status] || NODE_COLORS.UNVERIFIED;
    const allRefs = Array.from(
      new Set([...(ev.supporting_evidence_ids || []), ...(ev.contradicting_evidence_ids || [])])
    );

    return (
      <div key={ev.id} className="relative pl-8">
        <span
          className={`absolute left-0 top-2.5 w-4 h-4 rounded-full border-4 ${dotClass}`}
          title={ev.status}
        />
        <div className="card p-4 space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="font-mono text-xs font-bold text-navy-700">{ev.event_code}</span>
              <span className="inline-flex items-center gap-1 text-xs font-medium text-slate-600 bg-slate-100 px-2 py-0.5 rounded">
                {ev.is_date_unknown ? (
                  <>
                    <HelpCircle className="w-3 h-3 text-amber-600" /> Unknown Date
                  </>
                ) : (
                  <>
                    <Calendar className="w-3 h-3 text-navy-700" /> {ev.date_label || ev.event_date}
                  </>
                )}
              </span>
              <StatusBadge value={ev.status} />
              <UncertaintyBadge level={ev.uncertainty_level} />
            </div>
            <span className="text-xs text-slate-500">{ev.location}</span>
          </div>

          <div>
            <h4 className="text-sm font-semibold text-slate-900">{ev.title}</h4>
            <p className="text-sm text-slate-700 mt-0.5">{ev.description}</p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-2 border-t border-slate-100 text-xs">
            <div>
              <span className="font-semibold text-slate-700">Assessment Explanation:</span>
              <p className="text-slate-600 mt-0.5">{ev.explanation}</p>
            </div>
            <div>
              <span className="font-semibold text-slate-700">Qualitative Uncertainty Explanation:</span>
              <p className="text-slate-600 mt-0.5">{ev.uncertainty_explanation}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 text-xs text-slate-500">
            <div>
              Associated Evidence:{" "}
              <strong className="font-mono text-navy-700">
                {allRefs.length ? allRefs.map(evCode).join(", ") : "None"}
              </strong>
            </div>
            <div>
              Human Review Status: <strong className="text-slate-700">{ev.human_review_status.replace(/_/g, " ")}</strong>
            </div>
          </div>
        </div>
      </div>
    );
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">DAPCR Condition Timeline</h2>
          <p className="text-sm text-slate-500">
            Chronological reconstruction preserving contested claims and separating unknown-date events.
          </p>
        </div>
        <button onClick={handleAnalyze} disabled={analyzing || !selectedPropId} className="btn-primary">
          <Play className="w-4 h-4" /> {analyzing ? "Reconstructing..." : "Re-run Reconstruction"}
        </button>
      </div>

      <div className="card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-center gap-3 flex-1">
          <label className="text-xs font-medium text-slate-600 shrink-0">Property:</label>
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
        <div className="flex flex-wrap gap-1.5 text-xs">
          <StatusBadge value="SUPPORTED" />
          <StatusBadge value="PARTIALLY_SUPPORTED" />
          <StatusBadge value="CONTRADICTED" />
          <StatusBadge value="UNVERIFIED" />
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      {loading ? (
        <LoadingState message="Loading reconstructed timeline..." />
      ) : events.length === 0 ? (
        <EmptyState
          title="No timeline events reconstructed yet"
          description="Click 'Re-run Reconstruction' after uploading evidence and adding structured claims."
        />
      ) : (
        <div className="space-y-8">
          {/* Chronologically Dated Events */}
          <section className="space-y-4">
            <h3 className="text-sm font-semibold text-slate-800 uppercase tracking-wide">
              Dated Events ({datedEvents.length})
            </h3>
            {datedEvents.length === 0 ? (
              <p className="text-xs text-slate-500">No events with known dates.</p>
            ) : (
              <div className="relative space-y-4 before:absolute before:left-[7px] before:top-4 before:bottom-4 before:w-0.5 before:bg-slate-200">
                {datedEvents.map(renderEventCard)}
              </div>
            )}
          </section>

          {/* Unknown-Date Events — NEVER placed artificially in chronological order */}
          <section className="space-y-4">
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-semibold text-amber-800 uppercase tracking-wide">
                Events with Unknown Dates ({unknownEvents.length})
              </h3>
              <span className="text-[11px] bg-amber-50 text-amber-800 border border-amber-200 px-2 py-0.5 rounded-full">
                Separated — no artificial date assigned
              </span>
            </div>
            {unknownEvents.length === 0 ? (
              <p className="text-xs text-slate-500">All reconstructed events have a documented or claimed date.</p>
            ) : (
              <div className="space-y-4 rounded-xl border border-dashed border-amber-300 bg-amber-50/40 p-4">
                {unknownEvents.map(renderEventCard)}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
