import axios from "axios";

const rawBase = import.meta.env.VITE_API_BASE_URL || "";
export const API_BASE_URL = rawBase ? rawBase.replace(/\/$/, "") : "";

const api = axios.create({
  baseURL: `${API_BASE_URL}/api/v1`,
  timeout: 30000,
});

let currentToken = "";

export function setAuthToken(token) {
  currentToken = token || "";
  if (currentToken) {
    api.defaults.headers.common["Authorization"] = `Bearer ${currentToken}`;
  } else {
    delete api.defaults.headers.common["Authorization"];
  }
}

export function getErrorMessage(err, fallback = "An unexpected error occurred.") {
  if (err?.response?.data?.detail) {
    const detail = err.response.data.detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) return detail.map((d) => d.msg || JSON.stringify(d)).join("; ");
  }
  return err?.message || fallback;
}

const tokenQuery = () => (currentToken ? `?token=${encodeURIComponent(currentToken)}` : "");

export const getEvidenceFileUrl = (evidenceId) =>
  `${API_BASE_URL}/api/v1/evidence/${evidenceId}/file${tokenQuery()}`;
export const getReportDownloadUrl = (reportId) =>
  `${API_BASE_URL}/api/v1/reports/${reportId}/download${tokenQuery()}`;

// Preferred authenticated Blob download helpers (avoid exposing JWTs in URLs)
export const downloadEvidenceBlob = (evidenceId) =>
  api.get(`/evidence/${evidenceId}/file`, { responseType: "blob" }).then((r) => r.data);
export const downloadReportBlob = (reportId) =>
  api.get(`/reports/${reportId}/download`, { responseType: "blob" }).then((r) => r.data);

// Auth
export const registerUser = (data) => api.post("/auth/register", data).then((r) => r.data);
export const loginUser = (data) => api.post("/auth/login", data).then((r) => r.data);
export const logoutUser = () => api.post("/auth/logout").then((r) => r.data);
export const fetchMe = () => api.get("/auth/me").then((r) => r.data);
export const fetchAdminUsers = () => api.get("/admin/users").then((r) => r.data);
export const updateAdminUser = (userId, data) => api.put(`/admin/users/${userId}`, data).then((r) => r.data);
export const fetchPropertyAssignments = (propertyId) =>
  api.get(`/properties/${propertyId}/assignments`).then((r) => r.data);
export const assignUserToProperty = (propertyId, data) =>
  api.post(`/properties/${propertyId}/assignments`, data).then((r) => r.data);
export const removeUserAssignment = (propertyId, userId) =>
  api.delete(`/properties/${propertyId}/assignments/${userId}`).then((r) => r.data);
export const fetchAuditLogs = (limit = 50) =>
  api.get("/dashboard/audit-logs", { params: { limit } }).then((r) => r.data);

// Inspections (field inspection state machine)
export const fetchInspections = (params = {}) =>
  api.get("/inspections", { params }).then((r) => r.data);
export const createInspection = (data) => api.post("/inspections", data).then((r) => r.data);
export const saveInspectionDraft = (id, data) =>
  api.put(`/inspections/${id}/draft`, data).then((r) => r.data);
export const submitInspection = (id) => api.post(`/inspections/${id}/submit`).then((r) => r.data);
export const reviewInspection = (id, data) =>
  api.post(`/inspections/${id}/review`, data).then((r) => r.data);

// Dashboard & System
export const fetchDashboardSummary = () => api.get("/dashboard/summary").then((r) => r.data);
export const fetchSystemInfo = () => api.get("/system/info").then((r) => r.data);
export const checkHealth = () => axios.get(`${API_BASE_URL}/health`).then((r) => r.data);

// Properties
export const fetchProperties = (status) =>
  api.get("/properties", { params: status ? { status } : {} }).then((r) => r.data);
export const fetchProperty = (id) => api.get(`/properties/${id}`).then((r) => r.data);
export const createProperty = (data) => api.post("/properties", data).then((r) => r.data);
export const updateProperty = (id, data) => api.put(`/properties/${id}`, data).then((r) => r.data);
export const archiveProperty = (id) => api.delete(`/properties/${id}`).then((r) => r.data);

