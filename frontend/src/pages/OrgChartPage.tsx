import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { hrmsApi, type OrgChartData } from '../api/hrms'
import { Card, PageHeader, Badge, LoadingState } from '../components/ui'
import { Search, Mail } from 'lucide-react'

export default function OrgChartPage() {
  const [searchTerm, setSearchTerm] = useState('')
  const [filterDept, setFilterDept] = useState('ALL')

  const { data, isLoading } = useQuery<OrgChartData>({
    queryKey: ['org-chart'],
    queryFn: hrmsApi.getOrgChart,
  })

  const nodes = data?.nodes || []

  // Extract departments
  const departments = Array.from(new Set(nodes.map((n) => n.department).filter(Boolean)))

  // Filter nodes
  const filteredNodes = nodes.filter((n) => {
    const matchesSearch =
      n.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
      n.job_title.toLowerCase().includes(searchTerm.toLowerCase()) ||
      n.email.toLowerCase().includes(searchTerm.toLowerCase())
    const matchesDept = filterDept === 'ALL' || n.department === filterDept
    return matchesSearch && matchesDept
  })

  // Build tree structure
  const rootNodes = nodes.filter((n) => !n.manager_id)
  const getSubordinates = (managerId: string) => nodes.filter((n) => n.manager_id === managerId)

  return (
    <div className="space-y-6">
      <PageHeader
        title="Organizational Hierarchy & Directory"
        subtitle="Explore company reporting structures, leadership chains, and department teams."
      />

      {/* Filter Bar */}
      <div className="flex flex-col sm:flex-row gap-3 items-center justify-between">
        <div className="relative w-full sm:w-72">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-ink-400" />
          <input
            type="text"
            placeholder="Search employee, title..."
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            className="w-full pl-9 pr-3 py-2 rounded-lg border border-paper-200 text-xs outline-none focus:border-wire-500 bg-white"
          />
        </div>

        <div className="flex gap-2 w-full sm:w-auto overflow-x-auto pb-1">
          <button
            onClick={() => setFilterDept('ALL')}
            className={`px-3 py-1.5 rounded-lg text-xs font-medium transition ${
              filterDept === 'ALL' ? 'bg-ink-900 text-white' : 'bg-white border border-paper-200 text-ink-600 hover:bg-paper-100'
            }`}
          >
            All Departments
          </button>
          {departments.map((d) => (
            <button
              key={d}
              onClick={() => setFilterDept(d)}
              className={`px-3 py-1.5 rounded-lg text-xs font-medium transition whitespace-nowrap ${
                filterDept === d ? 'bg-ink-900 text-white' : 'bg-white border border-paper-200 text-ink-600 hover:bg-paper-100'
              }`}
            >
              {d}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <LoadingState label="Constructing organizational tree..." />
      ) : (
        <div className="space-y-8">
          {/* Hierarchical View */}
          {filterDept === 'ALL' && !searchTerm && (
            <div className="space-y-6">
              <h3 className="font-display font-semibold text-xs tracking-wider uppercase text-ink-400">
                Reporting Hierarchy
              </h3>

              {rootNodes.map((root) => {
                const directReports = getSubordinates(root.id)
                return (
                  <div key={root.id} className="space-y-6">
                    {/* Level 1: Executive / Root */}
                    <div className="flex justify-center">
                      <div className="w-full max-w-xs sm:max-w-sm bg-ink-950 text-white p-5 rounded-2xl shadow-md border border-ink-800 text-center relative">
                        <div className="w-12 h-12 rounded-full bg-amber-500 text-ink-950 font-display font-bold text-base flex items-center justify-center mx-auto mb-2">
                          {root.name.slice(0, 1)}
                        </div>
                        <h4 className="font-display font-bold text-sm text-white">{root.name}</h4>
                        <p className="text-xs text-amber-400 font-medium">{root.job_title}</p>
                        <p className="text-[11px] text-ink-400 mt-1">{root.department}</p>
                        <span className="inline-block mt-3 px-2 py-0.5 rounded-full bg-ink-800 text-[10px] font-mono text-ink-300">
                          {root.role}
                        </span>
                      </div>
                    </div>

                    {/* Level 2: Managers */}
                    {directReports.length > 0 && (
                      <div className="relative pt-6">
                        <div className="absolute top-0 left-1/2 -translate-x-1/2 w-0.5 h-6 bg-paper-300" />
                        <div className="grid grid-cols-1 md:grid-cols-2 gap-4 sm:gap-8">
                          {directReports.map((mgr) => {
                            const subReports = getSubordinates(mgr.id)
                            return (
                              <div key={mgr.id} className="space-y-4">
                                <Card className="p-4 sm:p-5 border-wire-500/30 hover:shadow-md transition">
                                  <div className="flex items-center gap-3">
                                    <div className="w-10 h-10 rounded-full bg-wire-500/10 text-wire-600 font-display font-bold text-sm flex items-center justify-center shrink-0">
                                      {mgr.name.slice(0, 1)}
                                    </div>
                                    <div className="min-w-0 flex-1">
                                      <h5 className="font-display font-semibold text-sm text-ink-900 truncate">
                                        {mgr.name}
                                      </h5>
                                      <p className="text-xs text-wire-600 font-medium">{mgr.job_title}</p>
                                      <p className="text-[11px] text-ink-400">{mgr.department}</p>
                                    </div>
                                    <Badge tone="blue">{subReports.length} reports</Badge>
                                  </div>
                                </Card>

                                {/* Level 3: Individual Contributors */}
                                {subReports.length > 0 && (
                                  <div className="pl-3 sm:pl-6 border-l-2 border-paper-200 space-y-2">
                                    {subReports.map((sub) => (
                                      <Card key={sub.id} className="p-3.5 hover:bg-paper-50 transition">
                                        <div className="flex items-center justify-between">
                                          <div>
                                            <p className="font-medium text-xs text-ink-900">{sub.name}</p>
                                            <p className="text-[11px] text-ink-400">{sub.job_title}</p>
                                          </div>
                                          <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-paper-200 text-ink-600">
                                            {sub.team || sub.department}
                                          </span>
                                        </div>
                                      </Card>
                                    ))}
                                  </div>
                                )}
                              </div>
                            )
                          })}
                        </div>
                      </div>
                    )}
                  </div>
                )
              })}
            </div>
          )}

          {/* Directory Grid (Filtered or flat) */}
          {(filterDept !== 'ALL' || searchTerm) && (
            <div>
              <h3 className="font-display font-semibold text-xs tracking-wider uppercase text-ink-400 mb-4">
                Filtered Directory ({filteredNodes.length} Members)
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                {filteredNodes.map((n) => (
                  <Card key={n.id} className="p-5 hover:shadow-sm transition">
                    <div className="flex items-start gap-3">
                      <div className="w-10 h-10 rounded-full bg-paper-200 text-ink-700 font-display font-bold text-sm flex items-center justify-center shrink-0">
                        {n.name.slice(0, 1)}
                      </div>
                      <div className="min-w-0 flex-1">
                        <h4 className="font-display font-semibold text-sm text-ink-900 truncate">{n.name}</h4>
                        <p className="text-xs text-wire-600 font-medium">{n.job_title}</p>
                        <p className="text-xs text-ink-400 truncate mt-0.5 flex items-center gap-1">
                          <Mail size={11} /> {n.email}
                        </p>
                        <div className="mt-3 pt-2 border-t border-paper-100 flex items-center justify-between text-[11px] text-ink-500">
                          <span>{n.department}</span>
                          {n.manager_name && <span>Reports to: {n.manager_name.split(' ')[0]}</span>}
                        </div>
                      </div>
                    </div>
                  </Card>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
