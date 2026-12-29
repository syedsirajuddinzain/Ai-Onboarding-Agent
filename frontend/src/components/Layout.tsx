import { useState, type ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, MessageSquare, GraduationCap, BookOpen, Ticket as TicketIcon,
  Hash, User, Users, FileText, HeartPulse, BarChart3, ShieldCheck, LogOut,
  Calendar, Clock, CreditCard, Laptop, Network, Menu, X, Brain,
} from 'lucide-react'
import { useAuth } from '../context/AuthContext'

const employeeNav = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/assistant', label: 'AI Assistant', icon: MessageSquare },
  { to: '/leaves', label: 'Leaves Hub', icon: Calendar },
  { to: '/attendance', label: 'Attendance', icon: Clock },
  { to: '/payroll', label: 'Payroll & Salary', icon: CreditCard },
  { to: '/assets', label: 'Hardware Assets', icon: Laptop },
  { to: '/org-chart', label: 'Org Hierarchy', icon: Network },
  { to: '/onboarding', label: 'My Onboarding', icon: GraduationCap },
  { to: '/knowledge', label: 'Knowledge', icon: BookOpen },
  { to: '/tickets', label: 'My Tickets', icon: TicketIcon },
  { to: '/messages', label: 'Messages', icon: Hash },
  { to: '/profile', label: 'Profile', icon: User },
]

