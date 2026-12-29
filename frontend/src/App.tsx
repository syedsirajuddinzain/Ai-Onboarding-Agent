import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { AuthProvider, useAuth } from './context/AuthContext'
import ProtectedRoute from './components/ProtectedRoute'

import LoginPage from './pages/LoginPage'
import DashboardPage from './pages/DashboardPage'
import AssistantPage from './pages/AssistantPage'
import LeavesPage from './pages/LeavesPage'
import AttendancePage from './pages/AttendancePage'
import PayrollPage from './pages/PayrollPage'
import AssetsPage from './pages/AssetsPage'
import OrgChartPage from './pages/OrgChartPage'
import OnboardingPage from './pages/OnboardingPage'
import KnowledgePage from './pages/KnowledgePage'
import DocumentDetailPage from './pages/DocumentDetailPage'
import TicketsPage from './pages/TicketsPage'
import MessagesPage from './pages/MessagesPage'
import ProfilePage from './pages/ProfilePage'
import EmployeesAdminPage from './pages/admin/EmployeesPage'
import DocumentsAdminPage from './pages/admin/DocumentsAdminPage'
import AnalyticsPage from './pages/admin/AnalyticsPage'
import KnowledgeHealthPage from './pages/admin/KnowledgeHealthPage'
import AuditLogsPage from './pages/admin/AuditLogsPage'
import AiBrainPage from './pages/admin/AiBrainPage'

const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1, staleTime: 15_000 } },
})

const ADMIN_HR = ['ADMIN', 'HR']

function RootRedirect() {
  const { user } = useAuth()
  return <Navigate to={user ? '/dashboard' : '/login'} replace />
}

function AppRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/" element={<RootRedirect />} />

      <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
      <Route path="/assistant" element={<ProtectedRoute><AssistantPage /></ProtectedRoute>} />
      <Route path="/leaves" element={<ProtectedRoute><LeavesPage /></ProtectedRoute>} />
      <Route path="/attendance" element={<ProtectedRoute><AttendancePage /></ProtectedRoute>} />
      <Route path="/payroll" element={<ProtectedRoute><PayrollPage /></ProtectedRoute>} />
      <Route path="/assets" element={<ProtectedRoute><AssetsPage /></ProtectedRoute>} />
      <Route path="/org-chart" element={<ProtectedRoute><OrgChartPage /></ProtectedRoute>} />
      <Route path="/onboarding" element={<ProtectedRoute><OnboardingPage /></ProtectedRoute>} />
      <Route path="/knowledge" element={<ProtectedRoute><KnowledgePage /></ProtectedRoute>} />
      <Route path="/documents/:id" element={<ProtectedRoute><DocumentDetailPage /></ProtectedRoute>} />
      <Route path="/tickets" element={<ProtectedRoute><TicketsPage /></ProtectedRoute>} />
      <Route path="/messages" element={<ProtectedRoute><MessagesPage /></ProtectedRoute>} />
      <Route path="/profile" element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />

      <Route path="/employees" element={<ProtectedRoute requireRoles={ADMIN_HR}><EmployeesAdminPage /></ProtectedRoute>} />
      <Route path="/documents" element={<ProtectedRoute requireRoles={ADMIN_HR}><DocumentsAdminPage /></ProtectedRoute>} />
      <Route path="/analytics" element={<ProtectedRoute requireRoles={ADMIN_HR}><AnalyticsPage /></ProtectedRoute>} />
      <Route path="/knowledge-health" element={<ProtectedRoute requireRoles={ADMIN_HR}><KnowledgeHealthPage /></ProtectedRoute>} />
      <Route path="/brain-settings" element={<ProtectedRoute requireRoles={ADMIN_HR}><AiBrainPage /></ProtectedRoute>} />
      <Route path="/audit-logs" element={<ProtectedRoute requireRoles={['ADMIN']}><AuditLogsPage /></ProtectedRoute>} />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <AppRoutes />
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  )
}
