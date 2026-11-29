import { api } from './client'

export interface LeaveBalance {
  id: string
  type_code: string
  type_name: string
  allocated: number
  used: number
  pending: number
  available: number
  year: number
}

export interface LeaveRequestItem {
  id: string
  type_name: string
  type_code: string
  start_date: string
  end_date: string
  days_count: number
  reason: string
  status: 'PENDING' | 'APPROVED' | 'REJECTED'
  manager_note: string | null
  approver_name: string | null
  created_at: string | null
}

export interface PendingLeaveApproval {
  id: string
  employee_id: string
  employee_name: string
  department: string
  type_name: string
  type_code: string
  start_date: string
  end_date: string
  days_count: number
  reason: string
  created_at: string | null
}

export interface AttendanceToday {
  date: string
  checked_in: string | null
  checked_out: string | null
  status: string
  work_mode: string | null
}

export interface AttendanceRecordItem {
  id: string
  date: string
  check_in: string
  check_out: string
  work_mode: 'OFFICE' | 'REMOTE' | 'HYBRID'
  status: string
  notes: string | null
}

export interface AttendanceData {
  today: AttendanceToday
  history: AttendanceRecordItem[]
}

export interface SalaryStructure {
  base_salary: number
  hra: number
  special_allowance: number
  pf_deduction: number
  tax_deduction: number
  net_monthly: number
  currency: string
}

export interface PayslipItem {
  id: string
  month: number
  year: number
  period: string
  gross_amount: number
  total_deductions: number
  net_amount: number
  status: string
  paid_on: string | null
}

export interface PayrollData {
  structure: SalaryStructure | null
  payslips: PayslipItem[]
}

export interface CompanyAssetItem {
  id: string
  asset_tag: string
  name: string
  category: string
  serial_number: string
  assigned_date: string | null
  status: string
}

export interface PerformanceReviewItem {
  id: string
  cycle: string
  rating: number
  reviewer_name: string
  strengths: string | null
  growth_areas: string | null
  goals_summary: string | null
  status: string
  created_at: string
}

export interface OrgNode {
  id: string
  name: string
  email: string
  job_title: string
  department: string
  role: string
  manager_id: string | null
  manager_name: string | null
  team: string | null
}

export interface OrgChartData {
  nodes: OrgNode[]
}

export const hrmsApi = {
  // Leaves
  getLeaveBalances: async () => (await api.get<LeaveBalance[]>('/hrms/leaves/balances')).data,
  getLeaveRequests: async () => (await api.get<LeaveRequestItem[]>('/hrms/leaves/requests')).data,
  applyLeave: async (payload: { leave_type_code: string; start_date: string; end_date: string; reason: string }) =>
    (await api.post('/hrms/leaves/requests', payload)).data,
  getPendingApprovals: async () => (await api.get<PendingLeaveApproval[]>('/hrms/leaves/pending-approvals')).data,
  reviewLeaveRequest: async (requestId: string, payload: { action: 'APPROVE' | 'REJECT'; manager_note?: string }) =>
    (await api.post(`/hrms/leaves/requests/${requestId}/review`, payload)).data,

  // Attendance
  getAttendance: async () => (await api.get<AttendanceData>('/hrms/attendance')).data,
  clockIn: async (payload: { work_mode: 'OFFICE' | 'REMOTE' | 'HYBRID'; notes?: string }) =>
    (await api.post('/hrms/attendance/clock-in', payload)).data,
  clockOut: async () => (await api.post('/hrms/attendance/clock-out')).data,

  // Payroll
  getPayroll: async () => (await api.get<PayrollData>('/hrms/payroll')).data,

  // Assets
  getAssets: async () => (await api.get<CompanyAssetItem[]>('/hrms/assets')).data,

  // Reviews
  getReviews: async () => (await api.get<PerformanceReviewItem[]>('/hrms/reviews')).data,

  // Org Chart
  getOrgChart: async () => (await api.get<OrgChartData>('/hrms/org-chart')).data,
}
