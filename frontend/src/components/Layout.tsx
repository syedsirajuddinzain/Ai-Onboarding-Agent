import { type ReactNode } from 'react'
import { NavLink, useNavigate } from 'react-router-dom'
import {
  LayoutDashboard, MessageSquare, GraduationCap, BookOpen, Ticket as TicketIcon,
  Hash, User, Users, FileText, HeartPulse, BarChart3, ShieldCheck, LogOut,
  Calendar, Clock, CreditCard, Laptop, Network,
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
  const isPrivileged = user?.role === 'ADMIN' || user?.role === 'HR' || user?.role === 'MANAGER'
  const nav = isPrivileged ? adminNav : employeeNav

  function handleLogout() {
    logout()
    navigate('/login')
  }

  return (
    <div className="min-h-screen flex bg-paper-100">
      <aside className="w-60 shrink-0 bg-ink-950 text-paper-50 flex flex-col">
        <div className="h-16 flex items-center gap-2 px-5 border-b border-ink-800">
          <div className="w-7 h-7 rounded bg-amber-500 flex items-center justify-center font-display font-bold text-ink-950 text-sm">N</div>
          <span className="font-display font-semibold text-sm tracking-tight">Nexora HRMS</span>
        </div>

        <nav className="flex-1 overflow-y-auto py-4 px-3 space-y-0.5">
          {nav.map(({ to, label, icon: Icon }) => (
            <NavLink
              key={to}
              to={to}
              className={({ isActive }) =>
                `flex items-center gap-2.5 px-3 py-2 rounded-lg text-sm transition ${
                  isActive ? 'bg-ink-800 text-paper-50 font-medium' : 'text-ink-200 hover:bg-ink-900 hover:text-paper-50'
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
            <button onClick={handleLogout} title="Sign out" className="text-ink-400 hover:text-paper-50 transition">
              <LogOut size={15} />
            </button>
          </div>
        </div>
      </aside>

      <main className="flex-1 min-w-0 overflow-y-auto">
        <div className="max-w-6xl mx-auto p-8">{children}</div>
      </main>
    </div>
  )
}
