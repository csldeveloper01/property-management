import React, { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { ArrowLeft, UploadCloud } from "lucide-react";
import { extractEvidence, fetchProperties, getErrorMessage, uploadEvidence } from "../api/client";
import { ErrorBanner, LoadingState, SuccessBanner } from "../components/States";

const CATEGORIES = [
  "Inspection report",
  "Photograph",
  "Complaint",
  "Maintenance record",
  "Repair invoice",
  "Other",
];

const STAKEHOLDERS = [
  "Property owner",
  "Tenant",
  "Inspector",
  "Maintenance team",
  "Other",
];

export default function EvidenceUpload() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();

  const [properties, setProperties] = useState([]);
  const [loading, setLoading] = useState(true);
  const [propertyId, setPropertyId] = useState(searchParams.get("propertyId") || "");
  const [file, setFile] = useState(null);
  const [category, setCategory] = useState("Inspection report");
  const [stakeholder, setStakeholder] = useState("Tenant");
  const [description, setDescription] = useState("");
  const [claimedDate, setClaimedDate] = useState("");
  const [dateLabel, setDateLabel] = useState("");
  const [manualObservations, setManualObservations] = useState("");
  const [tags, setTags] = useState("");
  const [autoExtract, setAutoExtract] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    fetchProperties()
      .then((list) => {
        setProperties(list);
        if (!propertyId && list.length > 0) setPropertyId(String(list[0].id));
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!propertyId) {
      setError("Please select a property.");
      return;
    }
    if (!file) {
      setError("Please choose a PDF, JPG, JPEG, or PNG file to upload.");
      return;
    }

    setSubmitting(true);
    setError("");
    setSuccess("");

    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("evidence_category", category);
      formData.append("source_stakeholder", stakeholder);
      if (description) formData.append("description", description);
      if (claimedDate) formData.append("claimed_event_date", claimedDate);
      if (dateLabel) formData.append("date_label", dateLabel);
      if (manualObservations) formData.append("manual_observations", manualObservations);
      if (tags) formData.append("tags", tags);
      const urlInvId = searchParams.get("investigationId");
      if (urlInvId) formData.append("investigation_id", urlInvId);

      const created = await uploadEvidence(propertyId, formData);
      if (autoExtract) {
        await extractEvidence(created.id);
      }
      setSuccess(`Uploaded evidence ${created.evidence_code} (${created.original_filename}).`);
      setTimeout(() => navigate(`/evidence?propertyId=${propertyId}`), 900);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) return <LoadingState message="Loading properties..." />;

  return (
    <div className="max-w-2xl mx-auto space-y-5">
      <div>
        <Link to="/evidence" className="inline-flex items-center gap-1 text-xs text-slate-500 hover:text-navy-700 mb-2">
          <ArrowLeft className="w-3.5 h-3.5" /> Back to Evidence Repository
        </Link>
        <h2 className="text-xl font-bold text-slate-900">Upload Evidence</h2>
        <p className="text-sm text-slate-500">
          Supported formats: PDF, JPG, JPEG, PNG. Original files are preserved intact.
        </p>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      <SuccessBanner message={success} />

      <form onSubmit={handleSubmit} className="card p-6 space-y-4">
        <div>
          <label className="label">Property *</label>
          <select className="input" required value={propertyId} onChange={(e) => setPropertyId(e.target.value)}>
            <option value="">Select a property</option>
            {properties.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="label">Evidence File * (PDF, JPG, JPEG, PNG — max 20 MB)</label>
          <label className="flex flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-300 bg-slate-50 px-6 py-7 cursor-pointer hover:border-navy-500 hover:bg-navy-50/30 transition-colors">
            <UploadCloud className="w-7 h-7 text-navy-700 mb-2" />
            <span className="text-sm font-medium text-slate-700">
              {file ? file.name : "Click to select an evidence file"}
            </span>
            <span className="text-xs text-slate-500 mt-0.5">
              {file ? `${(file.size / 1024).toFixed(1)} KB` : "Original file is preserved without modification"}
            </span>
            <input
              type="file"
              accept=".pdf,.jpg,.jpeg,.png"
              className="sr-only"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="label">Evidence Category *</label>
            <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
              {CATEGORIES.map((c) => <option key={c}>{c}</option>)}
            </select>
          </div>
          <div>
            <label className="label">Source / Stakeholder *</label>
            <select className="input" value={stakeholder} onChange={(e) => setStakeholder(e.target.value)}>
              {STAKEHOLDERS.map((s) => <option key={s}>{s}</option>)}
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="label">Claimed Event Date (Optional — leave blank if unknown)</label>
            <input
              type="date"
              className="input"
              value={claimedDate}
              onChange={(e) => setClaimedDate(e.target.value)}
            />
            <p className="text-[11px] text-slate-500 mt-1">
              Upload date is never substituted for an unknown event date.
            </p>
          </div>
          <div>
            <label className="label">Date Label (Optional)</label>
            <input
              type="text"
              className="input"
              placeholder="e.g., January 5"
              value={dateLabel}
              onChange={(e) => setDateLabel(e.target.value)}
            />
          </div>
        </div>

        <div>
          <label className="label">Description</label>
          <textarea
            className="input"
            rows={2}
            placeholder="Summarize what this evidence record contains..."
            value={description}
            onChange={(e) => setDescription(e.target.value)}
          />
        </div>

        <div>
          <label className="label">Manual Observations (For photographs — recorded as user-provided)</label>
          <textarea
            className="input"
            rows={2}
            placeholder="Optional visual observations provided by reviewer (not AI-generated)..."
            value={manualObservations}
            onChange={(e) => setManualObservations(e.target.value)}
          />
        </div>

        <div>
          <label className="label">Tags (comma-separated)</label>
          <input
            className="input"
            placeholder="e.g., bedroom wall, crack, pre-occupancy"
            value={tags}
            onChange={(e) => setTags(e.target.value)}
          />
        </div>

        <label className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
          <input
            type="checkbox"
            checked={autoExtract}
            onChange={(e) => setAutoExtract(e.target.checked)}
            className="rounded border-slate-300 text-navy-700 focus:ring-navy-600"
          />
          Automatically run text extraction (PyMuPDF for PDFs / metadata inspection for images) after upload
        </label>

        <div className="flex justify-end gap-2 pt-2">
          <Link to="/evidence" className="btn-secondary">Cancel</Link>
          <button type="submit" disabled={submitting} className="btn-primary">
            {submitting ? "Uploading..." : "Upload Evidence"}
          </button>
        </div>
      </form>
    </div>
  );
}
