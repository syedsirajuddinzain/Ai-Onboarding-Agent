import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, type OnboardingProgress } from '../api/client'
import { hrmsApi } from '../api/hrms'
import { useAuth } from '../context/AuthContext'
import { Card, LoadingState, PageHeader } from '../components/ui'
import {
  ArrowRight, CheckCircle2, Circle, Calendar, Clock, CreditCard, Laptop,
  Network, ShieldAlert, Sparkles
} from 'lucide-react'

function EmployeeDashboard() {
  const { user } = useAuth()
  const { data: onboarding, isLoading: loadingOnboarding } = useQuery({
    queryKey: ['onboarding-progress'],
    queryFn: async () => (await api.get<OnboardingProgress>('/onboarding/progress')).data,
  })

  const { data: balances } = useQuery({
    queryKey: ['leave-balances'],
    queryFn: hrmsApi.getLeaveBalances,
  })

  const { data: attendance } = useQuery({
    queryKey: ['attendance'],
    queryFn: hrmsApi.getAttendance,
  })

  const { data: assets } = useQuery({
    queryKey: ['company-assets'],
    queryFn: hrmsApi.getAssets,
  })

  const totalLeavesAvailable = balances?.reduce((acc, b) => acc + b.available, 0) || 0
  const isClockedIn = Boolean(attendance?.today?.checked_in && !attendance?.today?.checked_out)

  return (
    <div className="space-y-6">
      <PageHeader
        title={`Welcome back, ${user?.full_name?.split(' ')[0] || 'there'}`}
        subtitle="Your personalized HRMS hub and operational workspace overview."
      />

      {/* Quick Action Tiles */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <Link to="/leaves" className="block group">
          <Card className="p-4 group-hover:border-ink-800 transition">
            <div className="flex items-center justify-between text-ink-400 group-hover:text-ink-900 transition">
              <Calendar size={18} />
              <ArrowRight size={13} className="opacity-0 group-hover:opacity-100 transition-opacity" />
            </div>
            <p className="font-display text-2xl font-bold text-ink-900 mt-2">{totalLeavesAvailable}d</p>
            <p className="text-xs text-ink-400 mt-0.5">Available Leaves</p>
          </Card>
        </Link>

        <Link to="/attendance" className="block group">
          <Card className="p-4 group-hover:border-ink-800 transition">
            <div className="flex items-center justify-between text-ink-400 group-hover:text-ink-900 transition">
              <Clock size={18} />
              <ArrowRight size={13} className="opacity-0 group-hover:opacity-100 transition-opacity" />
            </div>
            <div className="mt-2 flex items-center gap-1.5">
              <span className={`w-2.5 h-2.5 rounded-full ${isClockedIn ? 'bg-signal-green animate-pulse' : 'bg-amber-500'}`} />
              <p className="font-display text-base font-bold text-ink-900">
                {isClockedIn ? 'Active Now' : 'Not Clocked'}
              </p>
            </div>
            <p className="text-xs text-ink-400 mt-0.5">Today's Attendance</p>
          </Card>
        </Link>

        <Link to="/payroll" className="block group">
          <Card className="p-4 group-hover:border-ink-800 transition">
            <div className="flex items-center justify-between text-ink-400 group-hover:text-ink-900 transition">
              <CreditCard size={18} />
              <ArrowRight size={13} className="opacity-0 group-hover:opacity-100 transition-opacity" />
            </div>
            <p className="font-display text-base font-bold text-ink-900 mt-2">Active Cycle</p>
            <p className="text-xs text-ink-400 mt-0.5">Payslips & Salary</p>
          </Card>
        </Link>

        <Link to="/assets" className="block group">
          <Card className="p-4 group-hover:border-ink-800 transition">
            <div className="flex items-center justify-between text-ink-400 group-hover:text-ink-900 transition">
              <Laptop size={18} />
              <ArrowRight size={13} className="opacity-0 group-hover:opacity-100 transition-opacity" />
            </div>
            <p className="font-display text-2xl font-bold text-ink-900 mt-2">{assets?.length || 0}</p>
            <p className="text-xs text-ink-400 mt-0.5">Assigned Devices</p>
          </Card>
        </Link>
      </div>

      {loadingOnboarding ? (
        <LoadingState />
      ) : onboarding ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <Card className="p-6 lg:col-span-2">
            <div className="flex items-center justify-between mb-3">
              <p className="text-sm font-medium text-ink-600">Onboarding Roadmap Progress</p>
              <p className="text-sm font-mono text-ink-900">{onboarding.percent_complete}%</p>
            </div>
            <div className="h-2.5 rounded-full bg-paper-200 overflow-hidden">
              <div
                className="h-full bg-amber-500 rounded-full transition-all"
                style={{ width: `${onboarding.percent_complete}%` }}
              />
            </div>
            <p className="text-xs text-ink-400 mt-2">
              {onboarding.completed_tasks} of {onboarding.total_tasks} tasks complete
            </p>

            <div className="mt-6 space-y-2">
              {onboarding.tasks.slice(0, 5).map((t) => (
                <div key={t.id} className="flex items-center gap-3 py-2 border-b border-paper-100 last:border-0">
                  {t.status === 'COMPLETED' ? (
                    <CheckCircle2 size={16} className="text-signal-green shrink-0" />
                  ) : (
                    <Circle size={16} className="text-ink-200 shrink-0" />
                  )}
                  <span
                    className={`text-sm flex-1 ${
                      t.status === 'COMPLETED' ? 'text-ink-400 line-through' : 'text-ink-900'
                    }`}
                  >
                    {t.title}
                  </span>
                  <span className="text-xs text-ink-400 font-mono">{t.estimated_minutes}m</span>
                </div>
              ))}
            </div>
            <Link
              to="/onboarding"
              className="inline-flex items-center gap-1 text-sm text-wire-600 font-medium mt-4 hover:underline"
            >
              View full onboarding plan <ArrowRight size={14} />
            </Link>
          </Card>

          <Card className="p-6 flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-3">
                <Sparkles size={18} className="text-amber-500" />
                <p className="text-sm font-medium text-ink-900">Dual-Brain AI Assistant</p>
              </div>
              <p className="text-sm text-ink-400 mb-4">
                Ask about personal leaves, payslips, hardware, or general company policies with dynamic citations.
              </p>
              <div className="space-y-2">
                <p className="text-xs text-ink-400 font-semibold uppercase tracking-wider">Try asking:</p>
                <p className="text-xs text-ink-700 bg-paper-100 p-2 rounded-lg italic">
                  "How many casual leaves do I have left?"
                </p>
                <p className="text-xs text-ink-700 bg-paper-100 p-2 rounded-lg italic">
                  "What is my net salary breakdown?"
                </p>
              </div>
            </div>
            <Link
              to="/assistant"
              className="inline-flex items-center justify-center gap-1.5 text-sm bg-ink-900 text-paper-50 px-3.5 py-2.5 rounded-lg hover:bg-ink-800 transition font-medium mt-4"
            >
              Open AI Assistant <ArrowRight size={14} />
            </Link>
          </Card>
        </div>
      ) : null}
    </div>
  )
}

