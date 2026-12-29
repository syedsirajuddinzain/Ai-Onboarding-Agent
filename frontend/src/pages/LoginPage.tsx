import { useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'

const DEMO_ACCOUNTS = [
  { email: 'admin@nexora.local', role: 'Admin' },
  { email: 'hr@nexora.local', role: 'HR' },
  { email: 'manager@nexora.local', role: 'Manager' },
  { email: 'employee@nexora.local', role: 'Employee (Backend Dev)' },
  { email: 'frontend@nexora.local', role: 'Employee (Frontend Dev)' },
]

export default function LoginPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [error, setError] = useState<string | null>(null)
  const { login, loading } = useAuth()
  const navigate = useNavigate()

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    try {
      await login(email.trim(), password)
      navigate('/dashboard')
    } catch (err: any) {
      const status = err?.response?.status
      const detail = err?.response?.data?.detail
      if (status === 401) {
        setError(detail || 'Invalid email or password.')
      } else if (status === 502 || status === 503 || status === 504) {
        setError(detail || 'Backend/database is waking up or not connected yet. Wait 30s and retry (or check Render DATABASE_URL).')
      } else if (detail) {
        setError(String(detail))
      } else {
        setError(`Unable to reach login server (${err?.message || 'network error'}).`)
      }
    }
  }

  return (
    <div className="min-h-screen flex bg-ink-950">
      {/* Left: brand panel */}
      <div className="hidden lg:flex lg:w-1/2 flex-col justify-between p-12 bg-ink-950 text-paper-50 relative overflow-hidden">
        <div className="absolute inset-0 opacity-[0.07]" style={{
          backgroundImage: 'linear-gradient(var(--color-paper-50) 1px, transparent 1px), linear-gradient(90deg, var(--color-paper-50) 1px, transparent 1px)',
          backgroundSize: '40px 40px',
        }} />
        <div className="relative z-10">
          <div className="flex items-center gap-2">
            <div className="w-8 h-8 rounded bg-amber-500 flex items-center justify-center font-display font-bold text-ink-950">N</div>
            <span className="font-display font-semibold text-lg tracking-tight">Nexora Technologies</span>
          </div>
        </div>
        <div className="relative z-10 max-w-md">
          <p className="font-display text-3xl leading-snug text-paper-50">
            Everything a new Nexorian needs to know, <span className="text-amber-500">answered with a source.</span>
          </p>
          <p className="mt-4 text-ink-200 text-sm leading-relaxed">
            Policies, engineering docs, onboarding plans, and codebase knowledge —
            grounded in what's actually current, never invented.
          </p>
        </div>
        <div className="relative z-10 text-xs text-ink-400 font-mono">
          AI Employee Onboarding &amp; Internal Knowledge Agent
        </div>
      </div>

      {/* Right: login form */}
      <div className="flex-1 flex items-center justify-center bg-paper-50 p-8">
        <div className="w-full max-w-sm">
          <div className="lg:hidden mb-8 flex items-center gap-2">
            <div className="w-8 h-8 rounded bg-amber-500 flex items-center justify-center font-display font-bold text-ink-950">N</div>
            <span className="font-display font-semibold text-lg text-ink-900">Nexora Technologies</span>
          </div>
          <h1 className="font-display text-2xl font-semibold text-ink-900">Sign in</h1>
          <p className="text-ink-400 text-sm mt-1">Access your onboarding workspace.</p>

          <form onSubmit={handleSubmit} className="mt-8 space-y-4">
            <div>
              <label className="block text-xs font-medium text-ink-600 mb-1.5" htmlFor="email">Email</label>
              <input
                id="email"
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5 text-sm text-ink-900 focus:border-wire-500 outline-none transition"
                placeholder="you@nexora.local"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-ink-600 mb-1.5" htmlFor="password">Password</label>
              <input
                id="password"
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-ink-200 bg-white px-3 py-2.5 text-sm text-ink-900 focus:border-wire-500 outline-none transition"
                placeholder="••••••••"
              />
            </div>
            {error && <p className="text-sm text-signal-red">{error}</p>}
            <button
              type="submit"
              disabled={loading}
              className="w-full rounded-lg bg-ink-900 text-paper-50 py-2.5 text-sm font-medium hover:bg-ink-800 transition disabled:opacity-60"
            >
              {loading ? 'Signing in…' : 'Sign in'}
            </button>
          </form>

          <div className="mt-8 pt-6 border-t border-paper-200">
            <p className="text-xs font-medium text-ink-400 mb-2">Demo accounts (password: Nexora@Demo123)</p>
            <div className="space-y-1">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.email}
                  type="button"
                  onClick={() => { setEmail(acc.email); setPassword('Nexora@Demo123') }}
                  className="w-full flex items-center justify-between text-left text-xs px-2.5 py-1.5 rounded-md hover:bg-paper-100 transition group"
                >
                  <span className="font-mono text-ink-600 group-hover:text-ink-900">{acc.email}</span>
                  <span className="text-ink-400">{acc.role}</span>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  )
}
