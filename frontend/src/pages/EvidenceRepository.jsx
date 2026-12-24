import React, { useEffect, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ExternalLink, FileSearch, Image as ImageIcon, Plus, Save, Sparkles } from "lucide-react";
import {
  extractEvidence,
  fetchAllEvidence,
  fetchProperties,
  fetchPropertyEvidence,
  getErrorMessage,
  getEvidenceFileUrl,
  updateEvidenceObservations,
} from "../api/client";
import Modal from "../components/Modal";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "../components/States";

export default function EvidenceRepository() {
  const [searchParams] = useSearchParams();
  const initialPropId = searchParams.get("propertyId") || "";

  const [properties, setProperties] = useState([]);
  const [selectedPropId, setSelectedPropId] = useState(initialPropId);
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [extractingId, setExtractingId] = useState(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [inspectItem, setInspectItem] = useState(null);
  const [obsText, setObsText] = useState("");
  const [obsTags, setObsTags] = useState("");
  const [savingObs, setSavingObs] = useState(false);

  const loadEvidence = async (propId) => {
    setLoading(true);
    try {
      const list = propId ? await fetchPropertyEvidence(propId) : await fetchAllEvidence();
      setItems(list);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchProperties().then(setProperties).catch(() => {});
  }, []);

  useEffect(() => {
    loadEvidence(selectedPropId);
  }, [selectedPropId]);

  const handleExtract = async (ev) => {
    setExtractingId(ev.id);
    setError("");
    setSuccess("");
    try {
      const updated = await extractEvidence(ev.id);
      setItems((prev) => prev.map((x) => (x.id === ev.id ? updated : x)));
      if (inspectItem?.id === ev.id) setInspectItem(updated);
      setSuccess(`Extraction completed for ${ev.evidence_code} (status: ${updated.processing_status}).`);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setExtractingId(null);
    }
  };

  const openInspect = (ev) => {
    setInspectItem(ev);
    setObsText(ev.manual_observations || "");
    setObsTags((ev.tags || []).join(", "));
  };

  const handleSaveObservations = async () => {
    if (!inspectItem) return;
    setSavingObs(true);
    setError("");
    try {
      const updated = await updateEvidenceObservations(inspectItem.id, {
        manual_observations: obsText,
        tags: obsTags.split(",").map((t) => t.trim()).filter(Boolean),
      });
      setItems((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setInspectItem(updated);
      setSuccess(`Saved user-provided observations for ${updated.evidence_code}.`);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSavingObs(false);
    }
  };

  const propName = (pid) => properties.find((p) => p.id === pid)?.name || `Property #${pid}`;

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Evidence Repository</h2>
          <p className="text-sm text-slate-500">
            Inspect uploaded documents and photographs, extract PDF text, and add user-provided image observations.
          </p>
        </div>
        <Link
          to={selectedPropId ? `/evidence/upload?propertyId=${selectedPropId}` : "/evidence/upload"}
          className="btn-primary"
        >
          <Plus className="w-4 h-4" /> Upload Evidence
        </Link>
      </div>

      <div className="card p-4 flex flex-col sm:flex-row sm:items-center gap-3">
        <label className="text-xs font-medium text-slate-600 shrink-0">Filter by Property:</label>
        <select
          className="input max-w-md"
          value={selectedPropId}
          onChange={(e) => setSelectedPropId(e.target.value)}
        >
          <option value="">All properties</option>
          {properties.map((p) => (
            <option key={p.id} value={p.id}>
              {p.name}
            </option>
          ))}
        </select>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      {loading ? (
        <LoadingState message="Loading evidence repository..." />
      ) : items.length === 0 ? (
        <EmptyState
          title="No evidence records found"
          description="Upload PDFs, JPG, JPEG, or PNG files to build the evidence repository."
          action={
            <Link to="/evidence/upload" className="btn-primary">
              <Plus className="w-4 h-4" /> Upload Evidence
            </Link>
          }
        />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 border-b border-slate-200">
                <tr className="text-left text-xs font-medium text-slate-500">
                  <th className="py-3 px-4">Code</th>
                  <th className="py-3 px-4">File & Property</th>
                  <th className="py-3 px-4">Category</th>
                  <th className="py-3 px-4">Stakeholder</th>
                  <th className="py-3 px-4">Claimed Event Date</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((ev) => (
                  <tr key={ev.id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-mono text-xs font-semibold text-navy-700">
                      {ev.evidence_code}
                    </td>
                    <td className="py-3 px-4">
                      <div className="font-medium text-slate-900 flex items-center gap-1.5">
                        {ev.mime_type?.startsWith("image/") && (
                          <ImageIcon className="w-3.5 h-3.5 text-slate-400 shrink-0" />
                        )}
                        <span className="truncate max-w-xs">{ev.original_filename}</span>
                      </div>
                      <div className="text-xs text-slate-500 truncate max-w-xs">{propName(ev.property_id)}</div>
                    </td>
                    <td className="py-3 px-4 text-slate-600">{ev.evidence_category}</td>
                    <td className="py-3 px-4 text-slate-600">{ev.source_stakeholder}</td>
                    <td className="py-3 px-4">
                      {ev.date_label || ev.claimed_event_date ? (
                        <span className="text-slate-700">{ev.date_label || ev.claimed_event_date}</span>
                      ) : (
                        <span className="text-amber-700 text-xs font-medium">Unknown date</span>
                      )}
                    </td>
                    <td className="py-3 px-4">
                      <StatusBadge value={ev.processing_status} />
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex items-center justify-end gap-1.5">
                        <button
                          onClick={() => handleExtract(ev)}
                          disabled={extractingId === ev.id}
                          className="btn-secondary !px-2.5 !py-1.5 !text-xs"
                          title="Run extraction"
                        >
                          <Sparkles className="w-3.5 h-3.5" />
                          {extractingId === ev.id ? "..." : "Extract"}
                        </button>
                        <button
                          onClick={() => openInspect(ev)}
                          className="btn-secondary !px-2.5 !py-1.5 !text-xs"
                        >
                          <FileSearch className="w-3.5 h-3.5" /> Inspect
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Inspect Modal */}
      <Modal
        open={Boolean(inspectItem)}
        title={inspectItem ? `Evidence ${inspectItem.evidence_code} — ${inspectItem.original_filename}` : ""}
        onClose={() => setInspectItem(null)}
        maxWidth="max-w-2xl"
      >
        {inspectItem && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 gap-3 text-xs bg-slate-50 border border-slate-200 rounded-lg p-3">
              <div><span className="text-slate-500">Category:</span> <strong>{inspectItem.evidence_category}</strong></div>
              <div><span className="text-slate-500">Stakeholder:</span> <strong>{inspectItem.source_stakeholder}</strong></div>
              <div>
                <span className="text-slate-500">Claimed Event Date:</span>{" "}
                <strong>{inspectItem.date_label || inspectItem.claimed_event_date || "Unknown date"}</strong>
              </div>
              <div>
                <span className="text-slate-500">Uploaded:</span>{" "}
                <strong>{new Date(inspectItem.upload_timestamp).toLocaleString()}</strong>
              </div>
              <div><span className="text-slate-500">MIME Type:</span> <strong>{inspectItem.mime_type}</strong></div>
              <div><span className="text-slate-500">Size:</span> <strong>{(inspectItem.file_size / 1024).toFixed(1)} KB</strong></div>
            </div>

            {inspectItem.description && (
              <div>
                <h4 className="text-xs font-semibold text-slate-700 mb-1">Description</h4>
                <p className="text-sm text-slate-800">{inspectItem.description}</p>
              </div>
            )}

            <div className="flex items-center gap-2">
              <a
                href={getEvidenceFileUrl(inspectItem.id)}
                target="_blank"
                rel="noreferrer"
                className="btn-secondary !text-xs"
              >
                <ExternalLink className="w-3.5 h-3.5" /> Open Original File
              </a>
              <button
                onClick={() => handleExtract(inspectItem)}
                disabled={extractingId === inspectItem.id}
                className="btn-secondary !text-xs"
              >
                <Sparkles className="w-3.5 h-3.5" /> Re-run Extraction
              </button>
            </div>

            {/* Image Preview */}
            {inspectItem.mime_type?.startsWith("image/") && (
              <div className="space-y-1.5">
                <div className="flex items-center justify-between">
                  <h4 className="text-xs font-semibold text-slate-700">Original Image Preview</h4>
                  <span className="text-[11px] text-amber-700 bg-amber-50 border border-amber-200 px-2 py-0.5 rounded-full">
                    No AI damage detection performed
                  </span>
                </div>
                <img
                  src={getEvidenceFileUrl(inspectItem.id)}
                  alt={inspectItem.original_filename}
                  className="w-full max-h-72 object-contain rounded-lg border border-slate-200 bg-slate-100"
                />
              </div>
            )}

            {/* Extraction Result */}
            <div className="border-t border-slate-200 pt-3 space-y-2">
              <div className="flex items-center justify-between">
                <h4 className="text-xs font-semibold text-slate-700">Extraction Results</h4>
                {inspectItem.extraction && <StatusBadge value={inspectItem.extraction.status} />}
              </div>
              {!inspectItem.extraction ? (
                <p className="text-xs text-slate-500">Not yet extracted. Click "Re-run Extraction" above.</p>
              ) : (
                <div className="space-y-2">
                  <p className="text-[11px] text-slate-500">
                    Method: <code>{inspectItem.extraction.extraction_method}</code>
                    {inspectItem.extraction.is_user_provided && " · User-provided observation (not AI-generated)"}
                  </p>
                  {inspectItem.extraction.error_message && (
                    <div className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded p-2">
                      {inspectItem.extraction.error_message}
                    </div>
                  )}
                  {inspectItem.extraction.raw_text && (
                    <pre className="text-xs bg-slate-50 border border-slate-200 rounded-lg p-3 whitespace-pre-wrap max-h-48 overflow-y-auto font-mono text-slate-800">
                      {inspectItem.extraction.raw_text}
                    </pre>
                  )}
                  {inspectItem.extraction.candidate_dates?.length > 0 && (
                    <div>
                      <span className="text-[11px] font-medium text-slate-600">Candidate Dates Found:</span>
                      <div className="flex flex-wrap gap-1.5 mt-1">
                        {inspectItem.extraction.candidate_dates.map((d, i) => (
                          <span key={i} className="text-xs bg-sky-50 text-sky-800 border border-sky-200 px-2 py-0.5 rounded">
                            {d.raw}
                          </span>
                        ))}
                      </div>
                    </div>
                  )}
                  {inspectItem.extraction.damage_mentions?.length > 0 && (
                    <div>
                      <span className="text-[11px] font-medium text-slate-600">Condition / Damage Mentions:</span>
                      <ul className="list-disc pl-5 text-xs text-slate-700 mt-1 space-y-0.5">
                        {inspectItem.extraction.damage_mentions.slice(0, 6).map((m, i) => (
                          <li key={i}>{m}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </div>

            {/* Manual Observations & Tags */}
            <div className="border-t border-slate-200 pt-3 space-y-2.5">
              <h4 className="text-xs font-semibold text-slate-700">
                Manual Observations & Tags (Recorded as user-provided)
              </h4>
              <textarea
                className="input"
                rows={3}
                placeholder="Enter user-provided observations about this evidence..."
                value={obsText}
                onChange={(e) => setObsText(e.target.value)}
              />
              <input
                className="input"
                placeholder="Tags (comma-separated, e.g., bedroom wall, crack, pre-occupancy)"
                value={obsTags}
                onChange={(e) => setObsTags(e.target.value)}
              />
              <div className="flex justify-end">
                <button onClick={handleSaveObservations} disabled={savingObs} className="btn-primary !text-xs">
                  <Save className="w-3.5 h-3.5" /> {savingObs ? "Saving..." : "Save Observations"}
                </button>
              </div>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