const adminNav = [
  { to: '/dashboard', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/assistant', label: 'AI Assistant', icon: MessageSquare },
  { to: '/leaves', label: 'Leaves & Approvals', icon: Calendar },
  { to: '/attendance', label: 'Live Attendance', icon: Clock },
  { to: '/payroll', label: 'Payroll & Slips', icon: CreditCard },
  { to: '/assets', label: 'Hardware Assets', icon: Laptop },
  { to: '/org-chart', label: 'Org Hierarchy', icon: Network },
  { to: '/employees', label: 'Employees', icon: Users },
  { to: '/documents', label: 'Documents', icon: FileText },
  { to: '/knowledge-health', label: 'Knowledge Health', icon: HeartPulse },
  { to: '/onboarding', label: 'Onboarding', icon: GraduationCap },
  { to: '/tickets', label: 'Tickets', icon: TicketIcon },
  { to: '/analytics', label: 'Analytics', icon: BarChart3 },
  { to: '/messages', label: 'Messages', icon: Hash },
  { to: '/audit-logs', label: 'Audit Logs', icon: ShieldCheck },
  { to: '/profile', label: 'Profile', icon: User },
]

export default function Layout({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const isPrivileged = user?.role === 'ADMIN' || user?.role === 'HR' || user?.role === 'MANAGER'
  const isAdminOrHr = user?.role === 'ADMIN' || user?.role === 'HR'
  const baseNav = isPrivileged ? adminNav : employeeNav
  const nav = isAdminOrHr
    ? [
        ...baseNav.slice(0, 2),
        { to: '/brain-settings', label: 'AI Brain Setup', icon: Brain },
        ...baseNav.slice(2),
      ]
    : baseNav

  function handleLogout() {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen flex flex-col md:flex-row bg-paper-100">
      {/* ==================================================================== */}
      {/* MOBILE TOP BAR (Visible only on < md screens)                       */}
      {/* ==================================================================== */}
      <header className="md:hidden sticky top-0 z-30 bg-ink-950 text-paper-50 border-b border-ink-800 px-4 h-14 flex items-center justify-between shadow-xs">
        <div className="flex items-center gap-2.5">
          <button
            onClick={() => setMobileMenuOpen(true)}
            className="p-1.5 rounded-lg text-ink-300 hover:text-white hover:bg-ink-800 transition"
            aria-label="Open menu"
          >
            <Menu size={20} />
          </button>
          <div className="flex items-center gap-2">
            <div className="w-6 h-6 rounded bg-amber-500 flex items-center justify-center font-display font-bold text-ink-950 text-xs">
              N
            </div>
            <span className="font-display font-semibold text-sm tracking-tight">Nexora HRMS</span>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <div className="w-7 h-7 rounded-full bg-ink-800 flex items-center justify-center text-xs font-semibold text-amber-400">
            {(user?.full_name || user?.email || '?').slice(0, 1).toUpperCase()}
          </div>
        </div>
      </header>

      {/* ==================================================================== */}
      {/* MOBILE SLIDE-OVER DRAWER OVERLAY                                     */}
      {/* ==================================================================== */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 md:hidden flex">
          {/* Backdrop blur */}
          <div
            className="fixed inset-0 bg-ink-950/70 backdrop-blur-xs transition-opacity animate-in fade-in"
            onClick={() => setMobileMenuOpen(false)}
          />

          {/* Drawer content */}
          <aside className="relative w-72 max-w-[80vw] bg-ink-950 text-paper-50 flex flex-col h-full shadow-2xl z-10 animate-in slide-in-from-left duration-200">
            {/* Header */}
            <div className="h-14 flex items-center justify-between px-4 border-b border-ink-800">
              <div className="flex items-center gap-2">
                <div className="w-6 h-6 rounded bg-amber-500 flex items-center justify-center font-display font-bold text-ink-950 text-xs">
                  N
                </div>
                <span className="font-display font-semibold text-sm tracking-tight">Nexora HRMS</span>
              </div>
              <button
                onClick={() => setMobileMenuOpen(false)}
                className="p-1 rounded-lg text-ink-400 hover:text-white hover:bg-ink-800 transition"
              >
                <X size={18} />
              </button>
            </div>

            {/* Links */}
            <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-0.5">
              {nav.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    `flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm transition ${
                      isActive
                        ? 'bg-ink-800 text-paper-50 font-medium'
                        : 'text-ink-200 hover:bg-ink-900 hover:text-paper-50'
                    }`
                  }
                >
                  <Icon size={17} strokeWidth={2} />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>

            {/* User Profile & Sign Out */}
            <div className="p-3 border-t border-ink-800 bg-ink-900/40">
              <div className="flex items-center gap-2.5 px-2 py-2">
                <div className="w-8 h-8 rounded-full bg-ink-700 flex items-center justify-center text-xs font-semibold text-amber-400">
                  {(user?.full_name || user?.email || '?').slice(0, 1).toUpperCase()}
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-medium truncate text-paper-50">{user?.full_name || user?.email}</p>
                  <p className="text-[11px] text-ink-400">{user?.role}</p>
                </div>
                <button
                  onClick={handleLogout}
                  title="Sign out"
                  className="p-1.5 rounded-lg text-ink-400 hover:text-signal-red hover:bg-ink-800 transition"
                >
                  <LogOut size={16} />
                </button>
              </div>
            </div>
          </aside>
        </div>
      )}

      {/* ==================================================================== */}
      {/* DESKTOP SIDEBAR (Visible on md+ screens)                             */}
      {/* ==================================================================== */}
      <aside className="hidden md:flex w-60 shrink-0 bg-ink-950 text-paper-50 flex-col h-screen sticky top-0">
        <div className="h-16 flex items-center gap-2 px-5 border-b border-ink-800">
          <div className="w-7 h-7 rounded bg-amber-500 flex items-center justify-center font-display font-bold text-ink-950 text-sm">
            N
          </div>
          <span className="font-display font-semibold text-sm tracking-tight">Nexora HRMS</span>
        </div>

        <nav className="flex-1 overflow-y-auto py-4 px-3 space-y-0.5">
          {nav.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition ${
                  isActive
                    ? 'bg-ink-800 text-paper-50 font-medium'
                    : 'text-ink-200 hover:bg-ink-900 hover:text-paper-50'
                }`
              }
            >
              <Icon size={16} strokeWidth={2} />
              {label}
            </NavLink>
          ))}
        </nav>

        <div className="p-3 border-t border-ink-800">
          <div className="flex items-center gap-2.5 px-2 py-2">
            <div className="w-8 h-8 rounded-full bg-ink-700 flex items-center justify-center text-xs font-medium">
              {(user?.full_name || user?.email || '?').slice(0, 1).toUpperCase()}
            </div>
            <div className="min-w-0 flex-1">
              <p className="text-xs font-medium truncate">{user?.full_name || user?.email}</p>
              <p className="text-[11px] text-ink-400">{user?.role}</p>
            </div>
            <button
              onClick={handleLogout}
              title="Sign out"
              className="p-1 rounded text-ink-400 hover:text-paper-50 transition"
            >
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </aside>

      {/* ==================================================================== */}
      {/* MAIN CONTENT AREA                                                   */}
      {/* ==================================================================== */}
      <main className="flex-1 min-w-0 overflow-y-auto">
        <div className="max-w-6xl mx-auto p-4 sm:p-6 lg:p-8">{children}</div>
      </main>
    </div>
  )
}
