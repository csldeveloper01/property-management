import React, { useEffect, useState } from "react";
import { CheckCircle2, Cpu, Eye, FileSearch, Info, Server, XCircle } from "lucide-react";
import { API_BASE_URL, checkHealth, fetchSystemInfo, getErrorMessage } from "../api/client";
import { useTheme } from "../context/ThemeContext";
import { ErrorBanner, LoadingState } from "../components/States";

export default function Settings() {
  const { theme, toggleTheme } = useTheme();
  const [info, setInfo] = useState(null);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    Promise.all([fetchSystemInfo(), checkHealth()])
      .then(([inf, h]) => {
        setInfo(inf);
        setHealth(h);
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  }, []);

  if (loading) return <LoadingState message="Checking system & AI provider status..." />;

  const statusPill = (ok, labelOk, labelOff) =>
    ok ? (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700 dark:text-emerald-400">
        <CheckCircle2 className="w-3.5 h-3.5" /> {labelOk}
      </span>
    ) : (
      <span className="inline-flex items-center gap-1 text-xs font-medium text-amber-700 dark:text-amber-400">
        <XCircle className="w-3.5 h-3.5" /> {labelOff}
      </span>
    );

  return (
    <div className="max-w-3xl space-y-5">
      <div>
        <h2 className="text-xl font-bold">Settings & System Status</h2>
        <p className="text-sm text-muted">
          Theme preference, backend health, and honest status of AI, OCR, and Computer Vision modules.
        </p>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />

      <div className="card p-5 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold">Appearance</h3>
          <p className="text-xs text-muted">Current theme: {theme === "dark" ? "Dark" : "Light"}</p>
        </div>
        <button onClick={toggleTheme} className="btn-secondary">
          Switch to {theme === "dark" ? "Light" : "Dark"} Theme
        </button>
      </div>

      <div className="card p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Server className="w-4 h-4 text-[#2563EB] dark:text-[#3B82F6]" /> Backend Health
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
          <div className="rounded-lg bg-slate-50 dark:bg-[#101820] border border-[#E2E8F0] dark:border-[#30404F] p-3">
            <div className="text-xs text-muted">Status</div>
            <div className="font-semibold text-emerald-600 dark:text-emerald-400 mt-0.5">
              {health?.status?.toUpperCase() || "UNKNOWN"}
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 dark:bg-[#101820] border border-[#E2E8F0] dark:border-[#30404F] p-3">
            <div className="text-xs text-muted">API Base</div>
            <div className="font-mono text-xs mt-1">{API_BASE_URL || "Proxy (/api/v1)"}</div>
          </div>
        </div>
      </div>

      <div className="card p-5 space-y-4">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Cpu className="w-4 h-4 text-[#2563EB] dark:text-[#3B82F6]" /> Evidence Intelligence Capabilities
        </div>

        <div className="space-y-3 text-xs">
          <div className="rounded-lg border border-[#E2E8F0] dark:border-[#30404F] p-3.5 space-y-1">
            <div className="flex items-center justify-between">
              <span className="font-semibold inline-flex items-center gap-1.5">
                <FileSearch className="w-3.5 h-3.5" /> LLM Extraction Provider
              </span>
              {statusPill(info?.llm?.configured, `Configured (${info?.llm?.provider})`, "Unavailable (Deterministic Fallback)")}
            </div>
            <p className="text-muted">{info?.llm?.note}</p>
          </div>

          <div className="rounded-lg border border-[#E2E8F0] dark:border-[#30404F] p-3.5 space-y-1">
            <div className="flex items-center justify-between">
              <span className="font-semibold inline-flex items-center gap-1.5">
                <FileSearch className="w-3.5 h-3.5" /> OCR Fallback Engine
              </span>
              {statusPill(info?.ocr?.available, "Tesseract Available", "Unavailable on Host")}
            </div>
            <p className="text-muted">{info?.ocr?.note}</p>
          </div>

          <div className="rounded-lg border border-[#E2E8F0] dark:border-[#30404F] p-3.5 space-y-1">
            <div className="flex items-center justify-between">
              <span className="font-semibold inline-flex items-center gap-1.5">
                <Eye className="w-3.5 h-3.5" /> Computer Vision (Automated Damage Detection)
              </span>
              {statusPill(info?.cv?.automated_damage_detection_available, "Configured", "Unavailable (Metadata Only)")}
            </div>
            <p className="text-muted">{info?.cv?.note}</p>
          </div>
        </div>
      </div>

      <div className="card p-5 space-y-2">
        <div className="flex items-center gap-2 text-sm font-semibold">
          <Info className="w-4 h-4 text-[#2563EB] dark:text-[#3B82F6]" /> System Disclaimer
        </div>
        <p className="text-xs text-muted leading-relaxed">{info?.disclaimer}</p>
      </div>
    </div>
  );
}
