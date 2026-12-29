import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckSquare, ClipboardCheck, Plus, Send, Upload } from "lucide-react";
import {
  createInspection,
  fetchAdminUsers,
  fetchInspections,
  fetchInvestigations,
  fetchProperties,
  getErrorMessage,
  reviewInspection,
  saveInspectionDraft,
  submitInspection,
} from "../api/client";
import { useAuth } from "../context/AuthContext";
import Modal from "../components/Modal";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "../components/States";

export default function InspectionsPage() {
  const { user, isReviewerOrAdmin } = useAuth();
  const isInspector = user?.role === "INSPECTOR";

  const [inspections, setInspections] = useState([]);
  const [properties, setProperties] = useState([]);
  const [investigations, setInvestigations] = useState([]);
  const [inspectorUsers, setInspectorUsers] = useState([]);

  const [selected, setSelected] = useState(null);
  const [draftObs, setDraftObs] = useState("");
  const [draftDate, setDraftDate] = useState("");
  const [draftChecklist, setDraftChecklist] = useState([]);
  const [reviewFeedback, setReviewFeedback] = useState("");

  const [assignOpen, setAssignOpen] = useState(false);
  const [assignForm, setAssignForm] = useState({
    property_id: "",
    investigation_id: "",
    inspector_id: "",
    title: "",
    instructions: "",
  });

  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const loadAll = async () => {
    setLoading(true);
    try {
      const [ins, props, invs] = await Promise.all([
        fetchInspections(),
        fetchProperties().catch(() => []),
        fetchInvestigations().catch(() => []),
      ]);
      setInspections(ins);
      setProperties(props);
      setInvestigations(invs);
      if (user?.role === "ADMINISTRATOR") {
        const users = await fetchAdminUsers().catch(() => []);
        setInspectorUsers(users.filter((u) => u.role === "INSPECTOR" && u.is_active));
      }
      if (ins.length > 0 && !selected) {
        selectRow(ins[0]);
      }
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAll();
  }, []);

  const selectRow = (row) => {
    setSelected(row);
    setDraftObs(row.observations || "");
    setDraftDate(row.inspection_date || "");
    setDraftChecklist(Array.isArray(row.checklist) ? row.checklist : []);
    setReviewFeedback(row.review_feedback || "");
  };

  const handleAssign = async (e) => {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const created = await createInspection({
        property_id: Number(assignForm.property_id),
        investigation_id: assignForm.investigation_id ? Number(assignForm.investigation_id) : null,
        inspector_id: Number(assignForm.inspector_id),
        title: assignForm.title,
        instructions: assignForm.instructions || null,
      });
      setSuccess(`Assigned inspection ${created.inspection_code}.`);
      setAssignOpen(false);
      setAssignForm({ property_id: "", investigation_id: "", inspector_id: "", title: "", instructions: "" });
      await loadAll();
      selectRow(created);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleSaveDraft = async () => {
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      const updated = await saveInspectionDraft(selected.id, {
        inspection_date: draftDate || null,
        observations: draftObs,
        checklist: draftChecklist,
        status: "DRAFT",
      });
      setInspections((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      selectRow(updated);
      setSuccess(`Saved draft for ${updated.inspection_code}.`);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleSubmit = async () => {
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      // Save latest draft first so observations persist before transition
      await saveInspectionDraft(selected.id, {
        inspection_date: draftDate || null,
        observations: draftObs,
        checklist: draftChecklist,
        status: "DRAFT",
      });
      const updated = await submitInspection(selected.id);
      setInspections((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      selectRow(updated);
      setSuccess(`Submitted ${updated.inspection_code} for reviewer inspection.`);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleReviewDecision = async (decision) => {
    if (!selected) return;
    setBusy(true);
    setError("");
    try {
      const updated = await reviewInspection(selected.id, {
        decision,
        review_feedback: reviewFeedback || null,
      });
      setInspections((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      selectRow(updated);
      setSuccess(`Updated ${updated.inspection_code} to ${decision}.`);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const canInspectorEdit =
    isInspector &&
    selected &&
    ["ASSIGNED", "IN_PROGRESS", "DRAFT", "REVISION_REQUIRED"].includes(selected.status);

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Field Inspections</h1>
          <p className="text-sm text-muted">
            Persistent inspection workflow: Assigned → Draft → Submitted → Under Review → Revision / Accepted → Completed.
          </p>
        </div>
        {isReviewerOrAdmin && user?.role === "ADMINISTRATOR" && (
          <button
            onClick={() => {
              setAssignForm((f) => ({
                ...f,
                property_id: properties[0] ? String(properties[0].id) : "",
                inspector_id: inspectorUsers[0] ? String(inspectorUsers[0].id) : "",
              }));
              setAssignOpen(true);
            }}
            className="btn-primary"
          >
            <Plus className="w-4 h-4" /> Assign Inspection
          </button>
        )}
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      {loading ? (
        <LoadingState message="Loading inspections..." />
      ) : inspections.length === 0 ? (
        <EmptyState
          title="No inspections assigned"
          description="Assigned field inspections will appear here with checklists, observations, and review tracking."
        />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {/* List */}
          <div className="space-y-2.5">
            {inspections.map((ins) => (
              <button
                key={ins.id}
                onClick={() => selectRow(ins)}
                className={`w-full text-left card p-3.5 transition-colors ${
                  selected?.id === ins.id ? "border-[#285B91] ring-1 ring-[#285B91]" : "hover:bg-slate-50 dark:hover:bg-slate-800/50"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono text-xs font-semibold text-[#285B91] dark:text-blue-400">
                    {ins.inspection_code}
                  </span>
                  <StatusBadge value={ins.status} />
                </div>
                <div className="text-sm font-medium mt-1">{ins.title}</div>
                <div className="text-xs text-muted mt-0.5">{ins.property_name || `Property #${ins.property_id}`}</div>
              </button>
            ))}
          </div>

          {/* Detail Workspace */}
          <div className="lg:col-span-2">
            {selected && (
              <div className="card p-6 space-y-5">
                <div className="flex flex-wrap items-start justify-between gap-3 pb-4 border-b border-[#E2E8F0] dark:border-[#334155]">
                  <div>
                    <div className="text-xs font-mono font-semibold text-[#285B91] dark:text-blue-400">
                      {selected.inspection_code}
                    </div>
                    <h2 className="text-lg font-semibold mt-0.5">{selected.title}</h2>
                    <p className="text-xs text-muted mt-0.5">
                      {selected.property_name || `Property #${selected.property_id}`}
                      {selected.inspector_email ? ` · Inspector: ${selected.inspector_email}` : ""}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge value={selected.status} />
                    <Link
                      to={`/evidence/upload?propertyId=${selected.property_id}${selected.investigation_id ? `&investigationId=${selected.investigation_id}` : ""}`}
                      className="btn-secondary !px-2.5 !py-1.5 !text-xs"
                    >
                      <Upload className="w-3.5 h-3.5" /> Upload Evidence
                    </Link>
                  </div>
                </div>

                {selected.instructions && (
                  <div className="rounded-md bg-slate-50 dark:bg-slate-800/60 border border-[#E2E8F0] dark:border-[#334155] p-3 text-xs">
                    <div className="font-semibold mb-0.5">Inspection Instructions</div>
                    <p className="text-muted">{selected.instructions}</p>
                  </div>
                )}

                {selected.review_feedback && (
                  <div className="rounded-md bg-amber-50 dark:bg-amber-950/30 border border-amber-200 dark:border-amber-800 p-3 text-xs text-amber-900 dark:text-amber-200">
                    <div className="font-semibold mb-0.5">Reviewer Feedback</div>
                    <p>{selected.review_feedback}</p>
                  </div>
                )}

                <div>
                  <label className="label">Inspection Date</label>
                  <input
                    type="date"
                    className="input max-w-xs"
                    disabled={!canInspectorEdit}
                    value={draftDate}
                    onChange={(e) => setDraftDate(e.target.value)}
                  />
                </div>

                <div>
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-muted mb-2 flex items-center gap-1.5">
                    <CheckSquare className="w-3.5 h-3.5" /> Inspection Checklist
                  </h3>
                  <div className="space-y-2">
                    {draftChecklist.map((c, idx) => (
                      <label
                        key={idx}
                        className="flex items-start gap-2.5 p-2.5 rounded-md border border-[#E2E8F0] dark:border-[#334155] text-sm"
                      >
                        <input
                          type="checkbox"
                          className="mt-0.5"
                          disabled={!canInspectorEdit}
                          checked={Boolean(c.checked)}
                          onChange={(e) => {
                            const next = [...draftChecklist];
                            next[idx] = { ...c, checked: e.target.checked };
                            setDraftChecklist(next);
                          }}
                        />
                        <span>{c.item}</span>
                      </label>
                    ))}
                  </div>
                </div>

                <div>
                  <label className="label">
                    Inspector Observations (kept distinct from reviewer-verified DAPCR findings)
                  </label>
                  <textarea
                    rows={4}
                    className="input"
                    disabled={!canInspectorEdit}
                    placeholder="Record objective physical observations, locations, and visible conditions..."
                    value={draftObs}
                    onChange={(e) => setDraftObs(e.target.value)}
                  />
                </div>

                {/* Inspector Actions */}
                {canInspectorEdit && (
                  <div className="flex flex-wrap gap-2 pt-2 border-t border-[#E2E8F0] dark:border-[#334155]">
                    <button onClick={handleSaveDraft} disabled={busy} className="btn-secondary">
                      <ClipboardCheck className="w-4 h-4" /> Save Draft
                    </button>
                    <button onClick={handleSubmit} disabled={busy} className="btn-primary">
                      <Send className="w-4 h-4" /> Submit for Review
                    </button>
                  </div>
                )}

                {/* Reviewer Actions */}
                {isReviewerOrAdmin && ["SUBMITTED", "UNDER_REVIEW", "ACCEPTED"].includes(selected.status) && (
                  <div className="pt-4 border-t border-[#E2E8F0] dark:border-[#334155] space-y-3">
                    <label className="label">Reviewer Feedback / Revision Notes</label>
                    <textarea
                      rows={2}
                      className="input"
                      placeholder="Optional feedback for inspector..."
                      value={reviewFeedback}
                      onChange={(e) => setReviewFeedback(e.target.value)}
                    />
                    <div className="flex flex-wrap gap-2">
                      {selected.status === "SUBMITTED" && (
                        <button onClick={() => handleReviewDecision("UNDER_REVIEW")} disabled={busy} className="btn-secondary">
                          Start Review
                        </button>
                      )}
                      {["SUBMITTED", "UNDER_REVIEW"].includes(selected.status) && (
                        <>
                          <button onClick={() => handleReviewDecision("REVISION_REQUIRED")} disabled={busy} className="btn-secondary text-[#D97706]">
                            Request Revision
                          </button>
                          <button onClick={() => handleReviewDecision("ACCEPTED")} disabled={busy} className="btn-primary">
                            Accept Inspection
                          </button>
                        </>
                      )}
                      {["UNDER_REVIEW", "ACCEPTED"].includes(selected.status) && (
                        <button onClick={() => handleReviewDecision("COMPLETED")} disabled={busy} className="btn-primary">
                          Mark Completed
                        </button>
                      )}
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Assign Inspection Modal (Admin) */}
      <Modal open={assignOpen} title="Assign Field Inspection" onClose={() => setAssignOpen(false)}>
        <form onSubmit={handleAssign} className="space-y-4">
          <div>
            <label className="label">Property *</label>
            <select
              required
              className="input"
              value={assignForm.property_id}
              onChange={(e) => setAssignForm({ ...assignForm, property_id: e.target.value, investigation_id: "" })}
            >
              {properties.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Investigation (Optional)</label>
            <select
              className="input"
              value={assignForm.investigation_id}
              onChange={(e) => setAssignForm({ ...assignForm, investigation_id: e.target.value })}
            >
              <option value="">None (general property inspection)</option>
              {investigations
                .filter((inv) => String(inv.property_id) === String(assignForm.property_id))
                .map((inv) => (
                  <option key={inv.id} value={inv.id}>{inv.investigation_code} — {inv.title}</option>
                ))}
            </select>
          </div>
          <div>
            <label className="label">Inspector *</label>
            <select
              required
              className="input"
              value={assignForm.inspector_id}
              onChange={(e) => setAssignForm({ ...assignForm, inspector_id: e.target.value })}
            >
              {inspectorUsers.map((u) => (
                <option key={u.id} value={u.id}>{u.full_name} ({u.email})</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Inspection Title *</label>
            <input
              required
              className="input"
              placeholder="e.g., Bedroom Wall Physical Inspection"
              value={assignForm.title}
              onChange={(e) => setAssignForm({ ...assignForm, title: e.target.value })}
            />
          </div>
          <div>
            <label className="label">Instructions</label>
            <textarea
              className="input"
              rows={2}
              placeholder="Specific rooms or defects to document..."
              value={assignForm.instructions}
              onChange={(e) => setAssignForm({ ...assignForm, instructions: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAssignOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={busy || inspectorUsers.length === 0} className="btn-primary">
              {busy ? "Assigning..." : "Assign Inspection"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
