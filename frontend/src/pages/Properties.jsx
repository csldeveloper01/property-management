import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Archive, Building2, Edit2, Eye, Plus } from "lucide-react";
import {
  archiveProperty,
  createProperty,
  fetchProperties,
  getErrorMessage,
  updateProperty,
} from "../api/client";
import Modal from "../components/Modal";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "../components/States";

const EMPTY_FORM = {
  name: "",
  address: "",
  property_type: "Apartment",
  description: "",
};

export default function Properties() {
  const [properties, setProperties] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [modalOpen, setModalOpen] = useState(false);
  const [editing, setEditing] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [saving, setSaving] = useState(false);

  const load = () => {
    setLoading(true);
    fetchProperties()
      .then(setProperties)
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const openCreate = () => {
    setEditing(null);
    setForm(EMPTY_FORM);
    setModalOpen(true);
  };

  const openEdit = (prop) => {
    setEditing(prop);
    setForm({
      name: prop.name,
      address: prop.address,
      property_type: prop.property_type,
      description: prop.description || "",
    });
    setModalOpen(true);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      if (editing) {
        await updateProperty(editing.id, form);
        setSuccess(`Updated property "${form.name}".`);
      } else {
        await createProperty(form);
        setSuccess(`Created property "${form.name}".`);
      }
      setModalOpen(false);
      load();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const handleArchive = async (prop) => {
    if (!window.confirm(`Archive property "${prop.name}"? Records will remain preserved.`)) return;
    setError("");
    try {
      await archiveProperty(prop.id);
      setSuccess(`Archived property "${prop.name}".`);
      load();
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h2 className="text-xl font-bold text-slate-900">Properties</h2>
          <p className="text-sm text-slate-500">Manage properties and active condition dispute investigations.</p>
        </div>
        <button onClick={openCreate} className="btn-primary">
          <Plus className="w-4 h-4" /> New Property
        </button>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      {loading ? (
        <LoadingState message="Loading properties..." />
      ) : properties.length === 0 ? (
        <EmptyState
          title="No properties registered"
          description="Create your first property to begin collecting evidence and running DAPCR analysis."
          action={
            <button onClick={openCreate} className="btn-primary">
              <Plus className="w-4 h-4" /> Create Property
            </button>
          }
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {properties.map((prop) => (
            <div key={prop.id} className="card p-5 flex flex-col justify-between gap-4">
              <div>
                <div className="flex items-start justify-between gap-3">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <div className="w-9 h-9 rounded-lg bg-navy-50 text-navy-700 flex items-center justify-center shrink-0">
                      <Building2 className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <Link
                        to={`/properties/${prop.id}`}
                        className="text-base font-semibold text-slate-900 hover:text-navy-700 truncate block"
                      >
                        {prop.name}
                      </Link>
                      <p className="text-xs text-slate-500 truncate">{prop.address}</p>
                    </div>
                  </div>
                  <StatusBadge value={prop.status} />
                </div>

                {prop.description && (
                  <p className="text-xs text-slate-600 mt-3 line-clamp-2">{prop.description}</p>
                )}

                <div className="grid grid-cols-3 gap-2 mt-4 pt-3 border-t border-slate-100 text-center">
                  <div>
                    <div className="text-lg font-bold text-slate-900">{prop.evidence_count ?? 0}</div>
                    <div className="text-[11px] text-slate-500">Evidence</div>
                  </div>
                  <div>
                    <div className="text-lg font-bold text-slate-900">{prop.claim_count ?? 0}</div>
                    <div className="text-[11px] text-slate-500">Claims</div>
                  </div>
                  <div>
                    <div className="text-lg font-bold text-rose-600">{prop.contradiction_count ?? 0}</div>
                    <div className="text-[11px] text-slate-500">Contradictions</div>
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-between pt-2 border-t border-slate-100">
                <span className="text-[11px] text-slate-400">
                  {prop.property_type} · Created {new Date(prop.created_at).toLocaleDateString()}
                </span>
                <div className="flex items-center gap-1.5">
                  <Link to={`/properties/${prop.id}`} className="btn-secondary !px-2.5 !py-1.5 !text-xs">
                    <Eye className="w-3.5 h-3.5" /> Details
                  </Link>
                  <button onClick={() => openEdit(prop)} className="btn-secondary !px-2.5 !py-1.5 !text-xs">
                    <Edit2 className="w-3.5 h-3.5" /> Edit
                  </button>
                  {prop.status === "ACTIVE" && (
                    <button
                      onClick={() => handleArchive(prop)}
                      className="btn-secondary !px-2.5 !py-1.5 !text-xs text-rose-600 hover:bg-rose-50"
                      title="Archive property"
                    >
                      <Archive className="w-3.5 h-3.5" />
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal
        open={modalOpen}
        title={editing ? "Edit Property" : "Create Property"}
        onClose={() => setModalOpen(false)}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="label">Property Name *</label>
            <input
              required
              className="input"
              placeholder="e.g., Greenwood Residency — Apartment 204"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
            />
          </div>
          <div>
            <label className="label">Address *</label>
            <input
              required
              className="input"
              placeholder="Full street address"
              value={form.address}
              onChange={(e) => setForm({ ...form, address: e.target.value })}
            />
          </div>
          <div>
            <label className="label">Property Type *</label>
            <select
              className="input"
              value={form.property_type}
              onChange={(e) => setForm({ ...form, property_type: e.target.value })}
            >
              <option>Apartment</option>
              <option>House</option>
              <option>Townhouse</option>
              <option>Commercial Unit</option>
              <option>Studio</option>
              <option>Other</option>
            </select>
          </div>
          <div>
            <label className="label">Description / Investigation Scope</label>
            <textarea
              className="input"
              rows={3}
              placeholder="Brief overview of the property or dispute..."
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">
              Cancel
            </button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? "Saving..." : editing ? "Save Changes" : "Create Property"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
