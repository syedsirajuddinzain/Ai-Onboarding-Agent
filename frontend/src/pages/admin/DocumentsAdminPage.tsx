import { useState, type FormEvent } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { api, type DocumentOut } from '../../api/client'
import { Card, LoadingState, PageHeader, Badge, EmptyState } from '../../components/ui'
import { Upload, FileText, X } from 'lucide-react'

const CATEGORIES = ['HR', 'ENGINEERING', 'IT', 'ARCHITECTURE', 'ONBOARDING', 'GENERAL']
const CATEGORY_TONE: Record<string, 'blue' | 'green' | 'amber' | 'neutral'> = {
  HR: 'amber', ENGINEERING: 'blue', IT: 'green', ARCHITECTURE: 'blue', ONBOARDING: 'amber', GENERAL: 'neutral',
}

export default function DocumentsAdminPage() {
  const qc = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [title, setTitle] = useState('')
  const [category, setCategory] = useState('GENERAL')
  const [allowedRoles, setAllowedRoles] = useState('')
  const [existingDocId, setExistingDocId] = useState('')
  const [file, setFile] = useState<File | null>(null)
  const [uploading, setUploading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const { data, isLoading } = useQuery({
    queryKey: ['documents'],
    queryFn: async () => (await api.get<DocumentOut[]>('/documents')).data,
  })

  async function handleUpload(e: FormEvent) {
    e.preventDefault()
    if (!file || !title.trim()) return
    setUploading(true)
    setError(null)
    try {
      const form = new FormData()
      form.append('title', title)
      form.append('category', category)
      form.append('allowed_roles', allowedRoles)
      if (existingDocId) form.append('existing_document_id', existingDocId)
      form.append('file', file)
      await api.post('/documents/upload', form, { headers: { 'Content-Type': 'multipart/form-data' } })
      setShowForm(false)
      setTitle(''); setCategory('GENERAL'); setAllowedRoles(''); setExistingDocId(''); setFile(null)
      qc.invalidateQueries({ queryKey: ['documents'] })
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { detail?: string } } })?.response?.data?.detail
      setError(msg || 'Upload failed.')
    } finally {
      setUploading(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Documents"
        subtitle="Upload new documents or a new version of an existing one. Uploading a new version supersedes the old one for retrieval, without deleting its history."
        action={
          <button onClick={() => setShowForm((s) => !s)} className="inline-flex items-center gap-1.5 text-sm bg-ink-900 text-paper-50 px-3.5 py-2 rounded-lg hover:bg-ink-800 transition font-medium">
            {showForm ? <X size={14} /> : <Upload size={14} />} {showForm ? 'Cancel' : 'Upload Document'}
          </button>
        }
      />

      {showForm && (
        <Card className="p-5 mb-5">
          <form onSubmit={handleUpload} className="space-y-3">
            <div className="grid grid-cols-2 gap-3">
              <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Document title" required className="rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500" />
              <select value={category} onChange={(e) => setCategory(e.target.value)} className="rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500">
                {CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
              </select>
            </div>
            <input value={allowedRoles} onChange={(e) => setAllowedRoles(e.target.value)} placeholder="Allowed roles (comma-separated, e.g. ADMIN,HR — leave blank for everyone)" className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500" />
            <select value={existingDocId} onChange={(e) => setExistingDocId(e.target.value)} className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500">
              <option value="">— New document —</option>
              {data?.map((d) => <option key={d.id} value={d.id}>Upload as new version of: {d.title}</option>)}
            </select>
            <input type="file" accept=".pdf,.docx,.txt,.md" onChange={(e) => setFile(e.target.files?.[0] || null)} required className="w-full text-sm" />
            {error && <p className="text-sm text-signal-red">{error}</p>}
            <button type="submit" disabled={uploading} className="text-sm bg-ink-900 text-paper-50 px-3.5 py-2 rounded-lg hover:bg-ink-800 transition font-medium disabled:opacity-60">
              {uploading ? 'Ingesting…' : 'Upload & Ingest'}
            </button>
          </form>
        </Card>
      )}

      {isLoading ? <LoadingState /> : !data || data.length === 0 ? (
        <EmptyState title="No documents yet" />
      ) : (
        <Card className="overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-ink-400 border-b border-paper-200">
                <th className="px-4 py-3 font-medium">Title</th>
                <th className="px-4 py-3 font-medium">Category</th>
                <th className="px-4 py-3 font-medium">Version</th>
                <th className="px-4 py-3 font-medium">Status</th>
                <th className="px-4 py-3 font-medium">Chunks</th>
                <th className="px-4 py-3 font-medium">Owner</th>
              </tr>
            </thead>
            <tbody>
              {data.map((d) => (
                <tr key={d.id} className="border-b border-paper-100 last:border-0">
                  <td className="px-4 py-3">
                    <Link to={`/documents/${d.id}`} className="flex items-center gap-2 font-medium text-ink-900 hover:text-wire-600">
                      <FileText size={14} className="text-ink-400" /> {d.title}
                    </Link>
                  </td>
                  <td className="px-4 py-3"><Badge tone={CATEGORY_TONE[d.category] || 'neutral'}>{d.category}</Badge></td>
                  <td className="px-4 py-3 text-ink-600 font-mono">v{d.current_version?.version_number ?? '-'} ({d.version_count} total)</td>
                  <td className="px-4 py-3">
                    <Badge tone={d.current_version?.status === 'INDEXED' ? 'green' : d.current_version?.status === 'FAILED' ? 'red' : 'amber'}>
                      {d.current_version?.status ?? 'UNKNOWN'}
                    </Badge>
                  </td>
                  <td className="px-4 py-3 text-ink-600 font-mono">{d.current_version?.chunk_count ?? 0}</td>
                  <td className="px-4 py-3 text-ink-600">{d.owner || '—'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}
