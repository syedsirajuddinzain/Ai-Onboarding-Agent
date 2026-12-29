import axios from 'axios'

export const api = axios.create({
  baseURL: '/api',
})

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('nexora_token')
  if (token) {
    config.headers.Authorization = `Bearer ${token}`
  }
  return config
})

api.interceptors.response.use(
  (response) => response,
  (error) => {
    const reqUrl = String(error.config?.url || '')
    const isLoginRequest = reqUrl.includes('/auth/login')
    if (error.response?.status === 401 && !isLoginRequest) {
      localStorage.removeItem('nexora_token')
      localStorage.removeItem('nexora_user')
      if (window.location.pathname !== '/login') {
        window.location.href = '/login'
      }
    }
    return Promise.reject(error)
  }
)

export interface CurrentUser {
  id: string
  email: string
  role: 'ADMIN' | 'HR' | 'MANAGER' | 'EMPLOYEE'
  full_name: string | null
  employee_id: string | null
}

export interface Source {
  document_id: string | null
  title: string
  snippet: string
  similarity: number
}

export interface ChatResponse {
  conversation_id: string
  message_id: string
  answer: string
  category: string
  confidence: number
  sources: Source[]
  tool_calls: { tool: string; kind?: string; args: Record<string, unknown>; result: unknown }[]
  engine_mode?: string
  model_used?: string
}

export interface MyBrainStatus {
  has_any_llm: boolean
  primary_provider: string
  active_providers: string[]
  ready_rung_count: number
  top_model: string | null
  top_provider: string | null
}

export interface BrainRungState {
  rung_id: string
  provider: string
  model: string
  status: 'ready' | 'cooldown' | 'gone'
  cooldown_seconds_left: number
}

export interface BrainStatusResponse {
  primary_provider: string
  has_any_llm: boolean
  system_instructions: string
  providers: Record<string, { configured: boolean; masked_key?: string; model?: string; base_url?: string }>
  rungs: BrainRungState[]
}

export interface DocumentVersion {
  id: string
  version_number: number
  filename: string
  status: string
  is_current: boolean
  chunk_count: number
  created_at: string
}

export interface DocumentOut {
  id: string
  title: string
  category: string
  owner: string | null
  allowed_roles: string
  created_at: string
  current_version: DocumentVersion | null
  version_count: number
}

export interface OnboardingTask {
  id: string
  title: string
  description: string
  estimated_minutes: number
  status: 'PENDING' | 'IN_PROGRESS' | 'COMPLETED'
  completed_at: string | null
  related_document_id: string | null
}

export interface OnboardingProgress {
  employee_id: string
  total_tasks: number
  completed_tasks: number
  percent_complete: number
  tasks: OnboardingTask[]
}

export interface Ticket {
  id: string
  code: string
  employee_id: string
  employee_name: string | null
  category: string
  subject: string
  description: string
  status: string
  created_via_agent: boolean
  created_at: string
  updated_at: string
}

export interface Employee {
  id: string
  full_name: string
  email: string
  role: string
  department: string
  job_title: string
  experience_level: string
  team: string | null
  project: string | null
  manager: string | null
  joining_date: string
  is_active: boolean
}
