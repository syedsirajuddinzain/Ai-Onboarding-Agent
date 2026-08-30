import { useParams, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { Card, LoadingState, PageHeader, Badge } from '../components/ui'
import { ArrowLeft } from 'lucide-react'

interface DocumentDetail {
  id: string
  title: string
  category: string
  owner: string | null
  created_at: string
  current_version: { id: string; version_number: number; filename: string; status: string; is_current: boolean; chunk_count: number; created_at: string } | null
  version_count: number
  versions: { id: string; version_number: number; filename: string; status: string; is_current: boolean; chunk_count: number; created_at: string }[]
}

export default function DocumentDetailPage() {
  const { id } = useParams()
  const { data, isLoading } = useQuery({
    queryKey: ['document', id],
    queryFn: async () => (await api.get<DocumentDetail>(`/documents/${id}`)).data,
  })

  if (isLoading) return <LoadingState />
  if (!data) return null

  return (
    <div>
      <Link to="/knowledge" className="inline-flex items-center gap-1 text-sm text-ink-400 hover:text-ink-900 mb-4">
        <ArrowLeft size={14} /> Back to Knowledge Base
      </Link>
      <PageHeader title={data.title} subtitle={`Owned by ${data.owner || 'Unassigned'}`} />

      <Card className="p-6 mb-6">
        <p className="text-xs font-medium text-ink-400 mb-3">Current Version</p>
        {data.current_version && (
          <div className="flex items-center gap-3">
            <Badge tone="green">v{data.current_version.version_number}</Badge>
            <span className="text-sm text-ink-900">{data.current_version.filename}</span>
            <span className="text-xs text-ink-400 font-mono">{data.current_version.chunk_count} chunks</span>
            <span className="text-xs text-ink-400">{new Date(data.current_version.created_at).toLocaleDateString()}</span>
          </div>
        )}
      </Card>

      <Card className="p-6">
        <p className="text-xs font-medium text-ink-400 mb-3">Version History</p>
        <div className="space-y-2">
          {data.versions.slice().reverse().map((v) => (
            <div key={v.id} className="flex items-center gap-3 py-2 border-b border-paper-100 last:border-0">
              <Badge tone={v.is_current ? 'green' : 'neutral'}>v{v.version_number}</Badge>
              <span className="text-sm text-ink-900 flex-1">{v.filename}</span>
              <Badge tone={v.status === 'INDEXED' ? 'blue' : v.status === 'FAILED' ? 'red' : 'amber'}>{v.status}</Badge>
              <span className="text-xs text-ink-400">{new Date(v.created_at).toLocaleDateString()}</span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  )
}
