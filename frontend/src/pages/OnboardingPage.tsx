import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type OnboardingProgress } from '../api/client'
import { Card, LoadingState, PageHeader } from '../components/ui'
import { CheckCircle2, Circle, FileText } from 'lucide-react'
import { Link } from 'react-router-dom'

export default function OnboardingPage() {
  const qc = useQueryClient()
  const { data, isLoading } = useQuery({
    queryKey: ['onboarding-progress'],
    queryFn: async () => (await api.get<OnboardingProgress>('/onboarding/progress')).data,
  })

  async function toggleTask(taskId: string, currentStatus: string) {
    const newStatus = currentStatus === 'COMPLETED' ? 'PENDING' : 'COMPLETED'
    await api.put(`/onboarding/tasks/${taskId}?status_value=${newStatus}`)
    qc.invalidateQueries({ queryKey: ['onboarding-progress'] })
  }

  if (isLoading) return <LoadingState />
  if (!data) return null

  return (
    <div>
      <PageHeader title="My Onboarding" subtitle={`${data.completed_tasks} of ${data.total_tasks} tasks complete`} />

      <Card className="p-6 mb-6">
        <div className="h-2.5 rounded-full bg-paper-200 overflow-hidden">
          <div className="h-full bg-amber-500 rounded-full transition-all" style={{ width: `${data.percent_complete}%` }} />
        </div>
        <p className="text-xs text-ink-400 mt-2 font-mono">{data.percent_complete}% complete</p>
      </Card>

      <div className="space-y-3">
        {data.tasks.map((task) => (
          <Card key={task.id} className="p-4 flex items-start gap-3">
            <button onClick={() => toggleTask(task.id, task.status)} className="mt-0.5 shrink-0">
              {task.status === 'COMPLETED'
                ? <CheckCircle2 size={20} className="text-signal-green" />
                : <Circle size={20} className="text-ink-200 hover:text-wire-500 transition" />}
            </button>
            <div className="flex-1 min-w-0">
              <p className={`text-sm font-medium ${task.status === 'COMPLETED' ? 'text-ink-400 line-through' : 'text-ink-900'}`}>{task.title}</p>
              <p className="text-sm text-ink-400 mt-0.5">{task.description}</p>
              <div className="flex items-center gap-3 mt-2">
                <span className="text-xs text-ink-400 font-mono">~{task.estimated_minutes} min</span>
                {task.related_document_id && (
                  <Link to={`/documents/${task.related_document_id}`} className="text-xs text-wire-600 flex items-center gap-1 hover:underline">
                    <FileText size={12} /> Related document
                  </Link>
                )}
              </div>
            </div>
          </Card>
        ))}
      </div>
    </div>
  )
}
