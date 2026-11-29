import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { hrmsApi, type CompanyAssetItem } from '../api/hrms'
import { Card, PageHeader, Badge, LoadingState, EmptyState } from '../components/ui'
import { Laptop, KeyRound, Monitor, HardDrive, ShieldCheck, Wrench, ArrowRight } from 'lucide-react'

export default function AssetsPage() {
  const { data: assets, isLoading } = useQuery<CompanyAssetItem[]>({
    queryKey: ['company-assets'],
    queryFn: hrmsApi.getAssets,
  })

  const getCategoryIcon = (cat: string) => {
    switch (cat.toUpperCase()) {
      case 'LAPTOP':
        return <Laptop size={22} className="text-wire-600" />
      case 'SECURITY_KEY':
        return <KeyRound size={22} className="text-amber-500" />
      case 'MONITOR':
        return <Monitor size={22} className="text-emerald-600" />
      default:
        return <HardDrive size={22} className="text-ink-600" />
    }
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Hardware & Assigned Assets"
        subtitle="Inventory of company-issued workstation laptops, security tokens, and peripherals."
        action={
          <Link
            to="/tickets"
            className="flex items-center gap-2 border border-paper-200 bg-white text-ink-800 px-4 py-2.5 rounded-lg text-sm font-medium hover:border-ink-800 transition shadow-xs"
          >
            <Wrench size={15} /> Report Hardware Issue
          </Link>
        }
      />

      {isLoading ? (
        <LoadingState label="Loading assigned assets..." />
      ) : !assets || assets.length === 0 ? (
        <EmptyState
          title="No hardware assigned"
          description="You do not have any registered company assets assigned to your profile."
        />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {assets.map((a: CompanyAssetItem) => (
            <Card key={a.id} className="p-6 hover:shadow-sm transition flex flex-col justify-between">
              <div>
                <div className="flex items-center justify-between mb-4">
                  <div className="p-2.5 rounded-xl bg-paper-100 border border-paper-200">
                    {getCategoryIcon(a.category)}
                  </div>
                  <Badge tone={a.status === 'ASSIGNED' ? 'green' : 'neutral'}>{a.status}</Badge>
                </div>

                <h3 className="font-display font-semibold text-base text-ink-900">{a.name}</h3>
                <p className="text-xs text-ink-400 font-mono mt-0.5">Tag: {a.asset_tag}</p>

                <div className="mt-5 space-y-2 text-xs border-t border-paper-100 pt-3">
                  <div className="flex justify-between">
                    <span className="text-ink-400">Serial Number</span>
                    <span className="font-mono text-ink-800 font-medium">{a.serial_number}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-ink-400">Category</span>
                    <span className="text-ink-700 capitalize">{a.category.replace('_', ' ').toLowerCase()}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-ink-400">Assigned Since</span>
                    <span className="text-ink-700 font-mono">{a.assigned_date || 'Standard Issue'}</span>
                  </div>
                </div>
              </div>

              <div className="mt-6 pt-3 border-t border-paper-100 flex items-center justify-between text-xs">
                <span className="text-signal-green flex items-center gap-1 font-medium">
                  <ShieldCheck size={13} /> Encrypted & Enrolled
                </span>
                <Link
                  to="/tickets"
                  className="text-wire-600 hover:text-wire-700 font-medium inline-flex items-center gap-1"
                >
                  Need Support <ArrowRight size={11} />
                </Link>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
