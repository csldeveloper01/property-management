import React from "react";
import { useAuth } from "../context/AuthContext";
import AdminDashboard from "./dashboards/AdminDashboard";
import ReviewerDashboard from "./dashboards/ReviewerDashboard";
import OwnerDashboard from "./dashboards/OwnerDashboard";
import InspectorDashboard from "./dashboards/InspectorDashboard";
import TenantDashboard from "./dashboards/TenantDashboard";

/**
 * Role-based dashboard dispatcher rendering five genuinely distinct
 * operational workspaces based on the authenticated user's verified role.
 */
export default function Dashboard() {
  const { user } = useAuth();
  const role = user?.role;

  if (role === "ADMINISTRATOR") return <AdminDashboard user={user} />;
  if (role === "REVIEWER") return <ReviewerDashboard user={user} />;
  if (role === "PROPERTY_OWNER") return <OwnerDashboard user={user} />;
  if (role === "INSPECTOR") return <InspectorDashboard user={user} />;
  return <TenantDashboard user={user} />;
}
