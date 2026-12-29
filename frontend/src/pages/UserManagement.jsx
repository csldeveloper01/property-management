import React, { useEffect, useState } from "react";
import { Link2, Shield, Users } from "lucide-react";
import {
  assignUserToProperty,
  fetchAdminUsers,
  fetchProperties,
  getErrorMessage,
  updateAdminUser,
} from "../api/client";
import { useAuth } from "../context/AuthContext";
import Modal from "../components/Modal";
import { EmptyState, ErrorBanner, LoadingState, SuccessBanner } from "../components/States";

const ROLES = ["ADMINISTRATOR", "REVIEWER", "PROPERTY_OWNER", "INSPECTOR", "TENANT"];

export default function UserManagement() {
  const { isAdmin } = useAuth();
  const [users, setUsers] = useState([]);
  const [properties, setProperties] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [assignModalUser, setAssignModalUser] = useState(null);
  const [selectedPropId, setSelectedPropId] = useState("");
  const [assigning, setAssigning] = useState(false);

  const load = () => {
    setLoading(true);
    Promise.all([fetchAdminUsers(), fetchProperties().catch(() => [])])
      .then(([uList, pList]) => {
        setUsers(uList);
        setProperties(pList);
        if (pList.length > 0 && !selectedPropId) setSelectedPropId(String(pList[0].id));
      })
      .catch((err) => setError(getErrorMessage(err)))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    if (isAdmin) load();
    else setLoading(false);
  }, [isAdmin]);

  const handleRoleChange = async (u, newRole) => {
    setError("");
    try {
      const updated = await updateAdminUser(u.id, { role: newRole });
      setUsers((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setSuccess(`Updated ${u.email} role to ${newRole}.`);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const handleToggleActive = async (u) => {
    setError("");
    try {
      const updated = await updateAdminUser(u.id, { is_active: !u.is_active });
      setUsers((prev) => prev.map((x) => (x.id === updated.id ? updated : x)));
      setSuccess(`${u.email} is now ${updated.is_active ? "ACTIVE" : "DEACTIVATED"}.`);
    } catch (err) {
      setError(getErrorMessage(err));
    }
  };

  const handleAssignSubmit = async (e) => {
    e.preventDefault();
    if (!assignModalUser || !selectedPropId) return;
    setAssigning(true);
    setError("");
    try {
      await assignUserToProperty(Number(selectedPropId), {
        user_id: assignModalUser.id,
        assignment_role: assignModalUser.role,
      });
      const propName = properties.find((p) => String(p.id) === String(selectedPropId))?.name || `Property #${selectedPropId}`;
      setSuccess(`Assigned ${assignModalUser.email} (${assignModalUser.role}) to "${propName}". Changes are immediately active on their dashboard.`);
      setAssignModalUser(null);
    } catch (err) {
      setError(getErrorMessage(err));
    } finally {
      setAssigning(false);
    }
  };

  if (!isAdmin) {
    return <ErrorBanner message="Administrator permissions are required to access User Management." />;
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-xl font-semibold">User Management & Property Assignments</h1>
        <p className="text-sm text-muted">
          Manage platform accounts, RBAC role assignments, activation status, and property-level access grants.
        </p>
      </div>

      <ErrorBanner message={error} onDismiss={() => setError("")} />
      <SuccessBanner message={success} onDismiss={() => setSuccess("")} />

      {loading ? (
        <LoadingState message="Loading user accounts..." />
      ) : users.length === 0 ? (
        <EmptyState title="No users found" />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead className="bg-slate-50 dark:bg-slate-800/60 border-b border-[#E2E8F0] dark:border-[#334155]">
                <tr className="text-left text-xs font-medium text-muted uppercase tracking-wide">
                  <th className="py-3 px-4">User</th>
                  <th className="py-3 px-4">Email</th>
                  <th className="py-3 px-4">Role</th>
                  <th className="py-3 px-4">Status</th>
                  <th className="py-3 px-4">Last Login</th>
                  <th className="py-3 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0] dark:divide-[#334155]">
                {users.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="py-3 px-4 font-medium inline-flex items-center gap-2">
                      <Users className="w-3.5 h-3.5 text-muted" />
                      {u.full_name}
                    </td>
                    <td className="py-3 px-4 text-xs text-muted">{u.email}</td>
                    <td className="py-3 px-4">
                      <select
                        className="input !w-auto !py-1 !text-xs"
                        value={u.role}
                        onChange={(e) => handleRoleChange(u, e.target.value)}
                        aria-label={`Role for ${u.email}`}
                      >
                        {ROLES.map((r) => (
                          <option key={r} value={r}>{r.replace(/_/g, " ")}</option>
                        ))}
                      </select>
                    </td>
                    <td className="py-3 px-4">
                      <span
                        className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium border ${
                          u.is_active
                            ? "bg-emerald-50 text-[#15803D] border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-400"
                            : "bg-rose-50 text-[#DC2626] border-rose-200 dark:bg-rose-950/40 dark:text-rose-400"
                        }`}
                      >
                        <Shield className="w-3 h-3" />
                        {u.is_active ? "Active" : "Inactive"}
                      </span>
                    </td>
                    <td className="py-3 px-4 text-xs text-muted">
                      {u.last_login_at ? new Date(u.last_login_at).toLocaleString() : "Never"}
                    </td>
                    <td className="py-3 px-4 text-right space-x-2">
                      <button
                        onClick={() => {
                          setAssignModalUser(u);
                          if (properties.length > 0 && !selectedPropId) setSelectedPropId(String(properties[0].id));
                        }}
                        disabled={properties.length === 0 || u.role === "ADMINISTRATOR"}
                        className="btn-secondary !px-2.5 !py-1 !text-xs"
                        title={u.role === "ADMINISTRATOR" ? "Admins already have access to all properties" : "Assign user to a property"}
                      >
                        <Link2 className="w-3.5 h-3.5" /> Assign
                      </button>
                      <button
                        onClick={() => handleToggleActive(u)}
                        className="btn-secondary !px-2.5 !py-1 !text-xs"
                      >
                        {u.is_active ? "Deactivate" : "Activate"}
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal
        open={Boolean(assignModalUser)}
        title={assignModalUser ? `Assign ${assignModalUser.full_name} to Property` : ""}
        onClose={() => setAssignModalUser(null)}
      >
        <form onSubmit={handleAssignSubmit} className="space-y-4">
          <p className="text-xs text-muted">
            Assigning <strong>{assignModalUser?.email}</strong> ({assignModalUser?.role?.replace(/_/g, " ")}) grants immediate backend access to the selected property and its investigations.
          </p>
          <div>
            <label className="label">Property *</label>
            <select
              required
              className="input"
              value={selectedPropId}
              onChange={(e) => setSelectedPropId(e.target.value)}
            >
              {properties.map((p) => (
                <option key={p.id} value={p.id}>{p.name}</option>
              ))}
            </select>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" onClick={() => setAssignModalUser(null)} className="btn-secondary">Cancel</button>
            <button type="submit" disabled={assigning} className="btn-primary">
              {assigning ? "Assigning..." : "Save Assignment"}
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}
