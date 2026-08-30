import { type ReactNode } from 'react'
import { Loader2 } from 'lucide-react'

export function Card({ children, className = '' }: { children: ReactNode; className?: string }) {
  return <div className={`bg-white rounded-xl border border-paper-200 ${className}`}>{children}</div>
}

export function PageHeader({ title, subtitle, action }: { title: string; subtitle?: string; action?: ReactNode }) {
  return (
    <div className="flex items-start justify-between mb-6">
      <div>
        <h1 className="font-display text-2xl font-semibold text-ink-900">{title}</h1>
        {subtitle && <p className="text-sm text-ink-400 mt-1">{subtitle}</p>}
      </div>
      {action}
    </div>
  )
}

export function Badge({ children, tone = 'neutral' }: { children: ReactNode; tone?: 'neutral' | 'green' | 'amber' | 'red' | 'blue' }) {
  const tones: Record<string, string> = {
    neutral: 'bg-paper-200 text-ink-600',
    green: 'bg-signal-green/10 text-signal-green',
    amber: 'bg-amber-500/10 text-amber-600',
    red: 'bg-signal-red/10 text-signal-red',
    blue: 'bg-wire-500/10 text-wire-600',
  }
  return <span className={`inline-flex items-center px-2 py-0.5 rounded-full text-xs font-medium ${tones[tone]}`}>{children}</span>
}

export function LoadingState({ label = 'Loading…' }: { label?: string }) {
  return (
    <div className="flex items-center gap-2 text-sm text-ink-400 py-12 justify-center">
      <Loader2 size={16} className="animate-spin" />
      {label}
    </div>
  )
}

export function EmptyState({ title, description }: { title: string; description?: string }) {
  return (
    <div className="text-center py-12">
      <p className="text-sm font-medium text-ink-600">{title}</p>
      {description && <p className="text-sm text-ink-400 mt-1">{description}</p>}
    </div>
  )
}

export function ErrorState({ message }: { message: string }) {
  return (
    <div className="rounded-lg bg-signal-red/5 border border-signal-red/20 px-4 py-3 text-sm text-signal-red">
      {message}
    </div>
  )
}
