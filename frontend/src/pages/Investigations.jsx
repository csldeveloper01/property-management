import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ClipboardList, Plus, Search } from "lucide-react";
import {
  createInvestigation,
  fetchInvestigations,
  fetchProperties,
  getErrorMessage,
} from "../api/client";
import Modal from "../components/Modal";
import StatusBadge from "../components/StatusBadge";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "../components/States";

export default function Investigations() {
  const [investigations, setInvestigations] = useState([]);
  const [properties, setProperties] = useState([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [modalOpen, setModalOpen] = useState(false);
  const [form, setForm] = useState({ property_id: "", title: "", description: "" });
  const [saving, setSaving] = useState(false);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [invs, props] = await Promise.all([fetchInvestigations(), fetchProperties()]);
      setInvestigations(invs);
      setProperties(props);
      if (props.length > 0 && !form.property_id) {
        setForm((f) => ({ ...f, property_id: String(props[0].id) }));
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

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!form.property_id) return;
    setSaving(true);
    setError("");
    try {
      await createInvestigation(Number(form.property_id), {
        title: form.title,
        description: form.description || undefined,
      });
      setSuccess(`Created investigation "${form.title}".`);
      setModalOpen(false);
      setForm({ property_id: form.property_id, title: "", description: "" });
      await loadAll();
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const propById = Object.fromEntries(properties.map((p) => [p.id, p]));
  const filtered = investigations.filter((inv) => {
    const pName = (propById[inv.property_id]?.name || "").toLowerCase();
    const matchesSearch =
      !search.trim() ||
      inv.title.toLowerCase().includes(search.toLowerCase()) ||
      (inv.investigation_code || "").toLowerCase().includes(search.toLowerCase()) ||
      pName.includes(search.toLowerCase());
    const matchesStatus = !statusFilter || inv.status === statusFilter;
    return matchesSearch && matchesStatus;
  });

  return (
    <div className="space-y-5">
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
        <div>
          <h1 className="text-xl font-semibold">Investigations</h1>
          <p className="text-sm text-muted">Central workspace for property condition dispute investigations.</p>
        </div>
        <button onClick={() => setModalOpen(true)} disabled={properties.length === 0} className="btn-primary">
          <Plus className="w-4 h-4" /> New Investigation
        </button>
      </div>

      <div className="card p-4 flex flex-col sm:flex-row gap-3">
        <div className="relative flex-1">
          <Search className="w-4 h-4 text-muted absolute left-3 top-2.5" />
          <input
            className="input pl-9"
            placeholder="Search by reference, title, or property..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select
          className="input sm:w-48"
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
        >
          <option value="">All statuses</option>
          <option value="OPEN">OPEN</option>
          <option value="IN_REVIEW">IN REVIEW</option>
          <option value="RESOLVED">RESOLVED</option>
          <option value="ARCHIVED">ARCHIVED</option>
        </select>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      {loading ? (
        <LoadingState message="Loading investigations..." />
      ) : filtered.length === 0 ? (
        <EmptyState
          title="No investigations match your filter"
          description="Create a new investigation or adjust your search criteria."
        />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 border-b border-[#E2E8F0] dark:border-[#334155]">
                <tr className="text-left text-xs font-medium text-muted uppercase tracking-wide">
                  <th className="py-3 px-4">Reference</th>
                  <th className="py-3 px-4">Title</th>
                  <th className="py-3 px-4">Property</th>
                  <th className="py-3 px-4">Evidence</th>
                  <th className="py-3 px-4">Claims</th>
                  <th className="py-3 px-4">Contradictions</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4 text-right">Workspace</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0] dark:divide-[#334155]">
                {filtered.map((inv) => {
                  const p = propById[inv.property_id];
                  return (
                    <tr key={inv.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                      <td className="py-3 px-4 font-mono text-xs font-semibold text-[#285B91] dark:text-blue-400">
                        {inv.investigation_code || `INV-${inv.id}`}
                      </td>
                      <td className="py-3 px-4">
                        <div className="font-medium inline-flex items-center gap-1.5">
                          <ClipboardList className="w-3.5 h-3.5 text-muted shrink-0" />
                          {inv.title}
                        </div>
                        {inv.description && (
                          <div className="text-xs text-muted line-clamp-1 max-w-sm mt-0.5">{inv.description}</div>
                        )}
                      </td>
                      <td className="py-3 px-4 text-xs">{p?.name || `Property #${inv.property_id}`}</td>
                      <td className="py-3 px-4 tabular-nums">{p?.evidence_count ?? 0}</td>
                      <td className="py-3 px-4 tabular-nums">{p?.claim_count ?? 0}</td>
                      <td className="py-3 px-4 tabular-nums text-[#DC2626] font-medium">
                        {p?.contradiction_count ?? 0}
                      </td>
                      <td className="py-3 px-4"><StatusBadge value={inv.status} /></td>
                      <td className="py-3 px-4 text-right">
                        <div className="inline-flex gap-2">
                          <Link
                            to={`/timeline?propertyId=${inv.property_id}&investigationId=${inv.id}`}
                            className="btn-secondary !px-2.5 !py-1 !text-xs"
                          >
                            Timeline
                          </Link>
                          <Link
                            to={`/analysis?propertyId=${inv.property_id}&investigationId=${inv.id}`}
                            className="btn-primary !px-2.5 !py-1 !text-xs"
                          >
                            Analyse
                          </Link>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal open={modalOpen} title="Create Investigation" onClose={() => setModalOpen(false)}>
        <form onSubmit={handleCreate} className="space-y-4">
          <div>
            <label className="label">Property *</label>
            <select
              required
              className="input"
              value={form.property_id}
              onChange={(e) => setForm({ ...form, property_id: e.target.value })}
            >
              {properties.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="label">Investigation Title *</label>
            <input
              required
              className="input"
              placeholder="e.g., Kitchen Water Stain Dispute"
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
            />
          </div>
          <div>
            <label className="label">Scope / Description</label>
            <textarea
              className="input"
              rows={3}
              placeholder="Summarize the disputed condition and parties involved..."
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setModalOpen(false)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? "Creating..." : "Create Investigation"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
