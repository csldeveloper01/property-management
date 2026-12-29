import React, { useEffect, useState } from "react";
import { Activity, Search } from "lucide-react";
import { fetchAuditLogs, getErrorMessage } from "../api/client";
import { EmptyState, ErrorBanner, LoadingState } from "../components/States";

export default function ActivityLogs() {
  const [logs, setLogs] = useState([]);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    fetchAuditLogs(100)
      .then(setLogs)
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  const filtered = logs.filter(
    (l) =>
      !search.trim() ||
      l.message.toLowerCase().includes(search.toLowerCase()) ||
      l.action.toLowerCase().includes(search.toLowerCase()) ||
      (l.user_email || "").toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold">Activity Logs</h1>
        <p className="text-sm text-muted">Immutable audit trail of system actions, evidence reviews, and DAPCR runs.</p>
      </div>

      <div className="card p-4">
        <div className="relative max-w-md">
          <Search className="w-4 h-4 text-muted absolute left-3 top-2.5" />
          <input
            className="input pl-9"
            placeholder="Filter by action, message, or user email..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      {loading ? (
        <LoadingState message="Loading audit logs..." />
      ) : filtered.length === 0 ? (
        <EmptyState title="No audit entries found" />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 border-b border-[#E2E8F0] dark:border-[#334155]">
                <tr className="text-left text-xs font-medium text-muted uppercase tracking-wide">
                  <th className="py-2.5 px-4">Timestamp</th>
                  <th className="py-2.5 px-4">Action</th>
                  <th className="py-2.5 px-4">User</th>
                  <th className="py-2.5 px-4">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0] dark:divide-[#334155]">
                {filtered.map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="py-2.5 px-4 text-xs text-muted whitespace-nowrap">
                      {new Date(l.created_at).toLocaleString()}
                    </td>
                    <td className="py-2.5 px-4">
                      <span className="inline-flex items-center gap-1 font-mono text-[11px] font-semibold text-[#285B91] dark:text-blue-400">
                        <Activity className="w-3 h-3" />
                        {l.action}
                      </span>
                    </td>
                    <td className="py-2.5 px-4 text-xs">{l.user_email || "System"}</td>
                    <td className="py-2.5 px-4 text-xs">{l.message}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
