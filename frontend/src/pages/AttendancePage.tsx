import { useState, useEffect } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { hrmsApi, type AttendanceData, type AttendanceRecordItem } from '../api/hrms'
import { Card, PageHeader, Badge, LoadingState } from '../components/ui'
import { LogIn, LogOut, Building, Home, Laptop, CheckCircle2, AlertCircle } from 'lucide-react'

export default function AttendancePage() {
  const queryClient = useQueryClient()
  const [selectedMode, setSelectedMode] = useState<'OFFICE' | 'REMOTE' | 'HYBRID'>('OFFICE')
  const [notes, setNotes] = useState('')
  const [elapsed, setElapsed] = useState<string>('')
  const [actionMessage, setActionMessage] = useState<{ text: string; type: 'success' | 'error' } | null>(null)

  const { data, isLoading } = useQuery<AttendanceData>({
    queryKey: ['attendance'],
    queryFn: hrmsApi.getAttendance,
  })

  // Timer calculation
  useEffect(() => {
    if (!data?.today?.checked_in || data?.today?.checked_out) {
      setElapsed('')
      return
    }

    const interval = setInterval(() => {
      const parts = data.today.checked_in!.split(':')
      const checkInDate = new Date()
      checkInDate.setHours(parseInt(parts[0], 10), parseInt(parts[1], 10), parseInt(parts[2], 10))

      const diffMs = Math.max(0, new Date().getTime() - checkInDate.getTime())
      const hrs = Math.floor(diffMs / 3600000)
      const mins = Math.floor((diffMs % 3600000) / 60000)
      const secs = Math.floor((diffMs % 60000) / 1000)

      setElapsed(`${hrs.toString().padStart(2, '0')}:${mins.toString().padStart(2, '0')}:${secs.toString().padStart(2, '0')}`)
    }, 1000)

    return () => clearInterval(interval)
  }, [data?.today])

  const clockInMutation = useMutation({
    mutationFn: () => hrmsApi.clockIn({ work_mode: selectedMode, notes }),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['attendance'] })
      setActionMessage({ text: res.message || 'Clocked in successfully!', type: 'success' })
      setNotes('')
    },
    onError: (err: any) => {
      setActionMessage({ text: err?.response?.data?.detail || 'Failed to clock in', type: 'error' })
    },
  })

  const clockOutMutation = useMutation({
    mutationFn: () => hrmsApi.clockOut(),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['attendance'] })
      setActionMessage({ text: `Clocked out successfully! ${res.hours_logged} hrs recorded.`, type: 'success' })
    },
    onError: (err: any) => {
      setActionMessage({ text: err?.response?.data?.detail || 'Failed to clock out', type: 'error' })
    },
  })

  const isCheckedIn = Boolean(data?.today?.checked_in)
  const isCheckedOut = Boolean(data?.today?.checked_out)

  // Quick stats
  const totalDays = data?.history?.length || 0
  const presentDays = data?.history?.filter((r) => r.status === 'PRESENT').length || 0
  const remoteDays = data?.history?.filter((r) => r.work_mode === 'REMOTE').length || 0

  return (
    <div className="space-y-6">
      <PageHeader
        title="Live Attendance & Clock-In"
        subtitle="Biometric / VPN check-in tracker with shift duration and work mode logging."
      />

      {/* Clock-In Banner Card */}
      <Card className="p-6 border-wire-500/30 bg-gradient-to-r from-paper-50 to-white">
        <div className="flex flex-col lg:flex-row items-start lg:items-center justify-between gap-6">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="text-xs font-mono font-medium text-ink-400 uppercase tracking-wider">
                Today's Shift: {data?.today?.date || new Date().toISOString().split('T')[0]}
              </span>
              <Badge tone={isCheckedOut ? 'neutral' : isCheckedIn ? 'green' : 'amber'}>
                {isCheckedOut ? 'Shift Completed' : isCheckedIn ? 'Currently Active' : 'Not Clocked In'}
              </Badge>
            </div>

            <div className="flex items-baseline gap-4 mt-2">
              <h2 className="text-3xl font-display font-bold text-ink-900 font-mono">
                {isCheckedIn && !isCheckedOut
                  ? elapsed || data?.today?.checked_in
                  : isCheckedOut
                  ? `Out at ${data?.today?.checked_out}`
                  : '--:--:--'}
              </h2>
              {isCheckedIn && !isCheckedOut && (
                <span className="text-xs text-signal-green font-medium animate-pulse flex items-center gap-1">
                  ● Live Active Session
                </span>
              )}
            </div>

            <p className="text-xs text-ink-500">
              {isCheckedIn ? (
                <>Checked in at <span className="font-mono font-semibold">{data?.today?.checked_in}</span> via {data?.today?.work_mode}</>
              ) : (
                'Select your work location mode and press Clock In to start today\'s log.'
              )}
            </p>
          </div>

          {/* Action Controls */}
          <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3 w-full lg:w-auto">
            {!isCheckedIn ? (
              <>
                <div className="grid grid-cols-3 rounded-lg border border-paper-200 bg-white p-1">
                  <button
                    type="button"
                    onClick={() => setSelectedMode('OFFICE')}
                    className={`flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium transition ${
                      selectedMode === 'OFFICE' ? 'bg-ink-900 text-white' : 'text-ink-600 hover:text-ink-900'
                    }`}
                  >
                    <Building size={13} /> Office
                  </button>
                  <button
                    type="button"
                    onClick={() => setSelectedMode('REMOTE')}
                    className={`flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium transition ${
                      selectedMode === 'REMOTE' ? 'bg-ink-900 text-white' : 'text-ink-600 hover:text-ink-900'
                    }`}
                  >
                    <Home size={13} /> Remote
                  </button>
                  <button
                    type="button"
                    onClick={() => setSelectedMode('HYBRID')}
                    className={`flex items-center justify-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium transition ${
                      selectedMode === 'HYBRID' ? 'bg-ink-900 text-white' : 'text-ink-600 hover:text-ink-900'
                    }`}
                  >
                    <Laptop size={13} /> Hybrid
                  </button>
                </div>

                <input
                  type="text"
                  placeholder="Notes (optional)..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  className="rounded-lg border border-paper-200 px-3 py-2 text-xs outline-none focus:border-wire-500 bg-white w-full sm:w-44"
                />

                <button
                  onClick={() => clockInMutation.mutate()}
                  disabled={clockInMutation.isPending}
                  className="flex items-center justify-center gap-2 bg-signal-green hover:bg-emerald-600 text-white px-5 py-2.5 rounded-lg text-sm font-semibold transition shadow-sm"
                >
                  <LogIn size={16} />
                  {clockInMutation.isPending ? 'Logging...' : 'Clock In'}
                </button>
              </>
            ) : !isCheckedOut ? (
              <button
                onClick={() => clockOutMutation.mutate()}
                disabled={clockOutMutation.isPending}
                className="flex items-center justify-center gap-2 bg-signal-red hover:bg-red-600 text-white px-6 py-2.5 rounded-lg text-sm font-semibold transition shadow-sm"
              >
                <LogOut size={16} />
                {clockOutMutation.isPending ? 'Logging...' : 'Clock Out'}
              </button>
            ) : (
              <div className="flex items-center gap-2 text-xs font-medium text-ink-500 bg-paper-100 px-4 py-2 rounded-lg">
                <CheckCircle2 size={16} className="text-signal-green" /> Day completed
              </div>
            )}
          </div>
        </div>

        {actionMessage && (
          <div
            className={`mt-4 p-3 rounded-lg text-xs flex items-center gap-2 ${
              actionMessage.type === 'success'
                ? 'bg-signal-green/10 text-signal-green border border-signal-green/20'
                : 'bg-signal-red/10 text-signal-red border border-signal-red/20'
            }`}
          >
            {actionMessage.type === 'success' ? <CheckCircle2 size={14} /> : <AlertCircle size={14} />}
            <span>{actionMessage.text}</span>
          </div>
        )}
      </Card>

      {/* Metrics Row */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <Card className="p-4">
          <p className="text-xs text-ink-400">Total Logged Days</p>
          <p className="text-2xl font-display font-semibold text-ink-900 mt-1">{totalDays}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-ink-400">Present (On Schedule)</p>
          <p className="text-2xl font-display font-semibold text-signal-green mt-1">{presentDays}</p>
        </Card>
        <Card className="p-4">
          <p className="text-xs text-ink-400">Remote / WFH Shifts</p>
          <p className="text-2xl font-display font-semibold text-wire-600 mt-1">{remoteDays}</p>
        </Card>
      </div>

      {/* History Table */}
      <Card className="overflow-hidden">
        <div className="px-5 py-4 border-b border-paper-200">
          <h3 className="font-display font-semibold text-base text-ink-900">Attendance History (Last 14 Days)</h3>
        </div>

        {isLoading ? (
          <LoadingState label="Loading attendance logs..." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-paper-100 text-xs font-semibold text-ink-500 border-b border-paper-200">
                <tr>
                  <th className="px-5 py-3">Date</th>
                  <th className="px-5 py-3">Check In</th>
                  <th className="px-5 py-3">Check Out</th>
                  <th className="px-5 py-3">Mode</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3">Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-paper-100">
                {data?.history?.map((r: AttendanceRecordItem) => (
                  <tr key={r.id} className="hover:bg-paper-50 transition">
                    <td className="px-5 py-3.5 font-mono text-xs font-medium text-ink-900">{r.date}</td>
                    <td className="px-5 py-3.5 font-mono text-xs text-ink-700">{r.check_in}</td>
                    <td className="px-5 py-3.5 font-mono text-xs text-ink-700">{r.check_out}</td>
                    <td className="px-5 py-3.5">
                      <span className="inline-flex items-center gap-1 text-xs px-2 py-0.5 rounded bg-paper-200 text-ink-700 font-medium">
                        {r.work_mode === 'OFFICE' && <Building size={11} />}
                        {r.work_mode === 'REMOTE' && <Home size={11} />}
                        {r.work_mode === 'HYBRID' && <Laptop size={11} />}
                        {r.work_mode}
                      </span>
                    </td>
                    <td className="px-5 py-3.5">
                      <Badge tone={r.status === 'PRESENT' ? 'green' : 'amber'}>{r.status}</Badge>
                    </td>
                    <td className="px-5 py-3.5 text-xs text-ink-400">{r.notes || '-'}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
