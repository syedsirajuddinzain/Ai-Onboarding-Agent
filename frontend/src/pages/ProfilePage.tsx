import { useQuery } from '@tanstack/react-query'
import { api, type Employee } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { Card, LoadingState, PageHeader } from '../components/ui'

export default function ProfilePage() {
  const { user } = useAuth()
  const { data, isLoading } = useQuery({
    queryKey: ['employee-self', user?.employee_id],
    queryFn: async () => (await api.get<Employee>(`/employees/${user!.employee_id}`)).data,
    enabled: !!user?.employee_id,
  })

  return (
    <div>
      <PageHeader title="Profile" />
      {isLoading ? <LoadingState /> : data ? (
        <Card className="p-6 max-w-lg">
          <div className="space-y-4 text-sm">
            {[
              ['Full name', data.full_name],
              ['Email', data.email],
              ['Role', data.role],
              ['Job title', data.job_title],
              ['Department', data.department],
              ['Team', data.team || 'Unassigned'],
              ['Project', data.project || 'Unassigned'],
              ['Manager', data.manager || 'Unassigned'],
              ['Experience level', data.experience_level],
              ['Joining date', data.joining_date],
            ].map(([label, value]) => (
              <div key={label} className="flex justify-between border-b border-paper-100 pb-2">
                <span className="text-ink-400">{label}</span>
                <span className="text-ink-900 font-medium">{value}</span>
              </div>
            ))}
          </div>
        </Card>
      ) : (
        <p className="text-sm text-ink-400">No employee profile linked to this account.</p>
      )}
    </div>
  )
}
