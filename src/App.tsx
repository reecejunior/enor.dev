import { Routes, Route, Navigate } from 'react-router-dom';
import { useTheme } from './hooks/useTheme';
import { AuthProvider, useAuth } from './hooks/useAuth';
import HomeLayout from './layouts/HomeLayout';
import DocsLayout from './layouts/DocsLayout';
import HomePage from './pages/HomePage';
import OverviewPage from './pages/docs/OverviewPage';
import AuthenticationPage from './pages/docs/AuthenticationPage';
import InboundPage from './pages/docs/InboundPage';
import OutboundPage from './pages/docs/OutboundPage';
import PrivacyPolicy from './pages/PrivacyPolicy';
import TermsOfService from './pages/TermsOfService';
import LoginPage from './pages/LoginPage';
import SignupPage from './pages/SignupPage';
import DashboardPage from './pages/DashboardPage';
import ProjectDetailsPage from './pages/ProjectDetailsPage';

function ProtectedRoute({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) {
    return (
      <div className="flex h-screen items-center justify-center bg-doc-bg">
        <div className="w-9 h-9 border-3 border-doc-border border-t-indigo-500 rounded-full animate-spin" />
      </div>
    );
  }
  if (!user) return <Navigate to="/login" replace />;
  return <>{children}</>;
}

export default function App() {
  const { isDark } = useTheme();

  return (
    <AuthProvider>
      <div className={isDark ? 'dark' : ''}>
        <Routes>
          {/* Home layout */}
          <Route element={<HomeLayout />}>
            <Route path="/" element={<HomePage />} />
            <Route path="/privacy" element={<PrivacyPolicy />} />
            <Route path="/terms" element={<TermsOfService />} />
          </Route>

          {/* Auth pages */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/signup" element={<SignupPage />} />

          {/* Protected Dashboard pages */}
          <Route
            path="/dashboard"
            element={
              <ProtectedRoute>
                <DashboardPage />
              </ProtectedRoute>
            }
          />
          <Route
            path="/dashboard/projects/:id"
            element={
              <ProtectedRoute>
                <ProjectDetailsPage />
              </ProtectedRoute>
            }
          />

          {/* Docs layout */}
          <Route path="/docs" element={<DocsLayout />}>
            <Route index element={<Navigate to="/docs/overview" replace />} />
            <Route path="overview" element={<OverviewPage />} />
            <Route path="api-reference/authentication" element={<AuthenticationPage />} />
            <Route path="api-reference/inbound" element={<InboundPage />} />
            <Route path="api-reference/outbound" element={<OutboundPage />} />
          </Route>

          {/* Fallback */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </div>
    </AuthProvider>
  );
}