// Investigations, Graph & Reviews
export const fetchInvestigations = () => api.get("/investigations").then((r) => r.data);
export const fetchPropertyInvestigations = (propertyId) =>
  api.get(`/properties/${propertyId}/investigations`).then((r) => r.data);
export const createInvestigation = (propertyId, data) =>
  api.post(`/properties/${propertyId}/investigations`, data).then((r) => r.data);
export const fetchRelationshipGraph = (propertyId, investigationId) =>
  api.get(`/properties/${propertyId}/graph`, investigationId ? { params: { investigation_id: investigationId } } : {}).then((r) => r.data);
export const fetchPropertyReviews = (propertyId) =>
  api.get(`/properties/${propertyId}/reviews`).then((r) => r.data);

// Evidence
export const fetchAllEvidence = () => api.get("/evidence").then((r) => r.data);
export const fetchPropertyEvidence = (propertyId, investigationId) =>
  api.get(`/properties/${propertyId}/evidence`, investigationId ? { params: { investigation_id: investigationId } } : {}).then((r) => r.data);
export const fetchEvidence = (id) => api.get(`/evidence/${id}`).then((r) => r.data);
export const uploadEvidence = (propertyId, formData) =>
  api
    .post(`/properties/${propertyId}/evidence`, formData, {
      headers: { "Content-Type": "multipart/form-data" },
    })
    .then((r) => r.data);
export const extractEvidence = (id) => api.post(`/evidence/${id}/extract`).then((r) => r.data);
export const updateEvidenceObservations = (id, data) =>
  api.put(`/evidence/${id}/observations`, data).then((r) => r.data);
export const reviewEvidence = (id, data) =>
  api.post(`/evidence/${id}/review`, data).then((r) => r.data);

// Claims & DAPCR Analysis (optionally scoped strictly to an investigation_id)
const invParams = (investigationId) =>
  investigationId ? { params: { investigation_id: investigationId } } : {};

export const fetchClaims = (propertyId, investigationId) =>
  api.get(`/properties/${propertyId}/claims`, invParams(investigationId)).then((r) => r.data);
export const createClaim = (propertyId, data) =>
  api.post(`/properties/${propertyId}/claims`, data).then((r) => r.data);
export const reviewClaim = (claimId, data) =>
  api.put(`/claims/${claimId}/review`, data).then((r) => r.data);
export const runAnalysis = (propertyId, investigationId) =>
  api.post(`/properties/${propertyId}/analyze`, null, invParams(investigationId)).then((r) => r.data);
export const fetchContradictions = (propertyId, investigationId) =>
  api.get(`/properties/${propertyId}/contradictions`, invParams(investigationId)).then((r) => r.data);
export const reviewContradiction = (id, data) =>
  api.put(`/contradictions/${id}/review`, data).then((r) => r.data);
export const fetchTimeline = (propertyId, investigationId) =>
  api.get(`/properties/${propertyId}/timeline`, invParams(investigationId)).then((r) => r.data);
export const fetchRelationships = (propertyId, investigationId) =>
  api.get(`/properties/${propertyId}/relationships`, invParams(investigationId)).then((r) => r.data);
export const fetchRecommendations = (propertyId, investigationId) =>
  api.get(`/properties/${propertyId}/recommendations`, invParams(investigationId)).then((r) => r.data);
export const updateRecommendation = (id, data) =>
  api.put(`/recommendations/${id}`, data).then((r) => r.data);

// Reports
export const fetchAllReports = () => api.get("/reports").then((r) => r.data);
export const fetchPropertyReports = (propertyId) =>
  api.get(`/properties/${propertyId}/reports`).then((r) => r.data);
export const generateReport = (propertyId, data = {}) =>
  api.post(`/properties/${propertyId}/reports`, data).then((r) => r.data);
export const fetchReport = (reportId) => api.get(`/reports/${reportId}`).then((r) => r.data);

export default api;
