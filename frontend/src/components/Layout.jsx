import React, { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import {
  Building2,
  Clock,
  FileSearch,
  FileText,
  FolderOpen,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Scale,
  Settings,
  Sun,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

const NAV_ITEMS = [
  { to: "/dashboard", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/properties", label: "Properties", icon: Building2 },
  { to: "/evidence", label: "Evidence Repository", icon: FolderOpen },
  { to: "/analysis", label: "Evidence Analysis", icon: FileSearch },
  { to: "/timeline", label: "DAPCR Timeline", icon: Clock },
  { to: "/reports", label: "Dispute Reports", icon: FileText },
  { to: "/settings", label: "Settings", icon: Settings },
];

export default function Layout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { user, logout } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  const linkClass = ({ isActive }) =>
    `flex items-center gap-3 px-3.5 py-2.5 rounded-lg text-sm font-medium transition-colors ${
      isActive
        ? "bg-[#2563EB] dark:bg-[#3B82F6] text-white shadow-sm"
        : "text-[#64748B] dark:text-[#9CAFC2] hover:bg-slate-100 dark:hover:bg-[#243342] hover:text-[#17243A] dark:hover:text-[#F1F5F9]"
    }`;

  return (
    <div className="min-h-screen flex bg-[#F5F7FA] dark:bg-[#101820] text-[#17243A] dark:text-[#F1F5F9]">
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 bg-white dark:bg-[#1B2733] border-r border-[#E2E8F0] dark:border-[#30404F] flex flex-col transform transition-transform duration-200 lg:translate-x-0 lg:static lg:inset-auto ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex items-center justify-between px-5 py-4 border-b border-[#E2E8F0] dark:border-[#30404F]">
          <NavLink to="/dashboard" className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-lg bg-[#2563EB] text-white flex items-center justify-center">
              <Scale className="w-5 h-5" />
            </div>
            <div>
              <div className="text-sm font-bold leading-tight">DAPCR Intel</div>
              <div className="text-[11px] text-muted">Evidence Intelligence</div>
            </div>
          </NavLink>
          <button
            onClick={() => setSidebarOpen(false)}
            className="lg:hidden p-1 text-muted hover:text-[#17243A] dark:hover:text-white"
            aria-label="Close sidebar"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        <nav className="flex-1 p-3 space-y-1 overflow-y-auto">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                onClick={() => setSidebarOpen(false)}
                className={linkClass}
              >
                <Icon className="w-4 h-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        {/* User profile + Logout */}
        {user && (
          <div className="p-3.5 border-t border-[#E2E8F0] dark:border-[#30404F] space-y-2.5">
            <div className="px-2">
              <div className="text-xs font-semibold truncate">{user.full_name}</div>
              <div className="text-[11px] text-muted truncate">{user.email}</div>
              <span className="inline-block mt-1 text-[10px] font-semibold uppercase tracking-wide px-2 py-0.5 rounded bg-[#EFF6FF] dark:bg-blue-950/60 text-[#2563EB] dark:text-[#3B82F6]">
                {user.role.replace(/_/g, " ")}
              </span>
            </div>
            <button
              onClick={handleLogout}
              className="w-full flex items-center justify-center gap-2 rounded-lg border border-[#E2E8F0] dark:border-[#30404F] px-3 py-1.5 text-xs font-medium hover:bg-slate-100 dark:hover:bg-[#243342]"
            >
              <LogOut className="w-3.5 h-3.5" /> Sign out
            </button>
          </div>
        )}
      </aside>

      {/* Main Content */}
      <div className="flex-1 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 h-14 bg-white dark:bg-[#1B2733] border-b border-[#E2E8F0] dark:border-[#30404F] px-4 lg:px-6 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setSidebarOpen(true)}
              className="lg:hidden p-1.5 rounded-lg text-muted hover:bg-slate-100 dark:hover:bg-[#243342]"
              aria-label="Open sidebar"
            >
              <Menu className="w-5 h-5" />
            </button>
            <h1 className="text-sm font-semibold truncate">
              Property Condition Evidence Intelligence
            </h1>
          </div>

          <div className="flex items-center gap-2.5">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-lg border border-[#E2E8F0] dark:border-[#30404F] hover:bg-slate-100 dark:hover:bg-[#243342]"
              aria-label="Toggle theme"
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>
            <span className="hidden sm:inline-flex items-center gap-1.5 rounded-full bg-[#EFF6FF] dark:bg-blue-950/50 border border-[#BFDBFE] dark:border-blue-900 px-3 py-1 text-xs font-medium text-[#2563EB] dark:text-[#3B82F6]">
              DAPCR v2.0
            </span>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-7xl w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
