import { useQuery } from '@tanstack/react-query'
import { api } from '../../api/client'
import { Card, LoadingState, PageHeader, Badge } from '../../components/ui'

interface AuditLogEntry {
  id: string; user_email: string; action: string; resource: string; success: boolean; detail: string; created_at: string
}

export default function AuditLogsPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['audit-logs'],
    queryFn: async () => (await api.get<AuditLogEntry[]>('/audit-logs')).data,
  })

  return (
    <div>
      <PageHeader title="Audit Logs" subtitle="Every sensitive action, logged." />
      {isLoading ? <LoadingState /> : (
        <Card className="overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-ink-400 border-b border-paper-200">
                <th className="px-4 py-3 font-medium">Time</th>
                <th className="px-4 py-3 font-medium">User</th>
                <th className="px-4 py-3 font-medium">Action</th>
                <th className="px-4 py-3 font-medium">Resource</th>
                <th className="px-4 py-3 font-medium">Result</th>
              </tr>
            </thead>
            <tbody>
              {data?.map((log) => (
                <tr key={log.id} className="border-b border-paper-100 last:border-0">
                  <td className="px-4 py-3 text-ink-400 font-mono text-xs">{new Date(log.created_at).toLocaleString()}</td>
                  <td className="px-4 py-3 text-ink-600">{log.user_email || '—'}</td>
                  <td className="px-4 py-3 font-mono text-xs text-ink-900">{log.action}</td>
                  <td className="px-4 py-3 text-ink-600">{log.resource || '—'}</td>
                  <td className="px-4 py-3"><Badge tone={log.success ? 'green' : 'red'}>{log.success ? 'Success' : 'Failed'}</Badge></td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}
