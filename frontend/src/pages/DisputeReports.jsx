import React, { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { Download, Eye, FileText, Plus } from "lucide-react";
import {
  fetchAllReports,
  fetchProperties,
  fetchPropertyReports,
  generateReport,
  getErrorMessage,
  getReportDownloadUrl,
} from "../api/client";
import StatusBadge from "../components/StatusBadge";
import UncertaintyBadge from "../components/UncertaintyBadge";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "../components/States";

export default function DisputeReports() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [properties, setProperties] = useState([]);
  const [selectedPropId, setSelectedPropId] = useState(searchParams.get("propertyId") || "");
  const [reports, setReports] = useState([]);
  const [preview, setPreview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [customTitle, setCustomTitle] = useState("");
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

  const loadReports = async (pid) => {
    setLoading(true);
    try {
      const list = pid ? await fetchPropertyReports(pid) : await fetchAllReports();
      setReports(list);
      if (list.length > 0 && !preview) setPreview(list[0]);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (selectedPropId) {
      setSearchParams({ propertyId: selectedPropId }, { replace: true });
      loadReports(selectedPropId);
    } else {
      loadReports("");
    }
  }, [selectedPropId]);

  const handleGenerate = async () => {
    if (!selectedPropId) return;
    setGenerating(true);
    setError("");
    setSuccess("");
    try {
      const created = await generateReport(selectedPropId, {
        title: customTitle.trim() || undefined,
      });
      setCustomTitle("");
      setReports((prev) => [created, ...prev]);
      setPreview(created);
      setSuccess(`Generated explainable dispute report ${created.report_code}.`);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setGenerating(false);
    }
  };

  const snap = preview?.report_snapshot;

  return (
    <div className="space-y-5">
      <div>
        <h2 className="text-xl font-bold text-slate-900">Dispute Reports</h2>
        <p className="text-sm text-slate-500">
          Generate, preview, and download explainable PDF dispute reports backed by live database records.
        </p>
      </div>

      {/* Generator Bar */}
      <div className="card p-4 flex flex-col md:flex-row md:items-end gap-3">
        <div className="flex-1">
          <label className="label">Property</label>
          <select
            className="input"
            value={selectedPropId}
            onChange={(e) => {
              setSelectedPropId(e.target.value);
              setPreview(null);
            }}
          >
            {properties.map((p) => (
              <option key={p.id} value={p.id}>{p.name}</option>
            ))}
          </select>
        </div>
        <div className="flex-1">
          <label className="label">Custom Report Title (Optional)</label>
          <input
            className="input"
            placeholder="e.g., Bedroom Wall Crack Investigation Report"
            value={customTitle}
            onChange={(e) => setCustomTitle(e.target.value)}
          />
        </div>
        <button onClick={handleGenerate} disabled={generating || !selectedPropId} className="btn-primary shrink-0">
          <Plus className="w-4 h-4" /> {generating ? "Generating PDF..." : "Generate Report"}
        </button>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      {loading ? (
        <LoadingState message="Loading generated reports..." />
      ) : (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {/* Reports List */}
          <div className="space-y-2.5">
            <h3 className="text-xs font-semibold text-slate-600 uppercase tracking-wide">
              Generated Reports ({reports.length})
            </h3>
            {reports.length === 0 ? (
              <EmptyState
                title="No reports yet"
                description="Click 'Generate Report' to compile an explainable PDF report."
              />
            ) : (
              reports.map((rep) => (
                <div
                  key={rep.id}
                  onClick={() => setPreview(rep)}
                  className={`card p-3.5 cursor-pointer transition-colors ${
                    preview?.id === rep.id ? "border-navy-600 ring-1 ring-navy-600 bg-navy-50/30" : "hover:bg-slate-50"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-xs font-bold text-navy-700">{rep.report_code}</span>
                    <a
                      href={getReportDownloadUrl(rep.id)}
                      onClick={(e) => e.stopPropagation()}
                      className="text-xs font-medium text-navy-700 hover:underline inline-flex items-center gap-1"
                    >
                      <Download className="w-3.5 h-3.5" /> PDF
                    </a>
                  </div>
                  <div className="text-sm font-medium text-slate-900 mt-1 line-clamp-1">{rep.title}</div>
                  <div className="text-[11px] text-slate-500 mt-0.5">
                    {new Date(rep.generated_at).toLocaleString()}
                  </div>
                </div>
              ))
            )}
          </div>

          {/* Report Preview */}
          <div className="lg:col-span-2">
            {!preview || !snap ? (
              <EmptyState
                title="Select or generate a report to preview"
                description="Previews display all 11 required sections including disclaimer and evidence references."
              />
            ) : (
              <div className="card p-6 space-y-6">
                <div className="flex flex-col sm:flex-row sm:items-start sm:justify-between gap-3 pb-4 border-b border-slate-200">
                  <div>
                    <div className="text-xs font-mono font-semibold text-navy-700">{preview.report_code}</div>
                    <h3 className="text-lg font-bold text-slate-900">{preview.title}</h3>
                    <p className="text-xs text-slate-500 mt-0.5">
                      {snap.property.name} · {snap.property.address}
                    </p>
                  </div>
                  <a href={getReportDownloadUrl(preview.id)} className="btn-primary shrink-0">
                    <Download className="w-4 h-4" /> Download PDF
                  </a>
                </div>

                <section>
                  <h4 className="text-xs font-bold uppercase tracking-wide text-navy-700 mb-1.5">
                    Investigation Summary
                  </h4>
                  <p className="text-sm text-slate-700 leading-relaxed">{snap.investigation_summary.summary_text}</p>
                </section>

                <section>
                  <h4 className="text-xs font-bold uppercase tracking-wide text-navy-700 mb-2">
                    Evidence Inventory ({snap.evidence_inventory.length})
                  </h4>
                  <div className="overflow-x-auto border border-slate-200 rounded-lg">
                    <table className="w-full text-xs">
                      <thead className="bg-slate-50 border-b border-slate-200">
                        <tr className="text-left text-slate-500">
                          <th className="py-2 px-3">Code</th>
                          <th className="py-2 px-3">Filename</th>
                          <th className="py-2 px-3">Stakeholder</th>
                          <th className="py-2 px-3">Date</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {snap.evidence_inventory.map((e) => (
                          <tr key={e.id}>
                            <td className="py-2 px-3 font-mono font-semibold text-navy-700">{e.code}</td>
                            <td className="py-2 px-3 text-slate-800">{e.filename}</td>
                            <td className="py-2 px-3 text-slate-600">{e.stakeholder}</td>
                            <td className="py-2 px-3 text-slate-600">{e.date_label}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </section>

                <section>
                  <h4 className="text-xs font-bold uppercase tracking-wide text-navy-700 mb-2">
                    Detected Contradictions ({snap.contradictions.length})
                  </h4>
                  <div className="space-y-2">
                    {snap.contradictions.map((c) => (
                      <div key={c.code} className="rounded-lg border border-slate-200 bg-rose-50/40 p-3 text-xs">
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <span className="font-semibold text-slate-900">
                            {c.code} — {c.title}
                          </span>
                          <StatusBadge value={c.severity} />
                        </div>
                        <p className="text-slate-700">{c.explanation}</p>
                        <p className="text-slate-500 mt-1">
                          Linked Evidence: <strong className="font-mono">{c.evidence_codes.join(", ")}</strong>
                        </p>
                      </div>
                    ))}
                  </div>
                </section>

                <section>
                  <h4 className="text-xs font-bold uppercase tracking-wide text-navy-700 mb-2">
                    Reconstructed Condition Timeline ({snap.reconstructed_timeline.length})
                  </h4>
                  <div className="space-y-2">
                    {snap.reconstructed_timeline.map((e) => (
                      <div key={e.code} className="rounded-lg border border-slate-200 p-3 text-xs space-y-1">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="font-semibold text-slate-900">
                            {e.code}: {e.title} ({e.date_label})
                          </span>
                          <div className="flex gap-1.5">
                            <StatusBadge value={e.status} />
                            <UncertaintyBadge level={e.uncertainty_level} />
                          </div>
                        </div>
                        <p className="text-slate-700">{e.explanation}</p>
                        <p className="text-slate-500">{e.uncertainty_explanation}</p>
                      </div>
                    ))}
                  </div>
                </section>

                <section>
                  <h4 className="text-xs font-bold uppercase tracking-wide text-navy-700 mb-2">
                    Additional Evidence Recommendations ({snap.recommendations.length})
                  </h4>
                  <div className="space-y-2">
                    {snap.recommendations.map((r) => (
                      <div key={r.code} className="rounded-lg border border-slate-200 p-3 text-xs">
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-900">{r.code}: {r.suggested_evidence_type}</span>
                          <StatusBadge value={r.priority} />
                        </div>
                        <p className="text-slate-700 mt-1">{r.reason}</p>
                        <p className="text-slate-500 mt-0.5">{r.expected_relevance}</p>
                      </div>
                    ))}
                  </div>
                </section>

                {/* Mandatory Disclaimer */}
                <section className="rounded-lg border border-navy-200 bg-navy-50 p-4 text-xs text-navy-900">
                  <div className="flex items-center gap-1.5 font-semibold mb-1">
                    <FileText className="w-3.5 h-3.5" /> System Limitations & Review Disclaimer
                  </div>
                  <p>{preview.disclaimer}</p>
                </section>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
