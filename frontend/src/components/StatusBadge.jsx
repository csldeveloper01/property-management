import React from "react";

const STATUS_STYLES = {
  // DAPCR Event statuses
  SUPPORTED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  PARTIALLY_SUPPORTED: "bg-amber-50 text-amber-700 border-amber-200",
  CONTRADICTED: "bg-rose-50 text-rose-700 border-rose-200",
  UNVERIFIED: "bg-slate-100 text-slate-700 border-slate-300",

  // Property statuses
  ACTIVE: "bg-emerald-50 text-emerald-700 border-emerald-200",
  ARCHIVED: "bg-slate-100 text-slate-600 border-slate-200",

  // Evidence processing statuses
  UPLOADED: "bg-sky-50 text-sky-700 border-sky-200",
  EXTRACTED: "bg-emerald-50 text-emerald-700 border-emerald-200",
  MANUAL_REVIEW_REQUIRED: "bg-amber-50 text-amber-700 border-amber-200",
  FAILED: "bg-rose-50 text-rose-700 border-rose-200",

  // Severities & Priorities
  HIGH: "bg-rose-50 text-rose-700 border-rose-200",
  MEDIUM: "bg-amber-50 text-amber-700 border-amber-200",
  LOW: "bg-sky-50 text-sky-700 border-sky-200",

  // Relationship types
  SUPPORTS: "bg-emerald-50 text-emerald-700 border-emerald-200",
  CONTRADICTS: "bg-rose-50 text-rose-700 border-rose-200",
  RELATES_TO: "bg-indigo-50 text-indigo-700 border-indigo-200",
  INSUFFICIENT: "bg-amber-50 text-amber-700 border-amber-200",
  DOCUMENTS_REPAIR: "bg-sky-50 text-sky-700 border-sky-200",

  // Polarity
  PRESENT: "bg-rose-50 text-rose-700 border-rose-200",
  ABSENT: "bg-emerald-50 text-emerald-700 border-emerald-200",
  REPAIRED: "bg-sky-50 text-sky-700 border-sky-200",
  UNKNOWN: "bg-slate-100 text-slate-600 border-slate-200",
};

export default function StatusBadge({ value, label }) {
  const key = (value || "").toUpperCase();
  const style = STATUS_STYLES[key] || "bg-slate-100 text-slate-700 border-slate-200";
  const text = label || (value || "—").replace(/_/g, " ");
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border whitespace-nowrap ${style}`}
    >
      {text}
    </span>
  );
}
