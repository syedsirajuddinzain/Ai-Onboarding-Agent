import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, type DocumentOut } from '../api/client'
import { Card, LoadingState, PageHeader, Badge, EmptyState } from '../components/ui'
import { FileText, Search } from 'lucide-react'

const CATEGORY_TONE: Record<string, 'blue' | 'green' | 'amber' | 'neutral'> = {
  HR: 'amber', ENGINEERING: 'blue', IT: 'green', ARCHITECTURE: 'blue', ONBOARDING: 'amber', GENERAL: 'neutral',
}

export default function KnowledgePage() {
  const [query, setQuery] = useState('')
  const { data, isLoading } = useQuery({
    queryKey: ['documents'],
    queryFn: async () => (await api.get<DocumentOut[]>('/documents')).data,
  })

  const filtered = (data || []).filter((d) => d.title.toLowerCase().includes(query.toLowerCase()))

  return (
    <div>
      <PageHeader title="Knowledge Base" subtitle="Company documents you have access to." />

      <div className="relative mb-5">
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-400" />
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search documents…"
          className="w-full rounded-lg border border-paper-200 bg-white pl-9 pr-3 py-2.5 text-sm outline-none focus:border-wire-500 transition"
        />
      </div>

      {isLoading ? (
        <LoadingState />
      ) : filtered.length === 0 ? (
        <EmptyState title="No documents found" />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {filtered.map((doc) => (
            <Link key={doc.id} to={`/documents/${doc.id}`}>
              <Card className="p-4 hover:border-ink-600 transition h-full">
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2 min-w-0">
                    <FileText size={15} className="text-ink-400 shrink-0" />
                    <p className="text-sm font-medium text-ink-900 truncate">{doc.title}</p>
                  </div>
                  <Badge tone={CATEGORY_TONE[doc.category] || 'neutral'}>{doc.category}</Badge>
                </div>
                <p className="text-xs text-ink-400 mt-2">
                  v{doc.current_version?.version_number ?? '-'} · {doc.current_version?.chunk_count ?? 0} chunks
                  {doc.owner && <> · owner: {doc.owner}</>}
                </p>
              </Card>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
