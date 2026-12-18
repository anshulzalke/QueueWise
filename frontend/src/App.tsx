import React from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "./components/layout/AppShell";
import { Spinner } from "./components/ui/Spinner";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ThemeProvider } from "./context/ThemeContext";
import { LandingPage } from "./pages/LandingPage";
import { LoginPage } from "./pages/auth/LoginPage";
import { RegisterBusinessPage } from "./pages/auth/RegisterBusinessPage";
import { AnalyticsPage } from "./pages/dashboard/AnalyticsPage";
import { QueueConsolePage } from "./pages/dashboard/QueueConsolePage";
import { ServicesCountersPage } from "./pages/dashboard/ServicesCountersPage";
import { SettingsPage } from "./pages/dashboard/SettingsPage";
import { JoinQueuePage } from "./pages/public/JoinQueuePage";
import { TrackTokenPage } from "./pages/public/TrackTokenPage";
import { DisplayScreenPage } from "./pages/public/DisplayScreenPage";

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center">
        <Spinner label="Restoring session..." />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/" element={<LandingPage />} />
            <Route path="/login" element={<LoginPage />} />
            <Route path="/register" element={<RegisterBusinessPage />} />

            {/* Public customer & display routes */}
            <Route path="/q/:businessSlug" element={<JoinQueuePage />} />
            <Route path="/track/:publicTrackingId" element={<TrackTokenPage />} />
            <Route path="/display/:businessSlug" element={<DisplayScreenPage />} />

            {/* Protected Staff / Owner Dashboard */}
            <Route
              path="/dashboard"
              element={
                <ProtectedRoute>
                  <AppShell />
                </ProtectedRoute>
              }
            >
              <Route index element={<Navigate to="console" replace />} />
              <Route path="console" element={<QueueConsolePage />} />
              <Route path="services" element={<ServicesCountersPage />} />
              <Route path="settings" element={<SettingsPage />} />
              <Route path="analytics" element={<AnalyticsPage />} />
            </Route>

            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
