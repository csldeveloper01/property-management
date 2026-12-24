import React, { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowLeft, Moon, Scale, Sun } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";
import { getErrorMessage } from "../api/client";
import { ErrorBanner } from "../components/States";

const DEMO_ACCOUNTS = [
  { label: "Administrator", email: "admin@dapcr.io", pass: "AdminPass123!" },
  { label: "Reviewer / Manager", email: "reviewer@dapcr.io", pass: "ReviewPass123!" },
  { label: "Property Owner", email: "owner@dapcr.io", pass: "OwnerPass123!" },
  { label: "Inspector", email: "inspector@dapcr.io", pass: "InspectPass123!" },
  { label: "Tenant", email: "tenant@dapcr.io", pass: "TenantPass123!" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      await login(email, password);
      navigate("/dashboard");
    } catch (err) {
      setError(getErrorMessage(err, "Sign in failed. Check your email and password."));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#F5F7FA] dark:bg-[#101820] flex flex-col justify-center items-center px-4 py-10">
      <div className="w-full max-w-md space-y-5">
        <div className="flex items-center justify-between">
          <Link to="/" className="inline-flex items-center gap-1.5 text-xs text-muted hover:underline">
            <ArrowLeft className="w-3.5 h-3.5" /> Back to overview
          </Link>
          <button
            onClick={toggleTheme}
            className="p-2 rounded-lg border border-[#E2E8F0] dark:border-[#30404F]"
            aria-label="Toggle theme"
          >
            {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
          </button>
        </div>

        <div className="card p-7 space-y-5">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-[#2563EB] text-white flex items-center justify-center">
              <Scale className="w-5 h-5" />
            </div>
            <div>
              <h1 className="text-lg font-bold">Sign in to DAPCR</h1>
              <p className="text-xs text-muted">Access your authorised property investigations</p>
            </div>
          </div>

          <ErrorBanner message={error} onDismiss={() => setError("")} />

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="label">Email address</label>
              <input
                type="email"
                required
                className="input"
                placeholder="you@example.com"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </div>
            <div>
              <label className="label">Password</label>
              <input
                type="password"
                required
                className="input"
                placeholder="••••••••"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </div>
            <button type="submit" disabled={loading} className="btn-primary w-full">
              {loading ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <p className="text-xs text-center text-muted">
            New here?{" "}
            <Link to="/register" className="text-[#2563EB] dark:text-[#3B82F6] font-medium hover:underline">
              Create an account
            </Link>
          </p>
        </div>

        {/* Local Demo Credentials Helper */}
        <div className="card p-4 space-y-2.5">
          <div className="text-xs font-semibold">Local demonstration accounts</div>
          <p className="text-[11px] text-muted">
            Click a role below to fill demo credentials for testing RBAC locally.
          </p>
          <div className="flex flex-wrap gap-1.5">
            {DEMO_ACCOUNTS.map((acc) => (
              <button
                key={acc.email}
                type="button"
                onClick={() => {
                  setEmail(acc.email);
                  setPassword(acc.pass);
                }}
                className="text-[11px] px-2.5 py-1 rounded-md border border-[#E2E8F0] dark:border-[#30404F] hover:bg-slate-100 dark:hover:bg-[#243342]"
              >
                {acc.label}
              </button>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
