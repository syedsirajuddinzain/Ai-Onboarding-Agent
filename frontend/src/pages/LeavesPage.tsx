import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { hrmsApi, type LeaveBalance, type LeaveRequestItem, type PendingLeaveApproval } from '../api/hrms'
import { useAuth } from '../context/AuthContext'
import { Card, PageHeader, Badge, LoadingState, EmptyState } from '../components/ui'
import { Calendar, Plus, CheckCircle, XCircle, AlertCircle, ShieldCheck } from 'lucide-react'

export default function LeavesPage() {
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const isManagerOrAdmin = user?.role === 'ADMIN' || user?.role === 'HR' || user?.role === 'MANAGER'

  const [activeTab, setActiveTab] = useState<'my_leaves' | 'approvals'>('my_leaves')
  const [showApplyModal, setShowApplyModal] = useState(false)
  const [applyType, setApplyType] = useState('CL')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [reason, setReason] = useState('')
  const [submitError, setSubmitError] = useState<string | null>(null)

  // Manager reject modal state
  const [rejectModalReqId, setRejectModalReqId] = useState<string | null>(null)
  const [rejectNote, setRejectNote] = useState('')

  // Queries
  const { data: balances, isLoading: loadingBalances } = useQuery({
    queryKey: ['leave-balances'],
    queryFn: hrmsApi.getLeaveBalances,
  })

  const { data: requests, isLoading: loadingRequests } = useQuery({
    queryKey: ['leave-requests'],
    queryFn: hrmsApi.getLeaveRequests,
  })

  const { data: pendingApprovals, isLoading: loadingApprovals } = useQuery({
    queryKey: ['pending-approvals'],
    queryFn: hrmsApi.getPendingApprovals,
    enabled: isManagerOrAdmin,
  })

  // Mutations
  const applyMutation = useMutation({
    mutationFn: hrmsApi.applyLeave,
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['leave-balances'] })
      queryClient.invalidateQueries({ queryKey: ['leave-requests'] })
      setShowApplyModal(false)
      setReason('')
      setStartDate('')
      setEndDate('')
      setSubmitError(null)
    },
    onError: (err: any) => {
      setSubmitError(err?.response?.data?.detail || 'Failed to submit leave request')
    },
  })

  const reviewMutation = useMutation({
    mutationFn: ({ reqId, action, note }: { reqId: string; action: 'APPROVE' | 'REJECT'; note?: string }) =>
      hrmsApi.reviewLeaveRequest(reqId, { action, manager_note: note }),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['pending-approvals'] })
      queryClient.invalidateQueries({ queryKey: ['leave-balances'] })
      queryClient.invalidateQueries({ queryKey: ['leave-requests'] })
      setRejectModalReqId(null)
      setRejectNote('')
    },
  })

  const handleApply = (e: React.FormEvent) => {
    e.preventDefault()
    setSubmitError(null)
    if (!startDate || !endDate || !reason.trim()) {
      setSubmitError('Please fill out all required fields.')
      return
    }
    applyMutation.mutate({
      leave_type_code: applyType,
      start_date: startDate,
      end_date: endDate,
      reason,
    })
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Leaves & Time Off Hub"
        subtitle="Manage leave balances, apply for time off, and track manager approvals in real time."
        action={
          <button
            onClick={() => {
              setSubmitError(null)
              setShowApplyModal(true)
            }}
            className="flex items-center gap-2 bg-ink-900 text-paper-50 px-4 py-2.5 rounded-lg text-sm font-medium hover:bg-ink-800 transition shadow-sm"
          >
            <Plus size={16} /> Apply for Leave
          </button>
        }
      />

      {/* Leave Balances Grid */}
      {loadingBalances ? (
        <LoadingState label="Loading leave balances..." />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {balances?.map((b: LeaveBalance) => {
            const usedPct = b.allocated > 0 ? Math.min(100, Math.round(((b.used + b.pending) / b.allocated) * 100)) : 0
            return (
              <Card key={b.id} className="p-5 flex flex-col justify-between hover:shadow-sm transition">
                <div>
                  <div className="flex items-center justify-between mb-2">
                    <span className="text-xs font-semibold px-2 py-0.5 rounded bg-wire-500/10 text-wire-600">
                      {b.type_code}
                    </span>
                    <span className="text-xs text-ink-400 font-mono">{b.year}</span>
                  </div>
                  <h3 className="font-display font-semibold text-ink-900 text-base">{b.type_name}</h3>
                  <div className="mt-4 flex items-baseline gap-2">
                    <span className="text-3xl font-display font-bold text-ink-900">{b.available}</span>
                    <span className="text-xs text-ink-400">days available</span>
                  </div>
                </div>

                <div className="mt-4 pt-3 border-t border-paper-100">
                  <div className="flex justify-between text-[11px] text-ink-400 mb-1.5 font-mono">
                    <span>Used: {b.used}</span>
                    {b.pending > 0 && <span className="text-amber-600 font-medium">Pending: {b.pending}</span>}
                    <span>Total: {b.allocated}</span>
                  </div>
                  <div className="h-1.5 w-full bg-paper-200 rounded-full overflow-hidden">
                    <div
                      className={`h-full rounded-full transition-all ${
                        b.available <= 2 ? 'bg-signal-red' : b.available <= 5 ? 'bg-amber-500' : 'bg-signal-green'
                      }`}
                      style={{ width: `${100 - usedPct}%` }}
                    />
                  </div>
                </div>
              </Card>
            )
          })}
        </div>
      )}

      {/* Tabs */}
      <div className="flex items-center gap-3 border-b border-paper-200 pt-2 overflow-x-auto pb-0.5">
        <button
          onClick={() => setActiveTab('my_leaves')}
          className={`pb-3 px-2 text-sm font-medium transition border-b-2 flex items-center gap-2 ${
            activeTab === 'my_leaves'
              ? 'border-ink-900 text-ink-900'
              : 'border-transparent text-ink-400 hover:text-ink-600'
          }`}
        >
          <Calendar size={15} /> My Leave Requests
        </button>

        {isManagerOrAdmin && (
          <button
            onClick={() => setActiveTab('approvals')}
            className={`pb-3 px-2 text-sm font-medium transition border-b-2 flex items-center gap-2 ${
              activeTab === 'approvals'
                ? 'border-ink-900 text-ink-900'
                : 'border-transparent text-ink-400 hover:text-ink-600'
            }`}
          >
            <ShieldCheck size={15} /> Pending Approvals
            {pendingApprovals && pendingApprovals.length > 0 && (
              <span className="px-1.5 py-0.2 rounded-full bg-amber-500 text-ink-950 font-bold text-[10px]">
                {pendingApprovals.length}
              </span>
            )}
          </button>
        )}
      </div>

      {/* TAB 1: My Requests */}
      {activeTab === 'my_leaves' && (
        <Card className="overflow-hidden">
          {loadingRequests ? (
            <LoadingState label="Loading requests..." />
          ) : !requests || requests.length === 0 ? (
            <EmptyState title="No leave requests yet" description="Click 'Apply for Leave' to submit your first time-off request." />
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-paper-100 text-xs font-semibold text-ink-500 border-b border-paper-200">
                  <tr>
                    <th className="px-5 py-3">Leave Type</th>
                    <th className="px-5 py-3">Dates</th>
                    <th className="px-5 py-3">Days</th>
                    <th className="px-5 py-3">Reason</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3">Reviewer / Notes</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-paper-100">
                  {requests.map((r: LeaveRequestItem) => (
                    <tr key={r.id} className="hover:bg-paper-50 transition">
                      <td className="px-5 py-4 font-medium text-ink-900">
                        {r.type_name}{' '}
                        <span className="text-xs text-ink-400 font-mono">({r.type_code})</span>
                      </td>
                      <td className="px-5 py-4 text-ink-600 font-mono text-xs">
                        {r.start_date} <span className="text-ink-300">→</span> {r.end_date}
                      </td>
                      <td className="px-5 py-4 font-semibold text-ink-800">{r.days_count}</td>
                      <td className="px-5 py-4 text-ink-600 max-w-xs truncate" title={r.reason}>
                        {r.reason}
                      </td>
                      <td className="px-5 py-4">
                        <Badge
                          tone={
                            r.status === 'APPROVED' ? 'green' : r.status === 'PENDING' ? 'amber' : 'red'
                          }
                        >
                          {r.status}
                        </Badge>
                      </td>
                      <td className="px-5 py-4 text-xs text-ink-500">
                        {r.approver_name ? (
                          <div>
                            <span className="font-medium text-ink-700">{r.approver_name}</span>
                            {r.manager_note && <p className="italic text-ink-400 mt-0.5">"{r.manager_note}"</p>}
                          </div>
                        ) : (
                          <span className="text-ink-400 italic">Awaiting review</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {/* TAB 2: Manager Approvals */}
      {activeTab === 'approvals' && isManagerOrAdmin && (
        <Card className="overflow-hidden">
          {loadingApprovals ? (
            <LoadingState label="Loading approval queue..." />
          ) : !pendingApprovals || pendingApprovals.length === 0 ? (
            <div className="py-12 text-center">
              <CheckCircle size={32} className="mx-auto text-signal-green mb-2" />
              <p className="text-sm font-medium text-ink-800">All caught up!</p>
              <p className="text-xs text-ink-400 mt-1">There are no pending leave requests awaiting your approval.</p>
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-paper-100 text-xs font-semibold text-ink-500 border-b border-paper-200">
                  <tr>
                    <th className="px-5 py-3">Employee</th>
                    <th className="px-5 py-3">Department</th>
                    <th className="px-5 py-3">Type</th>
                    <th className="px-5 py-3">Period</th>
                    <th className="px-5 py-3">Days</th>
                    <th className="px-5 py-3">Reason</th>
                    <th className="px-5 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-paper-100">
                  {pendingApprovals.map((req: PendingLeaveApproval) => (
                    <tr key={req.id} className="hover:bg-paper-50 transition">
                      <td className="px-5 py-4 font-medium text-ink-900">{req.employee_name}</td>
                      <td className="px-5 py-4 text-xs text-ink-500">{req.department}</td>
                      <td className="px-5 py-4 text-xs font-mono font-medium text-wire-600">{req.type_name}</td>
                      <td className="px-5 py-4 text-xs font-mono text-ink-600">
                        {req.start_date} → {req.end_date}
                      </td>
                      <td className="px-5 py-4 font-semibold text-ink-800">{req.days_count}</td>
                      <td className="px-5 py-4 text-ink-600 text-xs max-w-xs">{req.reason}</td>
                      <td className="px-5 py-4 text-right">
                        <div className="flex items-center justify-end gap-2">
                          <button
                            onClick={() =>
                              reviewMutation.mutate({
                                reqId: req.id,
                                action: 'APPROVE',
                                note: 'Approved via HRMS portal',
                              })
                            }
                            disabled={reviewMutation.isPending}
                            className="inline-flex items-center gap-1 bg-signal-green text-white text-xs px-3 py-1.5 rounded-md hover:bg-emerald-600 transition font-medium"
                          >
                            <CheckCircle size={13} /> Approve
                          </button>
                          <button
                            onClick={() => setRejectModalReqId(req.id)}
                            disabled={reviewMutation.isPending}
                            className="inline-flex items-center gap-1 bg-signal-red/10 text-signal-red hover:bg-signal-red hover:text-white text-xs px-3 py-1.5 rounded-md transition font-medium"
                          >
                            <XCircle size={13} /> Reject
                          </button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      )}

      {/* Apply Leave Modal */}
      {showApplyModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink-950/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-lg w-full p-4 sm:p-6 border border-paper-200 animate-in fade-in zoom-in-95 duration-150 max-h-[90vh] overflow-y-auto">
            <div className="flex items-center justify-between pb-4 border-b border-paper-200">
              <h3 className="font-display font-semibold text-lg text-ink-900">Apply for Time Off</h3>
              <button
                onClick={() => setShowApplyModal(false)}
                className="text-ink-400 hover:text-ink-700 transition"
              >
                ✕
              </button>
            </div>

            <form onSubmit={handleApply} className="mt-4 space-y-4">
              {submitError && (
                <div className="p-3 rounded-lg bg-signal-red/10 border border-signal-red/20 text-signal-red text-xs flex items-center gap-2">
                  <AlertCircle size={14} className="shrink-0" />
                  <span>{submitError}</span>
                </div>
              )}

              <div>
                <label className="block text-xs font-semibold text-ink-700 mb-1">Leave Category</label>
                <select
                  value={applyType}
                  onChange={(e) => setApplyType(e.target.value)}
                  className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500 bg-white"
                >
                  {balances?.map((b) => (
                    <option key={b.type_code} value={b.type_code}>
                      {b.type_name} ({b.available} days left)
                    </option>
                  ))}
                </select>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-ink-700 mb-1">Start Date</label>
                  <input
                    type="date"
                    required
                    value={startDate}
                    onChange={(e) => setStartDate(e.target.value)}
                    className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-ink-700 mb-1">End Date</label>
                  <input
                    type="date"
                    required
                    value={endDate}
                    onChange={(e) => setEndDate(e.target.value)}
                    className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500"
                  />
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-ink-700 mb-1">Reason / Handover Notes</label>
                <textarea
                  required
                  rows={3}
                  value={reason}
                  onChange={(e) => setReason(e.target.value)}
                  placeholder="e.g., Attending family wedding. Work handed over to Alex."
                  className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500 resize-none"
                />
              </div>

              <div className="flex items-center justify-end gap-3 pt-3 border-t border-paper-200">
                <button
                  type="button"
                  onClick={() => setShowApplyModal(false)}
                  className="px-4 py-2 text-sm text-ink-600 hover:text-ink-900 transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={applyMutation.isPending}
                  className="bg-ink-900 text-paper-50 px-5 py-2 rounded-lg text-sm font-medium hover:bg-ink-800 transition disabled:opacity-50"
                >
                  {applyMutation.isPending ? 'Submitting...' : 'Submit Request'}
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* Reject Reason Modal */}
      {rejectModalReqId && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink-950/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl shadow-xl max-w-md w-full p-6 border border-paper-200">
            <h3 className="font-display font-semibold text-base text-ink-900">Reject Leave Request</h3>
            <p className="text-xs text-ink-400 mt-1">Please provide a reason or constructive note for the employee.</p>
            <textarea
              rows={3}
              value={rejectNote}
              onChange={(e) => setRejectNote(e.target.value)}
              placeholder="e.g., Sprint release conflict on selected dates. Please coordinate with lead."
              className="mt-3 w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500 resize-none"
            />
            <div className="flex items-center justify-end gap-2 mt-4">
              <button
                onClick={() => setRejectModalReqId(null)}
                className="px-3 py-1.5 text-xs text-ink-600 hover:text-ink-900"
              >
                Cancel
              </button>
              <button
                onClick={() =>
                  reviewMutation.mutate({
                    reqId: rejectModalReqId,
                    action: 'REJECT',
                    note: rejectNote,
                  })
                }
                disabled={reviewMutation.isPending}
                className="bg-signal-red text-white text-xs px-4 py-1.5 rounded-md hover:bg-red-700 transition font-medium"
              >
                Confirm Rejection
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
