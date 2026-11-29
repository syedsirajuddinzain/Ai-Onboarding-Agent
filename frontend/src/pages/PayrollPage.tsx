import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { hrmsApi, type PayrollData, type PayslipItem } from '../api/hrms'
import { useAuth } from '../context/AuthContext'
import { Card, PageHeader, Badge, LoadingState } from '../components/ui'
import { DollarSign, Download, Eye, FileCheck } from 'lucide-react'

export default function PayrollPage() {
  const { user } = useAuth()
  const [selectedPayslip, setSelectedPayslip] = useState<PayslipItem | null>(null)

  const { data, isLoading } = useQuery<PayrollData>({
    queryKey: ['payroll'],
    queryFn: hrmsApi.getPayroll,
  })

  const struct = data?.structure

  return (
    <div className="space-y-6">
      <PageHeader
        title="Payroll & Compensation Hub"
        subtitle="Transparent salary breakdown, itemized deductions, and downloadable official payslips."
      />

      {/* Salary Overview Grid */}
      {isLoading ? (
        <LoadingState label="Loading payroll structure..." />
      ) : struct ? (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
          {/* Net Take-Home Card */}
          <Card className="p-6 bg-ink-950 text-paper-50 flex flex-col justify-between relative overflow-hidden">
            <div className="absolute top-0 right-0 p-8 opacity-10">
              <DollarSign size={100} />
            </div>
            <div>
              <span className="text-xs uppercase font-mono tracking-wider text-amber-400 font-semibold">
                Net Monthly Take-Home
              </span>
              <h2 className="text-3xl font-display font-bold mt-2 text-white">
                ${struct.net_monthly.toLocaleString('en-US', { minimumFractionDigits: 2 })}
              </h2>
              <p className="text-xs text-ink-300 mt-1">Disbursed directly on the last working day of each month</p>
            </div>
            <div className="mt-6 pt-4 border-t border-ink-800 flex items-center justify-between text-xs text-ink-300">
              <span>Currency: {struct.currency}</span>
              <span className="text-signal-green flex items-center gap-1">
                <FileCheck size={13} /> Active Payroll Cycle
              </span>
            </div>
          </Card>

          {/* Earnings Breakdown */}
          <Card className="p-6">
            <h3 className="font-display font-semibold text-sm text-ink-900 mb-3 flex items-center justify-between">
              <span>Monthly Earnings</span>
              <span className="text-xs font-mono text-signal-green">Gross</span>
            </h3>
            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between py-1.5 border-b border-paper-100">
                <span className="text-ink-600">Base Salary</span>
                <span className="font-mono font-semibold text-ink-900">${struct.base_salary.toLocaleString()}</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-paper-100">
                <span className="text-ink-600">House Rent Allowance (HRA)</span>
                <span className="font-mono font-semibold text-ink-900">${struct.hra.toLocaleString()}</span>
              </div>
              <div className="flex justify-between py-1.5">
                <span className="text-ink-600">Special Allowance</span>
                <span className="font-mono font-semibold text-ink-900">${struct.special_allowance.toLocaleString()}</span>
              </div>
            </div>
          </Card>

          {/* Deductions Breakdown */}
          <Card className="p-6">
            <h3 className="font-display font-semibold text-sm text-ink-900 mb-3 flex items-center justify-between">
              <span>Statutory Deductions</span>
              <span className="text-xs font-mono text-signal-red">Deductions</span>
            </h3>
            <div className="space-y-2.5 text-xs">
              <div className="flex justify-between py-1.5 border-b border-paper-100">
                <span className="text-ink-600">Provident Fund (PF)</span>
                <span className="font-mono font-semibold text-signal-red">-${struct.pf_deduction.toLocaleString()}</span>
              </div>
              <div className="flex justify-between py-1.5 border-b border-paper-100">
                <span className="text-ink-600">TDS / Income Tax</span>
                <span className="font-mono font-semibold text-signal-red">-${struct.tax_deduction.toLocaleString()}</span>
              </div>
              <div className="flex justify-between py-1.5 text-ink-400">
                <span>Total Deductions</span>
                <span className="font-mono font-semibold text-signal-red">
                  -${(struct.pf_deduction + struct.tax_deduction).toLocaleString()}
                </span>
              </div>
            </div>
          </Card>
        </div>
      ) : null}

      {/* Payslips History */}
      <Card className="overflow-hidden">
        <div className="px-5 py-4 border-b border-paper-200">
          <h3 className="font-display font-semibold text-base text-ink-900">Historical Payslips</h3>
        </div>

        {isLoading ? (
          <LoadingState label="Loading payslips..." />
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="bg-paper-100 text-xs font-semibold text-ink-500 border-b border-paper-200">
                <tr>
                  <th className="px-5 py-3">Pay Period</th>
                  <th className="px-5 py-3">Gross Earnings</th>
                  <th className="px-5 py-3">Total Deductions</th>
                  <th className="px-5 py-3">Net Disbursed</th>
                  <th className="px-5 py-3">Disbursement Date</th>
                  <th className="px-5 py-3">Status</th>
                  <th className="px-5 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-paper-100">
                {data?.payslips?.map((p: PayslipItem) => (
                  <tr key={p.id} className="hover:bg-paper-50 transition">
                    <td className="px-5 py-4 font-mono font-semibold text-xs text-ink-900">
                      {p.period}
                    </td>
                    <td className="px-5 py-4 text-xs font-mono text-ink-700">${p.gross_amount.toLocaleString()}</td>
                    <td className="px-5 py-4 text-xs font-mono text-signal-red">-${p.total_deductions.toLocaleString()}</td>
                    <td className="px-5 py-4 text-xs font-mono font-bold text-signal-green">
                      ${p.net_amount.toLocaleString()}
                    </td>
                    <td className="px-5 py-4 text-xs font-mono text-ink-500">{p.paid_on || '-'}</td>
                    <td className="px-5 py-4">
                      <Badge tone={p.status === 'PAID' ? 'green' : 'amber'}>{p.status}</Badge>
                    </td>
                    <td className="px-5 py-4 text-right">
                      <button
                        onClick={() => setSelectedPayslip(p)}
                        className="inline-flex items-center gap-1.5 text-xs px-3 py-1.5 rounded-lg border border-paper-200 text-ink-700 hover:border-ink-800 hover:text-ink-950 transition font-medium"
                      >
                        <Eye size={13} /> View Slip
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* Payslip Modal */}
      {selectedPayslip && struct && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-ink-950/40 backdrop-blur-xs p-4">
          <div className="bg-white rounded-2xl shadow-2xl max-w-xl w-full p-4 sm:p-8 border border-paper-200 animate-in fade-in zoom-in-95 duration-150 max-h-[90vh] overflow-y-auto">
            {/* Header */}
            <div className="flex items-center justify-between pb-6 border-b border-paper-200">
              <div>
                <div className="flex items-center gap-2">
                  <div className="w-6 h-6 rounded bg-amber-500 flex items-center justify-center font-display font-bold text-ink-950 text-xs">
                    N
                  </div>
                  <span className="font-display font-bold text-base text-ink-950">Nexora Technologies Ltd.</span>
                </div>
                <p className="text-xs text-ink-400 mt-1">Official Salary Statement & Tax Withholding Receipt</p>
              </div>
              <button
                onClick={() => setSelectedPayslip(null)}
                className="text-ink-400 hover:text-ink-700 transition"
              >
                ✕
              </button>
            </div>

            {/* Employee Details */}
            <div className="grid grid-cols-2 gap-4 py-4 border-b border-paper-100 text-xs">
              <div>
                <p className="text-ink-400">Employee Name</p>
                <p className="font-semibold text-ink-900 mt-0.5">{user?.full_name || user?.email}</p>
              </div>
              <div>
                <p className="text-ink-400">Pay Period</p>
                <p className="font-semibold text-ink-900 mt-0.5">{selectedPayslip.period}</p>
              </div>
              <div>
                <p className="text-ink-400">Role & Department</p>
                <p className="font-semibold text-ink-900 mt-0.5">{user?.role} • Engineering</p>
              </div>
              <div>
                <p className="text-ink-400">Disbursement Status</p>
                <p className="font-semibold text-signal-green mt-0.5">Disbursed on {selectedPayslip.paid_on}</p>
              </div>
            </div>

            {/* Itemized Table */}
            <div className="grid grid-cols-2 gap-6 my-5">
              <div>
                <p className="text-xs font-semibold text-ink-900 mb-2 border-b border-paper-200 pb-1">Earnings</p>
                <div className="space-y-1.5 text-xs">
                  <div className="flex justify-between">
                    <span className="text-ink-600">Base Salary</span>
                    <span className="font-mono">${struct.base_salary.toLocaleString()}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-ink-600">HRA</span>
                    <span className="font-mono">${struct.hra.toLocaleString()}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-ink-600">Special Allow.</span>
                    <span className="font-mono">${struct.special_allowance.toLocaleString()}</span>
                  </div>
                </div>
              </div>

              <div>
                <p className="text-xs font-semibold text-ink-900 mb-2 border-b border-paper-200 pb-1">Deductions</p>
                <div className="space-y-1.5 text-xs">
                  <div className="flex justify-between">
                    <span className="text-ink-600">Provident Fund</span>
                    <span className="font-mono text-signal-red">-${struct.pf_deduction.toLocaleString()}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-ink-600">Tax Withheld</span>
                    <span className="font-mono text-signal-red">-${struct.tax_deduction.toLocaleString()}</span>
                  </div>
                </div>
              </div>
            </div>

            {/* Payout Summary */}
            <div className="p-4 rounded-xl bg-paper-100 flex items-center justify-between">
              <div>
                <p className="text-xs text-ink-500 uppercase font-mono font-medium">Net Disbursed Amount</p>
                <p className="text-2xl font-display font-bold text-ink-950 mt-0.5">
                  ${selectedPayslip.net_amount.toLocaleString('en-US', { minimumFractionDigits: 2 })}
                </p>
              </div>
              <button
                onClick={() => window.print()}
                className="flex items-center gap-1.5 bg-ink-900 text-paper-50 px-3.5 py-2 rounded-lg text-xs font-medium hover:bg-ink-800 transition"
              >
                <Download size={13} /> Print / Save PDF
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
