import { useQuery } from '@tanstack/react-query'
import { api, type Employee } from '../../api/client'
import { Card, LoadingState, PageHeader, Badge } from '../../components/ui'

export default function EmployeesAdminPage() {
  const { data, isLoading } = useQuery({
    queryKey: ['employees'],
    queryFn: async () => (await api.get<Employee[]>('/employees')).data,
  })

  return (
    <div>
      <PageHeader title="Employees" subtitle={`${data?.length ?? 0} employees`} />
      {isLoading ? <LoadingState /> : (
        <Card className="overflow-hidden">
          <table className="w-full text-sm">
            <thead>
              <tr className="text-left text-xs text-ink-400 border-b border-paper-200">
                <th className="px-4 py-3 font-medium">Name</th>
                <th className="px-4 py-3 font-medium">Role</th>
                <th className="px-4 py-3 font-medium">Job title</th>
                <th className="px-4 py-3 font-medium">Team</th>
                <th className="px-4 py-3 font-medium">Manager</th>
                <th className="px-4 py-3 font-medium">Status</th>
              </tr>
            </thead>
            <tbody>
              {data?.map((e) => (
                <tr key={e.id} className="border-b border-paper-100 last:border-0">
                  <td className="px-4 py-3 font-medium text-ink-900">{e.full_name}</td>
                  <td className="px-4 py-3"><Badge>{e.role}</Badge></td>
                  <td className="px-4 py-3 text-ink-600">{e.job_title}</td>
                  <td className="px-4 py-3 text-ink-600">{e.team || '—'}</td>
                  <td className="px-4 py-3 text-ink-600">{e.manager || '—'}</td>
                  <td className="px-4 py-3">
                    <Badge tone={e.is_active ? 'green' : 'red'}>{e.is_active ? 'Active' : 'Inactive'}</Badge>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}
    </div>
  )
}
