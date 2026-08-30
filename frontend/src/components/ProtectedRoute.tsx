import { type ReactNode } from 'react'
import { Navigate } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import Layout from './Layout'

export default function ProtectedRoute({ children, requireRoles }: { children: ReactNode; requireRoles?: string[] }) {
  const { user } = useAuth()

  if (!user) return <Navigate to="/login" replace />
  if (requireRoles && !requireRoles.includes(user.role)) return <Navigate to="/dashboard" replace />

  return <Layout>{children}</Layout>
}
