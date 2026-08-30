import { useQuery } from '@tanstack/react-query'
import { api } from '../../api/client'
import { Card, LoadingState, PageHeader } from '../../components/ui'

interface Analytics {
  total_employees: number; active_employees: number; total_documents: number
  total_questions: number; total_tickets: number; onboarding_completion_percent: number
  ai_resolution_rate_percent: number; human_escalations: number
  questions_by_category: { category: string; count: number }[]
  most_common_questions: { question: string; count: number }[]
  document_usage: { document: string; citations: number }[]
  feedback_distribution: { up: number; down: number }
  unresolved_questions: { answer_preview: string; confidence: number }[]
}

function Bar({ label, value, max }: { label: string; value: number; max: number }) {
  const pct = max > 0 ? (value / max) * 100 : 0
  return (
    <div>
      <div className="flex justify-between text-xs mb-1">
        <span className="text-ink-600 truncate pr-2">{label}</span>
        <span className="text-ink-400 font-mono shrink-0">{value}</span>
      </div>
      <div className="h-1.5 rounded-full bg-paper-200 overflow-hidden">
        <div className="h-full bg-wire-500 rounded-full" style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}

export default function AnalyticsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['analytics'],
    queryFn: async () => (await api.get<Analytics>('/analytics')).data,
  })

  if (isLoading) return <LoadingState />
  if (!data) return null

  const maxCategory = Math.max(1, ...data.questions_by_category.map((c) => c.count))
  const maxDocUsage = Math.max(1, ...data.document_usage.map((d) => d.citations))

  return (
    <div>
      <PageHeader title="Analytics" subtitle="Computed live from stored conversations, feedback, and onboarding data." />

      <div className="grid grid-cols-2 md:grid-cols-4 gap-4 mb-6">
        {[
          ['Total questions', data.total_questions],
          ['AI resolution rate', `${data.ai_resolution_rate_percent}%`],
          ['Human escalations', data.human_escalations],
          ['Onboarding completion', `${data.onboarding_completion_percent}%`],
        ].map(([label, value]) => (
          <Card key={label as string} className="p-5">
            <p className="text-xs text-ink-400">{label}</p>
            <p className="font-display text-2xl font-semibold text-ink-900 mt-1">{value}</p>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
        <Card className="p-6">
          <p className="text-sm font-medium text-ink-900 mb-4">Questions by category</p>
          {data.questions_by_category.length === 0 ? (
            <p className="text-sm text-ink-400">No categorized questions yet.</p>
          ) : (
            <div className="space-y-3">
              {data.questions_by_category.map((c) => (
                <Bar key={c.category} label={c.category} value={c.count} max={maxCategory} />
              ))}
            </div>
          )}
        </Card>

        <Card className="p-6">
          <p className="text-sm font-medium text-ink-900 mb-4">Most-cited documents</p>
          {data.document_usage.length === 0 ? (
            <p className="text-sm text-ink-400">No citations recorded yet.</p>
          ) : (
            <div className="space-y-3">
              {data.document_usage.map((d) => (
                <Bar key={d.document} label={d.document} value={d.citations} max={maxDocUsage} />
              ))}
            </div>
          )}
        </Card>

        <Card className="p-6">
          <p className="text-sm font-medium text-ink-900 mb-4">Feedback distribution</p>
          <div className="flex gap-6">
            <div>
              <p className="text-2xl font-display font-semibold text-signal-green">{data.feedback_distribution.up}</p>
              <p className="text-xs text-ink-400">Helpful</p>
            </div>
            <div>
              <p className="text-2xl font-display font-semibold text-signal-red">{data.feedback_distribution.down}</p>
              <p className="text-xs text-ink-400">Not helpful</p>
            </div>
          </div>
        </Card>

        <Card className="p-6">
          <p className="text-sm font-medium text-ink-900 mb-4">Low-confidence answers</p>
          {data.unresolved_questions.length === 0 ? (
            <p className="text-sm text-ink-400">None recently.</p>
          ) : (
            <div className="space-y-2">
              {data.unresolved_questions.slice(0, 5).map((q, i) => (
                <p key={i} className="text-xs text-ink-600 border-b border-paper-100 pb-2 last:border-0">
                  {q.answer_preview}… <span className="text-ink-400 font-mono">({(q.confidence * 100).toFixed(0)}%)</span>
                </p>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
