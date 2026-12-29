import React, { useMemo, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Activity,
  AlertTriangle,
  Building2,
  ChevronRight,
  ClipboardList,
  Clock,
  FileSearch,
  FileText,
  FolderOpen,
  GitBranch,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Menu,
  Moon,
  PanelLeftClose,
  PanelLeftOpen,
  Scale,
  Settings,
  ShieldCheck,
  Sun,
  Upload,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { useTheme } from "../context/ThemeContext";

const PAGE_TITLES = {
  "/dashboard": "Dashboard",
  "/properties": "Properties",
  "/investigations": "Investigations",
  "/evidence": "Evidence Repository",
  "/evidence/upload": "Upload Evidence",
  "/analysis": "Investigation Analysis",
  "/timeline": "Condition Timeline",
  "/reports": "Investigation Reports",
  "/admin/users": "User Management",
  "/activity": "Activity Logs",
  "/settings": "Settings & System Health",
};

export default function Layout() {
  const [mobileOpen, setMobileOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const { user, logout, isAdmin } = useAuth();
  const { theme, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();

  const navGroups = useMemo(() => {
    const role = user?.role || "TENANT";

    if (role === "TENANT") {
      return [
        {
          label: "Tenant Portal",
          items: [
            { to: "/dashboard", label: "Overview", icon: LayoutDashboard, end: true },
            { to: "/properties", label: "My Property", icon: Building2 },
            { to: "/investigations", label: "My Investigations", icon: ClipboardList },
            { to: "/evidence/upload", label: "Report a Condition", icon: Upload },
            { to: "/evidence", label: "My Submissions", icon: FolderOpen },
          ],
        },
        {
          label: "Updates",
          items: [
            { to: "/timeline", label: "Investigation Updates", icon: Clock },
            { to: "/reports", label: "Authorised Reports", icon: FileText },
          ],
        },
      ];
    }

    if (role === "INSPECTOR") {
      return [
        {
          label: "Field Inspections",
          items: [
            { to: "/dashboard", label: "Overview", icon: LayoutDashboard, end: true },
            { to: "/investigations", label: "Assigned Inspections", icon: ClipboardList },
            { to: "/properties", label: "Assigned Properties", icon: Building2 },
            { to: "/evidence/upload", label: "Upload Inspection Evidence", icon: Upload },
            { to: "/evidence", label: "Evidence Submissions", icon: FolderOpen },
          ],
        },
        {
          label: "Findings",
          items: [
            { to: "/timeline", label: "Condition Timeline", icon: Clock },
            { to: "/reports", label: "My Reports", icon: FileText },
          ],
        },
      ];
    }

    if (role === "PROPERTY_OWNER") {
      return [
        {
          label: "Owner Portfolio",
          items: [
            { to: "/dashboard", label: "Overview", icon: LayoutDashboard, end: true },
            { to: "/properties", label: "My Properties", icon: Building2 },
            { to: "/investigations", label: "Investigations", icon: ClipboardList },
            { to: "/evidence", label: "Evidence", icon: FolderOpen },
            { to: "/evidence/upload", label: "Submit Evidence", icon: Upload },
          ],
        },
        {
          label: "Oversight",
          items: [
            { to: "/timeline", label: "Condition Timeline", icon: Clock },
            { to: "/reports", label: "Reports", icon: FileText },
          ],
        },
      ];
    }

    const groups = [
      {
        label: "Workspace",
        items: [
          { to: "/dashboard", label: "Overview", icon: LayoutDashboard, end: true },
          { to: "/properties", label: "Properties", icon: Building2 },
          { to: "/investigations", label: "Investigations", icon: ClipboardList },
        ],
      },
      {
        label: "Evidence Management",
        items: [
          { to: "/evidence", label: "Evidence Repository", icon: FolderOpen },
          { to: "/evidence/upload", label: "Upload Evidence", icon: Upload },
        ],
      },
      {
        label: "Investigation Analysis",
        items: [
          { to: "/analysis", label: "Claims & Analysis", icon: FileSearch },
          { to: "/analysis?tab=graph", label: "Relationships", icon: GitBranch },
          { to: "/analysis?tab=contradictions", label: "Contradictions", icon: AlertTriangle },
          { to: "/timeline", label: "Condition Timeline", icon: Clock },
          { to: "/analysis?tab=recommendations", label: "Recommendations", icon: Lightbulb },
        ],
      },
      {
        label: "Reports",
        items: [{ to: "/reports", label: "Dispute Reports", icon: FileText }],
      },
    ];

    if (isAdmin) {
      groups.push({
        label: "Administration",
        items: [{ to: "/admin/users", label: "Users & Assignments", icon: Users }],
      });
    }

    groups.push({
      label: "System",
      items: [
        { to: "/activity", label: "Audit Logs", icon: Activity },
        { to: "/settings", label: "Settings & Health", icon: Settings },
      ],
    });

    return groups;
  }, [isAdmin, user?.role]);

  const currentTitle = useMemo(() => {
    if (location.pathname.startsWith("/properties/")) return "Property Details";
    return PAGE_TITLES[location.pathname] || "DAPCR Workspace";
  }, [location.pathname]);

  const handleLogout = async () => {
    await logout();
    navigate("/");
  };

  const renderSidebarContent = (isCollapsed = false) => (
    <div className="flex flex-col h-full bg-[#172B45] dark:bg-[#0B1628] text-slate-200 select-none">
      {/* Brand Header */}
      <div className="h-14 px-4 flex items-center justify-between border-b border-white/10 shrink-0">
        <Link to="/dashboard" className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded bg-[#285B91] text-white flex items-center justify-center shrink-0">
            <Scale className="w-4 h-4" />
          </div>
          {!isCollapsed && (
            <div className="min-w-0">
              <div className="text-sm font-semibold text-white tracking-tight truncate">
                DAPCR Platform
              </div>
              <div className="text-[10px] text-slate-400 uppercase tracking-wider truncate">
                Evidence Intelligence
              </div>
            </div>
          )}
        </Link>
        <button
          onClick={() => setMobileOpen(false)}
          className="lg:hidden p-1 text-slate-400 hover:text-white"
          aria-label="Close navigation"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Navigation Groups */}
      <nav className="flex-1 overflow-y-auto py-3 px-2.5 space-y-4" aria-label="Sidebar navigation">
        {navGroups.map((group) => (
          <div key={group.label}>
            {!isCollapsed && (
              <div className="px-2.5 mb-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400/80">
                {group.label}
              </div>
            )}
            <div className="space-y-0.5">
              {group.items.map((item) => {
                const Icon = item.icon;
                const targetPath = item.to.split("?")[0];
                const isActive = item.to.includes("?")
                  ? location.pathname === targetPath && location.search === `?${item.to.split("?")[1]}`
                  : location.pathname === targetPath && (!location.search || targetPath !== "/analysis");
                return (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    onClick={() => setMobileOpen(false)}
                    title={isCollapsed ? item.label : undefined}
                    className={`flex items-center gap-2.5 px-2.5 py-2 rounded-md text-[13px] font-medium transition-colors ${
                      isActive
                        ? "bg-[#285B91] text-white"
                        : "text-slate-300 hover:bg-[#20395A] hover:text-white"
                    } ${isCollapsed ? "justify-center" : ""}`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    {!isCollapsed && <span className="truncate">{item.label}</span>}
                  </NavLink>
                );
              })}
            </div>
          </div>
        ))}
      </nav>

      {/* Collapse Toggle (Desktop) */}
      <div className="hidden lg:flex items-center justify-end px-3 py-2 border-t border-white/10">
        <button
          onClick={() => setCollapsed((c) => !c)}
          className="p-1.5 rounded text-slate-400 hover:text-white hover:bg-[#20395A]"
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          title={collapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {collapsed ? <PanelLeftOpen className="w-4 h-4" /> : <PanelLeftClose className="w-4 h-4" />}
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-[#F5F7FA] dark:bg-[#0F172A] text-[#1E293B] dark:text-[#F1F5F9]">
      {/* Mobile Backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/50 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Mobile Drawer Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-40 w-64 transform transition-transform duration-200 lg:hidden ${
          mobileOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        {renderSidebarContent(false)}
      </aside>

      {/* Desktop Fixed Sidebar */}
      <aside
        className={`hidden lg:block shrink-0 sticky top-0 h-screen transition-all duration-200 ${
          collapsed ? "w-16" : "w-60"
        }`}
      >
        {renderSidebarContent(collapsed)}
      </aside>

      {/* Main Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Enterprise Top Header */}
        <header className="sticky top-0 z-20 h-14 bg-white dark:bg-[#1E293B] border-b border-[#E2E8F0] dark:border-[#334155] px-4 lg:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-700"
              aria-label="Open menu"
            >
              <Menu className="w-5 h-5" />
            </button>
            <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-sm min-w-0">
              <Link to="/dashboard" className="text-muted hover:text-[#285B91] hidden sm:inline">
                DAPCR
              </Link>
              <ChevronRight className="w-3.5 h-3.5 text-slate-400 hidden sm:inline shrink-0" />
              <span className="font-semibold text-[#1E293B] dark:text-white truncate">
                {currentTitle}
              </span>
            </nav>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <button
              onClick={toggleTheme}
              className="p-2 rounded-md border border-[#E2E8F0] dark:border-[#334155] text-slate-600 dark:text-slate-300 hover:bg-slate-50 dark:hover:bg-slate-700"
              aria-label="Toggle colour theme"
              title={`Switch to ${theme === "dark" ? "light" : "dark"} mode`}
            >
              {theme === "dark" ? <Sun className="w-4 h-4" /> : <Moon className="w-4 h-4" />}
            </button>

            {user && (
              <div className="hidden sm:flex items-center gap-2.5 pl-2.5 border-l border-[#E2E8F0] dark:border-[#334155]">
                <div className="text-right leading-tight">
                  <div className="text-xs font-semibold">{user.full_name}</div>
                  <div className="inline-flex items-center gap-1 text-[10px] font-medium text-[#285B91] dark:text-blue-400 uppercase tracking-wide">
                    <ShieldCheck className="w-3 h-3" />
                    {user.role.replace(/_/g, " ")}
                  </div>
                </div>
              </div>
            )}

            <button
              onClick={handleLogout}
              className="btn-secondary !px-2.5 !py-1.5 !text-xs"
              title="Sign out"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden md:inline">Logout</span>
            </button>
          </div>
        </header>

        {/* Page Container */}
        <main className="flex-1 p-4 lg:p-6 max-w-[1400px] w-full mx-auto">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
