import { useQuery } from '@tanstack/react-query'
import { api } from '../../api/client'
import { Card, LoadingState, PageHeader, Badge } from '../../components/ui'
import { AlertTriangle, Clock } from 'lucide-react'

interface KnowledgeHealth {
  documents: number; current: number; potentially_stale: number; conflicts: number
  missing_owner: number
  stale_documents: { title: string; last_updated: string; days_old: number }[]
  conflict_details: { topic: string; document_a: string; snippet_a: string; document_b: string; snippet_b: string }[]
  documentation_gaps: { topic: string; question_count: number; avg_confidence: number }[]
}

export default function KnowledgeHealthPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['knowledge-health'],
    queryFn: async () => (await api.get<KnowledgeHealth>('/knowledge-health')).data,
  })

  if (isLoading) return <LoadingState />
  if (!data) return null

  return (
    <div>
      <PageHeader title="Knowledge Health" subtitle="Staleness, conflicts, and documentation gaps — computed live." />

      <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
        {[
          ['Documents', data.documents],
          ['Current', data.current],
          ['Potentially stale', data.potentially_stale],
          ['Conflicts', data.conflicts],
          ['Missing owner', data.missing_owner],
        ].map(([label, value]) => (
          <Card key={label as string} className="p-5">
            <p className="text-xs text-ink-400">{label}</p>
            <p className="font-display text-2xl font-semibold text-ink-900 mt-1">{value}</p>
          </Card>
        ))}
      </div>

      <div className="space-y-5">
        <Card className="p-6">
          <p className="text-sm font-medium text-ink-900 mb-4 flex items-center gap-2"><AlertTriangle size={15} className="text-signal-red" /> Potential Conflicts</p>
          {data.conflict_details.length === 0 ? (
            <p className="text-sm text-ink-400">No conflicts detected.</p>
          ) : (
            <div className="space-y-4">
              {data.conflict_details.map((c, i) => (
                <div key={i} className="border border-paper-200 rounded-lg p-4">
                  <p className="text-xs font-medium text-ink-400 mb-2">Topic: {c.topic}</p>
                  <div className="grid grid-cols-2 gap-3 text-sm">
                    <div>
                      <Badge tone="amber">{c.document_a}</Badge>
                      <p className="text-ink-600 mt-1.5">"{c.snippet_a}"</p>
                    </div>
                    <div>
                      <Badge tone="blue">{c.document_b}</Badge>
                      <p className="text-ink-600 mt-1.5">"{c.snippet_b}"</p>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-6">
          <p className="text-sm font-medium text-ink-900 mb-4 flex items-center gap-2"><Clock size={15} className="text-amber-600" /> Stale Documents</p>
          {data.stale_documents.length === 0 ? (
            <p className="text-sm text-ink-400">Nothing is stale.</p>
          ) : (
            <div className="space-y-2">
              {data.stale_documents.map((d, i) => (
                <div key={i} className="flex justify-between text-sm border-b border-paper-100 pb-2 last:border-0">
                  <span className="text-ink-900">{d.title}</span>
                  <span className="text-ink-400 font-mono">{d.days_old} days old</span>
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card className="p-6">
          <p className="text-sm font-medium text-ink-900 mb-4">Documentation Gaps</p>
          {data.documentation_gaps.length === 0 ? (
            <p className="text-sm text-ink-400">No recurring low-confidence topics yet — this fills in as employees ask questions.</p>
          ) : (
            <div className="space-y-2">
              {data.documentation_gaps.map((g, i) => (
                <div key={i} className="flex justify-between text-sm border-b border-paper-100 pb-2 last:border-0">
                  <span className="text-ink-900">{g.topic}</span>
                  <span className="text-ink-400 font-mono">{g.question_count} questions · {(g.avg_confidence * 100).toFixed(0)}% avg confidence</span>
                </div>
              ))}
            </div>
          )}
        </Card>
      </div>
    </div>
  )
}