function AdminDashboard() {
  const { data, isLoading } = useQuery({
    queryKey: ['analytics'],
    queryFn: async () => (await api.get('/analytics')).data,
  })

  const metrics = data
    ? [
        { label: 'Total Employees', value: data.total_employees },
        { label: 'Active Employees', value: data.active_employees },
        { label: 'Knowledge Documents', value: data.total_documents },
        { label: 'Questions Asked', value: data.total_questions },
        { label: 'Pending Leaves', value: data.hrms_metrics?.pending_leaves ?? 0 },
        { label: 'Asset Assignment', value: `${data.hrms_metrics?.asset_assignment_rate ?? 100}%` },
        { label: 'AI Resolution Rate', value: `${data.ai_resolution_rate_percent}%` },
        { label: 'Human Escalations', value: data.human_escalations },
      ]
    : []

  return (
    <div className="space-y-6">
      <PageHeader
        title="HRMS Admin Dashboard"
        subtitle="Live telemetry computed from transactional HR database tables and knowledge vectors."
      />
      {isLoading ? (
        <LoadingState />
      ) : (
        <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
          {metrics.map((m) => (
            <Card key={m.label} className="p-5">
              <p className="text-xs text-ink-400">{m.label}</p>
              <p className="font-display text-2xl font-semibold text-ink-900 mt-1">{m.value}</p>
            </Card>
          ))}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <Link to="/leaves">
          <Card className="p-6 hover:border-ink-600 transition h-full flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <Calendar size={18} className="text-wire-600" />
                <p className="text-sm font-medium text-ink-900">Leave Approvals</p>
              </div>
              <p className="text-xs text-ink-400">
                Review and approve/reject employee time-off requests with real-time balance deductions.
              </p>
            </div>
            <div className="mt-4 flex items-center text-xs text-wire-600 font-medium">
              Review Queue <ArrowRight size={13} className="ml-1" />
            </div>
          </Card>
        </Link>

        <Link to="/org-chart">
          <Card className="p-6 hover:border-ink-600 transition h-full flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <Network size={18} className="text-amber-500" />
                <p className="text-sm font-medium text-ink-900">Org Hierarchy</p>
              </div>
              <p className="text-xs text-ink-400">
                Visualize multi-tier reporting relationships and employee department assignments.
              </p>
            </div>
            <div className="mt-4 flex items-center text-xs text-amber-600 font-medium">
              View Tree <ArrowRight size={13} className="ml-1" />
            </div>
          </Card>
        </Link>

        <Link to="/knowledge-health">
          <Card className="p-6 hover:border-ink-600 transition h-full flex flex-col justify-between">
            <div>
              <div className="flex items-center gap-2 mb-2">
                <ShieldAlert size={18} className="text-signal-red" />
                <p className="text-sm font-medium text-ink-900">Knowledge Health</p>
              </div>
              <p className="text-xs text-ink-400">
                Inspect document freshness, detect conflicting policies, and fill coverage gaps.
              </p>
            </div>
            <div className="mt-4 flex items-center text-xs text-signal-red font-medium">
              Inspect Diagnostics <ArrowRight size={13} className="ml-1" />
            </div>
          </Card>
        </Link>
      </div>
    </div>
  )
}

export default function DashboardPage() {
  const { user } = useAuth()
  const isPrivileged = user?.role === 'ADMIN' || user?.role === 'HR'
  return isPrivileged ? <AdminDashboard /> : <EmployeeDashboard />
}
