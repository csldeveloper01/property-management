import React from "react";

const STYLES = {
  LOW: "bg-emerald-50 text-emerald-700 border-emerald-200",
  MEDIUM: "bg-amber-50 text-amber-700 border-amber-200",
  HIGH: "bg-rose-50 text-rose-700 border-rose-200",
};

export default function UncertaintyBadge({ level }) {
  const key = (level || "MEDIUM").toUpperCase();
  const cls = STYLES[key] || STYLES.MEDIUM;
  const label = `${key.charAt(0) + key.slice(1).toLowerCase()} uncertainty`;
  return (
    <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${cls}`}>
      {label}
    </span>
  );
}
