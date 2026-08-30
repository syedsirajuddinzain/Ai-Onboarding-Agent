import { useState } from 'react'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, type Ticket } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { Card, LoadingState, PageHeader, Badge, EmptyState } from '../components/ui'
import { Plus, X } from 'lucide-react'

const STATUS_TONE: Record<string, 'green' | 'blue' | 'amber' | 'red'> = {
  RESOLVED: 'green', IN_PROGRESS: 'blue', OPEN: 'amber', REJECTED: 'red',
}

const CATEGORIES = ['VPN_ACCESS', 'GITHUB_ACCESS', 'HARDWARE', 'SOFTWARE', 'HR_QUERY', 'OTHER']

export default function TicketsPage() {
  const { user } = useAuth()
  const isPrivileged = user?.role === 'ADMIN' || user?.role === 'HR' || user?.role === 'MANAGER'
  const qc = useQueryClient()
  const [showForm, setShowForm] = useState(false)
  const [category, setCategory] = useState('OTHER')
  const [subject, setSubject] = useState('')
  const [description, setDescription] = useState('')

  const { data, isLoading } = useQuery({
    queryKey: ['tickets'],
    queryFn: async () => (await api.get<Ticket[]>('/tickets')).data,
  })

  async function createTicket() {
    if (!subject.trim()) return
    await api.post('/tickets', { category, subject, description })
    setShowForm(false)
    setSubject('')
    setDescription('')
    qc.invalidateQueries({ queryKey: ['tickets'] })
  }

  async function updateStatus(id: string, status: string) {
    await api.put(`/tickets/${id}`, { status })
    qc.invalidateQueries({ queryKey: ['tickets'] })
  }

  return (
    <div>
      <PageHeader
        title={isPrivileged ? 'Tickets' : 'My Tickets'}
        subtitle="Access requests and IT/HR support tickets."
        action={
          <button onClick={() => setShowForm((s) => !s)} className="inline-flex items-center gap-1.5 text-sm bg-ink-900 text-paper-50 px-3.5 py-2 rounded-lg hover:bg-ink-800 transition font-medium">
            {showForm ? <X size={14} /> : <Plus size={14} />} {showForm ? 'Cancel' : 'New Ticket'}
          </button>
        }
      />

      {showForm && (
        <Card className="p-5 mb-5 space-y-3">
          <select value={category} onChange={(e) => setCategory(e.target.value)} className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500">
            {CATEGORIES.map((c) => <option key={c} value={c}>{c.replace('_', ' ')}</option>)}
          </select>
          <input value={subject} onChange={(e) => setSubject(e.target.value)} placeholder="Subject" className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500" />
          <textarea value={description} onChange={(e) => setDescription(e.target.value)} placeholder="Description (optional)" rows={3} className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500" />
          <button onClick={createTicket} className="text-sm bg-ink-900 text-paper-50 px-3.5 py-2 rounded-lg hover:bg-ink-800 transition font-medium">Submit ticket</button>
        </Card>
      )}

      {isLoading ? <LoadingState /> : !data || data.length === 0 ? (
        <EmptyState title="No tickets yet" description="Ask the AI assistant for access, or create one manually." />
      ) : (
        <div className="space-y-2">
          {data.map((t) => (
            <Card key={t.id} className="p-4 flex items-center gap-4">
              <span className="text-xs font-mono text-ink-400 w-20 shrink-0">{t.code}</span>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium text-ink-900">{t.subject}</p>
                <p className="text-xs text-ink-400">
                  {t.category.replace('_', ' ')} {t.employee_name && isPrivileged && <>· {t.employee_name}</>} {t.created_via_agent && '· via AI assistant'}
                </p>
              </div>
              {isPrivileged ? (
                <select value={t.status} onChange={(e) => updateStatus(t.id, e.target.value)} className="text-xs border border-paper-200 rounded-md px-2 py-1 outline-none">
                  {['OPEN', 'IN_PROGRESS', 'RESOLVED', 'REJECTED'].map((s) => <option key={s} value={s}>{s.replace('_', ' ')}</option>)}
                </select>
              ) : (
                <Badge tone={STATUS_TONE[t.status]}>{t.status.replace('_', ' ')}</Badge>
              )}
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
