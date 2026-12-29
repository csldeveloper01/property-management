import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import ProtectedRoute from "./components/ProtectedRoute";
import Layout from "./components/Layout";
import LandingPage from "./pages/LandingPage";
import LoginPage from "./pages/LoginPage";
import RegisterPage from "./pages/RegisterPage";
import Dashboard from "./pages/Dashboard";
import Properties from "./pages/Properties";
import PropertyDetails from "./pages/PropertyDetails";
import Investigations from "./pages/Investigations";
import InspectionsPage from "./pages/InspectionsPage";
import EvidenceRepository from "./pages/EvidenceRepository";
import EvidenceUpload from "./pages/EvidenceUpload";
import EvidenceAnalysis from "./pages/EvidenceAnalysis";
import Timeline from "./pages/Timeline";
import DisputeReports from "./pages/DisputeReports";
import UserManagement from "./pages/UserManagement";
import ActivityLogs from "./pages/ActivityLogs";
import Settings from "./pages/Settings";
import AccessDeniedPage from "./pages/AccessDeniedPage";
import NotFoundPage from "./pages/NotFoundPage";

export default function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            {/* Public routes */}
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterPage />} />

            {/* Protected workspace routes */}
            <Route
              element={
                <ProtectedRoute>
                  <Layout />
                </ProtectedRoute>
              }
            >
              <Route path="/dashboard" element={<Dashboard />} />
              <Route path="/properties" element={<Properties />} />
              <Route path="/properties/:id" element={<PropertyDetails />} />
              <Route path="/investigations" element={<Investigations />} />
              <Route path="/inspections" element={<InspectionsPage />} />
              <Route path="/evidence" element={<EvidenceRepository />} />
              <Route path="/evidence/upload" element={<EvidenceUpload />} />
              <Route path="/analysis" element={<EvidenceAnalysis />} />
              <Route path="/timeline" element={<Timeline />} />
              <Route path="/reports" element={<DisputeReports />} />
              <Route path="/admin/users" element={<UserManagement />} />
              <Route path="/activity" element={<ActivityLogs />} />
              <Route path="/settings" element={<Settings />} />
              <Route path="/access-denied" element={<AccessDeniedPage />} />
            </Route>

            <Route path="*" element={<NotFoundPage />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}
