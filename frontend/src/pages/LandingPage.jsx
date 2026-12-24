import React from "react";
import { Link } from "react-router-dom";
import {
  ArrowRight,
  CheckCircle2,
  Clock,
  FileSearch,
  FileText,
  GitBranch,
  Moon,
  Scale,
  ShieldCheck,
  Sun,
  Upload,
} from "lucide-react";
import { useTheme } from "../context/ThemeContext";
import { useAuth } from "../context/AuthContext";

const WORKFLOW_STEPS = [
  { step: "01", title: "Collect", desc: "Preserve original PDFs, inspection packets, repair invoices, and photographs with full provenance.", icon: Upload },
  { step: "02", title: "Extract", desc: "Extract candidate dates, locations, and condition statements with PyMuPDF, OCR fallback, or optional LLM.", icon: FileSearch },
  { step: "03", title: "Connect", desc: "Link evidence, claims, stakeholders, locations, and maintenance records without arbitrary edges.", icon: GitBranch },
  { step: "04", title: "Investigate", desc: "Detect rule-based contradictions, date tensions, and uncorroborated claims with human review.", icon: ShieldCheck },
  { step: "05", title: "Reconstruct", desc: "Build a DAPCR chronological timeline keeping unknown dates separate and contested claims visible.", icon: Clock },
  { step: "06", title: "Report", desc: "Generate traceable, downloadable PDF dispute reports with explicit uncertainty explanations.", icon: FileText },
];

export default function LandingPage() {
  const { theme, toggleTheme } = useTheme();
  const { user } = useAuth();

  return (
    <div className="min-h-screen bg-[#F5F7FA] dark:bg-[#101820] text-[#17243A] dark:text-[#F1F5F9]">
      {/* Top Navbar */}
      <header className="sticky top-0 z-20 border-b border-[#E2E8F0] dark:border-[#30404F] bg-white/90 dark:bg-[#1B2733]/90 backdrop-blur">
        <div className="max-w-6xl mx-auto px-5 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-[#2563EB] text-white flex items-center justify-center">
              <Scale className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-bold leading-tight">DAPCR Intelligence</div>
              <div className="text-[11px] text-muted">Property Condition Evidence</div>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-[#E2E8F0] dark:border-[#30404F] hover:bg-slate-100 dark:hover:bg-[#243342]"
              aria-label="Toggle theme"
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            {user ? (
              <Link to="/dashboard" className="btn-primary">
                Open Workspace <ArrowRight className="w-4 h-4" />
              </Link>
            ) : (
              <>
                <Link to="/login" className="btn-secondary">
                  Sign in
                </Link>
                <Link to="/register" className="btn-primary">
                  Create account
                </Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Hero */}
      <section className="max-w-6xl mx-auto px-5 pt-16 pb-14">
        <div className="max-w-3xl">
          <div className="inline-flex items-center gap-2 rounded-full border border-[#E2E8F0] dark:border-[#30404F] bg-white dark:bg-[#1B2733] px-3 py-1 text-xs font-medium text-[#2563EB] dark:text-[#3B82F6] mb-5">
            Disagreement-Aware Property Condition Reconstruction
          </div>
          <h1 className="text-4xl sm:text-5xl font-bold tracking-tight leading-tight">
            Traceable evidence intelligence for property condition disputes.
          </h1>
          <p className="text-lg text-muted mt-5 leading-relaxed max-w-2xl">
            Not a conventional property-management app. An investigative platform that connects
            fragmented documents, photographs, and stakeholder statements — surfacing contradictions,
            preserving unknown dates, and explaining uncertainty transparently.
          </p>
          <div className="flex flex-wrap gap-3 mt-8">
            <Link to={user ? "/dashboard" : "/register"} className="btn-primary !px-6 !py-3 !text-sm">
              {user ? "Go to Investigation Hub" : "Start an investigation"} <ArrowRight className="w-4 h-4" />
            </Link>
            <Link to="/login" className="btn-secondary !px-6 !py-3 !text-sm">
              Sign in with demo account
            </Link>
          </div>
        </div>
      </section>

      {/* Problem & Solution */}
      <section className="max-w-6xl mx-auto px-5 py-10 grid grid-cols-1 md:grid-cols-2 gap-5">
        <div className="card p-7">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-rose-600 dark:text-rose-400 mb-2">
            The Problem
          </h2>
          <h3 className="text-xl font-semibold mb-3">
            Property evidence is fragmented and frequently contested.
          </h3>
          <p className="text-sm text-muted leading-relaxed">
            Inspection reports miss photographs. Repair invoices omit dates. Tenants and property
            owners submit conflicting descriptions of the same room. Conventional tools collapse
            these disagreements into messy folders without provenance or clear chronology.
          </p>
        </div>

        <div className="card p-7">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[#2563EB] dark:text-[#3B82F6] mb-2">
            The Solution
          </h2>
          <h3 className="text-xl font-semibold mb-3">
            Two-layer architecture: AI extraction separated from DAPCR rules.
          </h3>
          <p className="text-sm text-muted leading-relaxed">
            The Evidence Intelligence Layer extracts candidate information while preserving original
            files and audit trails. The deterministic DAPCR Reconstruction Engine applies transparent,
            testable rules to identify contradictions, assess event support, and explain uncertainty.
          </p>
        </div>
      </section>

      {/* 6-Step Workflow */}
      <section className="max-w-6xl mx-auto px-5 py-12">
        <div className="mb-8">
          <h2 className="text-2xl font-bold tracking-tight">Investigative Workflow</h2>
          <p className="text-sm text-muted mt-1">
            Collect → Extract → Connect → Investigate → Reconstruct → Report
          </p>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {WORKFLOW_STEPS.map((w) => {
            const Icon = w.icon;
            return (
              <div key={w.step} className="card p-5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <div className="w-9 h-9 rounded-lg bg-[#EFF6FF] dark:bg-blue-950/50 text-[#2563EB] dark:text-[#3B82F6] flex items-center justify-center">
                    <Icon className="w-4 h-4" />
                  </div>
                  <span className="font-mono text-xs text-muted">{w.step}</span>
                </div>
                <h3 className="text-base font-semibold">{w.title}</h3>
                <p className="text-xs text-muted leading-relaxed">{w.desc}</p>
              </div>
            );
          })}
        </div>
      </section>

      {/* Methodology Principles */}
      <section className="max-w-6xl mx-auto px-5 py-10">
        <div className="card p-7">
          <h2 className="text-lg font-bold mb-4">DAPCR Methodology Principles</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-sm text-muted">
            {[
              "Never collapses conflicting owner and tenant claims into a single uncontested fact.",
              "Never invents missing event dates — unknown dates stay explicitly separated.",
              "Never claims Pillow metadata inspection is AI visual damage detection.",
              "Keeps machine-generated confidence separate from human reviewer approval.",
              "Clearly labels unavailable OCR or LLM integrations instead of fabricating outputs.",
              "Does not establish legal responsibility or determine liability.",
            ].map((p) => (
              <div key={p} className="flex items-start gap-2.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
                <span>{p}</span>
              </div>
            ))}
          </div>
        </div>
      </section>

      <footer className="border-t border-[#E2E8F0] dark:border-[#30404F] mt-10 py-6 text-center text-xs text-muted">
        DAPCR — Property Condition Evidence Intelligence Platform · Automated evidence organisation, not legal adjudication.
      </footer>
    </div>
  );
}
