import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, type OnboardingProgress } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { Card, LoadingState, PageHeader } from '../components/ui'
import { ArrowRight, CheckCircle2, Circle } from 'lucide-react'

function EmployeeDashboard() {
  const { user } = useAuth()
  const { data, isLoading } = useQuery({
    queryKey: ['onboarding-progress'],
    queryFn: async () => (await api.get<OnboardingProgress>('/onboarding/progress')).data,
  })

  return (
    <div>
      <PageHeader title={`Welcome, ${user?.full_name?.split(' ')[0] || 'there'}`} subtitle="Here's where your onboarding stands." />

      {isLoading ? (
        <LoadingState />
      ) : data ? (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          <Card className="p-6 lg:col-span-2">
            <div className="flex items-center justify-between mb-3">
              <p className="text-sm font-medium text-ink-600">Onboarding progress</p>
              <p className="text-sm font-mono text-ink-900">{data.percent_complete}%</p>
            </div>
            <div className="h-2.5 rounded-full bg-paper-200 overflow-hidden">
              <div className="h-full bg-amber-500 rounded-full transition-all" style={{ width: `${data.percent_complete}%` }} />
            </div>
            <p className="text-xs text-ink-400 mt-2">{data.completed_tasks} of {data.total_tasks} tasks complete</p>

            <div className="mt-6 space-y-2">
              {data.tasks.slice(0, 5).map((t) => (
                <div key={t.id} className="flex items-center gap-3 py-2 border-b border-paper-100 last:border-0">
                  {t.status === 'COMPLETED'
                    ? <CheckCircle2 size={16} className="text-signal-green shrink-0" />
                    : <Circle size={16} className="text-ink-200 shrink-0" />}
                  <span className={`text-sm flex-1 ${t.status === 'COMPLETED' ? 'text-ink-400 line-through' : 'text-ink-900'}`}>{t.title}</span>
                  <span className="text-xs text-ink-400 font-mono">{t.estimated_minutes}m</span>
                </div>
              ))}
            </div>
            <Link to="/onboarding" className="inline-flex items-center gap-1 text-sm text-wire-600 font-medium mt-4 hover:underline">
              View full onboarding plan <ArrowRight size={14} />
            </Link>
          </Card>

          <Card className="p-6">
            <p className="text-sm font-medium text-ink-600 mb-3">Ask the assistant</p>
            <p className="text-sm text-ink-400 mb-4">Questions about policies, engineering docs, or your onboarding — answered with sources.</p>
            <Link to="/assistant" className="inline-flex items-center gap-1.5 text-sm bg-ink-900 text-paper-50 px-3.5 py-2 rounded-lg hover:bg-ink-800 transition font-medium">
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
        { label: 'Employees', value: data.total_employees },
        { label: 'Active', value: data.active_employees },
        { label: 'Documents', value: data.total_documents },
        { label: 'Questions asked', value: data.total_questions },
        { label: 'Tickets', value: data.total_tickets },
        { label: 'Onboarding complete', value: `${data.onboarding_completion_percent}%` },
        { label: 'AI resolution rate', value: `${data.ai_resolution_rate_percent}%` },
        { label: 'Human escalations', value: data.human_escalations },
      ]
    : []

  return (
    <div>
      <PageHeader title="Admin Dashboard" subtitle="Live metrics computed from the current database state." />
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
      <div className="grid grid-cols-1 md:grid-cols-2 gap-5 mt-5">
        <Link to="/knowledge-health">
          <Card className="p-6 hover:border-ink-600 transition">
            <p className="text-sm font-medium text-ink-900">Knowledge Health</p>
            <p className="text-sm text-ink-400 mt-1">Staleness, conflicts, and documentation gaps.</p>
          </Card>
        </Link>
        <Link to="/employees">
          <Card className="p-6 hover:border-ink-600 transition">
            <p className="text-sm font-medium text-ink-900">Employees</p>
            <p className="text-sm text-ink-400 mt-1">Manage roles, teams, and onboarding assignments.</p>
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
