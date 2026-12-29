import { useState, useRef, useEffect, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { api, type ChatResponse, type MyBrainStatus, type Source } from '../api/client'
import { useAuth } from '../context/AuthContext'
import { Card, PageHeader } from '../components/ui'
import {
  Send, FileText, ThumbsUp, ThumbsDown, Brain, Database, Cpu, Zap,
  Plus, History, Settings2, AlertTriangle, CheckCircle2,
} from 'lucide-react'

interface ToolCall {
  tool: string
  kind?: string
  args: Record<string, unknown>
  result: unknown
}

interface ChatTurn {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: Source[]
  confidence?: number
  toolCalls?: ToolCall[]
  feedbackGiven?: 'UP' | 'DOWN'
  isStreaming?: boolean
  modelUsed?: string
  engineMode?: string
}

interface ConversationSummary {
  id: string
  title: string
  created_at: string
}

const EMPLOYEE_SUGGESTIONS = [
  'Check my leave balances and explain the sick leave policy',
  'Clock me in for Remote work today',
  'Apply for 1 day Casual Leave tomorrow for personal work',
  'Show my incomplete onboarding tasks',
  'What is my net monthly salary and latest payslip?',
  'Create a VPN access IT support ticket',
]

const MANAGER_EXTRA_SUGGESTION = 'Show pending leave requests awaiting my approval'

function confidenceTone(confidence: number) {
  if (confidence >= 0.6) return 'text-signal-green'
  if (confidence >= 0.25) return 'text-amber-600'
  return 'text-signal-red'
}

function classifyBadge(tc: ToolCall) {
  const kind = tc.kind
  if (
    kind === 'action' ||
    ['apply_for_leave', 'cancel_my_leave_request', 'clock_in_attendance', 'clock_out_attendance',
      'complete_onboarding_task', 'create_it_ticket', 'create_ticket', 'create_access_request',
      'review_leave_request', 'update_ticket_status', 'post_channel_announcement'].includes(tc.tool)
  ) {
    return {
      label: `Action Executed: ${tc.tool}`,
      classes: 'bg-signal-green/10 text-signal-green border border-signal-green/25',
      Icon: Zap,
    }
  }
  if (kind === 'memory' || tc.tool.includes('preference')) {
    return {
      label: `Brain Memory: ${tc.tool}`,
      classes: 'bg-purple-500/10 text-purple-700 border border-purple-500/20',
      Icon: Brain,
    }
  }
  if (kind === 'error' || tc.tool === 'error_handler') {
    return {
      label: `Recovery: ${tc.tool}`,
      classes: 'bg-signal-red/10 text-signal-red border border-signal-red/20',
      Icon: AlertTriangle,
    }
  }
  if (kind === 'read' || tc.tool.startsWith('get_') || tc.tool.startsWith('lookup_')) {
    return {
      label: `DB Lookup: ${tc.tool}`,
      classes: 'bg-amber-500/10 text-amber-700 border border-amber-500/20',
      Icon: Database,
    }
  }
  return {
    label: `Hybrid Search: ${tc.tool}`,
    classes: 'bg-wire-500/10 text-wire-700 border border-wire-500/20',
    Icon: Cpu,
  }
}

export default function AssistantPage() {
  const { user } = useAuth()
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [statusLabel, setStatusLabel] = useState('Ultron Brain thinking...')
  const [conversationId, setConversationId] = useState<string | null>(null)
  const [conversations, setConversations] = useState<ConversationSummary[]>([])
  const [showHistory, setShowHistory] = useState(false)
  const [brainStatus, setBrainStatus] = useState<MyBrainStatus | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  const isPrivileged = user?.role === 'ADMIN' || user?.role === 'HR'
  const isManagerOrHigher = isPrivileged || user?.role === 'MANAGER'
  const suggestions = isManagerOrHigher
    ? [...EMPLOYEE_SUGGESTIONS, MANAGER_EXTRA_SUGGESTION]
    : EMPLOYEE_SUGGESTIONS

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [turns])

  async function refreshMeta() {
    try {
      const [bRes, cRes] = await Promise.allSettled([
        api.get<MyBrainStatus>('/brain/my-status'),
        api.get<ConversationSummary[]>('/conversations'),
      ])
      if (bRes.status === 'fulfilled') setBrainStatus(bRes.value.data)
      if (cRes.status === 'fulfilled') setConversations(cRes.value.data.slice(0, 12))
    } catch {
      /* ignore metadata errors */
    }
  }

  useEffect(() => {
    refreshMeta()
  }, [])

  async function loadConversation(id: string) {
    try {
      const res = await api.get<{
        id: string
        messages: { id: string; role: 'user' | 'assistant'; content: string; confidence?: number; sources?: Source[] }[]
      }>(`/conversations/${id}`)
      setConversationId(res.data.id)
      setTurns(
        res.data.messages.map((m) => ({
          id: m.id,
          role: m.role,
          content: m.content,
          confidence: m.confidence,
          sources: m.sources,
        }))
      )
      setShowHistory(false)
    } catch {
      /* ignore */
    }
  }

  function startNewSession() {
    setConversationId(null)
    setTurns([])
    setShowHistory(false)
  }

  async function postChatWithRetry(message: string, convId: string | null) {
    const attempt = async (cid: string | null) =>
      api.post<ChatResponse>('/chat', { message, conversation_id: cid }, { timeout: 55000 })

    try {
      return await attempt(convId)
    } catch (err: any) {
      const status = err.response?.status
      if (status === 404 && convId) {
        setConversationId(null)
        return await attempt(null)
      }
      if (status === 502 || status === 503 || status === 504 || !err.response) {
        setStatusLabel('Waking backend & retrying...')
        await new Promise((r) => setTimeout(r, 3000))
        return await attempt(convId)
      }
      throw err
    }
  }

  async function send(message: string) {
    if (!message.trim() || loading) return
    const userTurn: ChatTurn = { id: crypto.randomUUID(), role: 'user', content: message }
    setTurns((prev) => [...prev, userTurn])
    setInput('')
    setLoading(true)
    setStatusLabel('Ultron Brain thinking...')

    const token = localStorage.getItem('nexora_token')
    const assistantTurnId = crypto.randomUUID()

    setTurns((prev) => [
      ...prev,
      {
        id: assistantTurnId,
        role: 'assistant',
        content: '',
        isStreaming: true,
      },
    ])

    if (!token) {
      setTurns((prev) =>
        prev.map((t) =>
          t.id === assistantTurnId
            ? {
                ...t,
                content: 'Your authentication session is missing. Please log in again to continue.',
                isStreaming: false,
              }
            : t
        )
      )
      setLoading(false)
      return
    }

    let receivedDone = false
    let accumulatedContent = ''
    const controller = new AbortController()
    const timer = window.setTimeout(() => controller.abort(), 55000)

    try {
      const response = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ message, conversation_id: conversationId }),
        signal: controller.signal,
      })

      if (response.status === 401) {
        localStorage.removeItem('nexora_token')
        localStorage.removeItem('nexora_user')
        setTurns((prev) =>
          prev.map((t) =>
            t.id === assistantTurnId
              ? {
                  ...t,
                  content: 'Your login session has expired. Please refresh the page and sign in again.',
                  isStreaming: false,
                }
              : t
          )
        )
        return
      }

      if (!response.ok || !response.body) {
        throw new Error(`STREAM_HTTP_${response.status}`)
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      // Persist SSE event type across chunk reads so split frames are never dropped
      let currentEvent = 'message'

      while (true) {
        const { value, done } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        for (const line of lines) {
          const trimmed = line.trim()
          if (!trimmed) {
            currentEvent = 'message'
            continue
          }

          if (trimmed.startsWith('event:')) {
            currentEvent = trimmed.slice(6).trim()
          } else if (trimmed.startsWith('data:')) {
            const dataStr = trimmed.slice(5).trim()
            try {
              const data = JSON.parse(dataStr)

              if (currentEvent === 'status' && data.status) {
                setStatusLabel(data.status)
              } else if (currentEvent === 'tools') {
                const tools = data.tool_calls || []
                setTurns((prev) =>
                  prev.map((t) => (t.id === assistantTurnId ? { ...t, toolCalls: tools } : t))
                )
              } else if (currentEvent === 'token') {
                accumulatedContent += data.token || ''
                setTurns((prev) =>
                  prev.map((t) => (t.id === assistantTurnId ? { ...t, content: accumulatedContent } : t))
                )
              } else if (currentEvent === 'done') {
                receivedDone = true
                if (data.conversation_id) setConversationId(data.conversation_id)
                setTurns((prev) =>
                  prev.map((t) =>
                    t.id === assistantTurnId
                      ? {
                          ...t,
                          id: data.message_id || t.id,
                          sources: data.sources || [],
                          confidence: data.confidence ?? 1.0,
                          modelUsed: data.model_used || '',
                          engineMode: data.engine_mode || '',
                          isStreaming: false,
                        }
                      : t
                  )
                )
              }
            } catch {
              /* ignore malformed partial JSON frame */
            }
          }
        }
      }

      if (!receivedDone && !accumulatedContent) {
        throw new Error('EMPTY_STREAM')
      }

      setTurns((prev) =>
        prev.map((t) => (t.id === assistantTurnId ? { ...t, isStreaming: false } : t))
      )
      refreshMeta()
    } catch {
      // Seamless automatic fallback to non-streaming /chat + retry
      try {
        const res = await postChatWithRetry(message, conversationId)
        setConversationId(res.data.conversation_id)
        setTurns((prev) =>
          prev.map((t) =>
            t.id === assistantTurnId
              ? {
                  ...t,
                  id: res.data.message_id,
                  content: res.data.answer,
                  sources: res.data.sources,
                  confidence: res.data.confidence,
                  toolCalls: res.data.tool_calls,
                  modelUsed: res.data.model_used || '',
                  engineMode: res.data.engine_mode || '',
                  isStreaming: false,
                }
              : t
          )
        )
        refreshMeta()
      } catch (err: any) {
        let errorMessage = 'Unable to reach assistant backend.'
        const status = err.response?.status
        const detail = err.response?.data?.detail

        if (status === 401) {
          errorMessage = 'Your login session has expired. Please sign in again to continue.'
        } else if (status === 502 || status === 503 || status === 504) {
          errorMessage =
            detail ||
            'The backend service is waking up from sleep (~30-50s on free Render instances). Please send your message again in a few seconds.'
        } else if (detail) {
          errorMessage = detail
        } else {
          // Verify whether backend /api/health is actually up before reporting offline
          try {
            await api.get('/health', { timeout: 5000 })
            errorMessage = `Request timed out while processing (${err.message || 'network timeout'}). Please try again.`
          } catch {
            errorMessage =
              'Backend server did not respond to health check. If deployed on Render free tier, allow ~40s for cold boot and refresh.'
          }
        }

        setTurns((prev) =>
          prev.map((t) =>
            t.id === assistantTurnId
              ? {
                  ...t,
                  content: errorMessage,
                  isStreaming: false,
                }
              : t
          )
        )
      }
    } finally {
      window.clearTimeout(timer)
      setLoading(false)
    }
  }

  async function giveFeedback(messageId: string, rating: 'UP' | 'DOWN') {
    setTurns((prev) => prev.map((t) => (t.id === messageId ? { ...t, feedbackGiven: rating } : t)))
    try {
      await api.post(`/messages/${messageId}/feedback`, { rating })
    } catch {
      /* best-effort */
    }
  }

  function handleSubmit(e: FormEvent) {
    e.preventDefault()
    send(input)
  }

  return (
    <div className="flex flex-col h-[calc(100dvh-7.5rem)] md:h-[calc(100vh-4rem)]">
      <PageHeader
        title="Nexora ULTRON Brain"
        subtitle="Autonomous multi-step LLM agent executing real HR actions, live database lookups, and verified knowledge search."
        action={
          <div className="flex flex-wrap items-center gap-2">
            {brainStatus && (
              <div
                className={`inline-flex items-center gap-1.5 text-xs px-2.5 py-1.5 rounded-lg border font-medium ${
                  brainStatus.has_any_llm
                    ? 'bg-signal-green/10 text-signal-green border-signal-green/25'
                    : 'bg-amber-500/10 text-amber-700 border-amber-500/25'
                }`}
              >
                {brainStatus.has_any_llm ? (
                  <>
                    <CheckCircle2 size={13} />
                    <span>
                      {brainStatus.top_provider || brainStatus.primary_provider}
                      {brainStatus.top_model ? ` · ${brainStatus.top_model}` : ''}
                    </span>
                  </>
                ) : (
                  <>
                    <AlertTriangle size={13} />
                    <span>Offline Tool Mode</span>
                  </>
                )}
              </div>
            )}

            {isPrivileged && (
              <Link
                to="/brain-settings"
                className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1.5 rounded-lg border border-paper-200 bg-white text-ink-700 hover:border-wire-500 transition"
              >
                <Settings2 size={13} />
                <span>Brain Setup</span>
              </Link>
            )}

            {conversations.length > 0 && (
              <button
                onClick={() => setShowHistory((v) => !v)}
                className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1.5 rounded-lg border border-paper-200 bg-white text-ink-700 hover:border-wire-500 transition"
              >
                <History size={13} />
                <span className="hidden sm:inline">Sessions</span>
              </button>
            )}

            <button
              onClick={startNewSession}
              className="inline-flex items-center gap-1.5 text-xs px-2.5 py-1.5 rounded-lg bg-ink-900 text-paper-50 hover:bg-ink-800 transition"
            >
              <Plus size={13} />
              <span>New</span>
            </button>
          </div>
        }
      />

      {showHistory && conversations.length > 0 && (
        <Card className="mb-3 p-3 bg-paper-50 border-paper-200">
          <div className="text-[11px] font-semibold uppercase tracking-wider text-ink-400 mb-2">
            Recent Brain Sessions
          </div>
          <div className="flex flex-wrap gap-1.5">
            {conversations.map((c) => (
              <button
                key={c.id}
                onClick={() => loadConversation(c.id)}
                className={`text-xs px-2.5 py-1 rounded-md border transition truncate max-w-[220px] ${
                  conversationId === c.id
                    ? 'bg-ink-900 text-paper-50 border-ink-900'
                    : 'bg-white text-ink-700 border-paper-200 hover:border-wire-500'
                }`}
              >
                {c.title}
              </button>
            ))}
          </div>
        </Card>
      )}

      <Card className="flex-1 flex flex-col overflow-hidden shadow-sm">
        <div className="flex-1 overflow-y-auto p-3.5 sm:p-6 space-y-4 sm:space-y-6">
          {turns.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center px-3 sm:px-8">
              <div className="w-12 h-12 rounded-2xl bg-amber-500/10 flex items-center justify-center text-amber-600 mb-4">
                <Brain size={24} />
              </div>
              <h3 className="text-base font-display font-semibold text-ink-900">
                Autonomous Ultron HRMS Brain
              </h3>
              <p className="text-xs text-ink-400 mt-1 max-w-md">
                Ask me to take real employee actions (clock in/out, apply for leave, complete onboarding tasks, open tickets) or answer company policy questions.
              </p>
              <div className="mt-5 flex flex-wrap gap-2 justify-center max-w-xl">
                {suggestions.map((s) => (
                  <button
                    key={s}
                    onClick={() => send(s)}
                    className="text-xs px-3 py-1.5 rounded-full border border-paper-200 text-ink-600 hover:border-wire-500 hover:text-wire-600 transition bg-white shadow-2xs"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {turns.map((turn) => (
            <div key={turn.id} className={`flex ${turn.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[92%] sm:max-w-[82%] ${turn.role === 'user' ? '' : 'w-full'}`}>
                <div
                  className={`rounded-2xl px-3.5 sm:px-5 py-2.5 sm:py-3 text-xs sm:text-sm leading-relaxed whitespace-pre-wrap ${
                    turn.role === 'user'
                      ? 'bg-ink-900 text-paper-50'
                      : 'bg-paper-100 text-ink-900 border border-paper-200/80'
                  }`}
                >
                  {turn.content || (turn.isStreaming ? statusLabel : '')}
                </div>

                {turn.role === 'assistant' && (
                  <div className="mt-2.5 space-y-2">
                    {turn.toolCalls && turn.toolCalls.length > 0 && (
                      <div className="flex flex-wrap gap-2">
                        {turn.toolCalls.map((tc, idx) => {
                          const badge = classifyBadge(tc)
                          const Icon = badge.Icon
                          return (
                            <span
                              key={idx}
                              className={`inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-md font-mono font-medium ${badge.classes}`}
                            >
                              <Icon size={12} />
                              <span>{badge.label}</span>
                            </span>
                          )
                        })}
                      </div>
                    )}

                    {turn.sources && turn.sources.length > 0 && (
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <span className="text-[11px] font-semibold text-ink-400 uppercase tracking-wider">
                            Grounded Citations
                          </span>
                          {turn.confidence !== undefined && (
                            <span className={`text-[11px] font-mono font-medium ${confidenceTone(turn.confidence)}`}>
                              ({(turn.confidence * 100).toFixed(0)}% match)
                            </span>
                          )}
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {turn.sources.map((s, i) => (
                            <span
                              key={i}
                              title={s.snippet}
                              className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-md bg-paper-200 text-ink-700 cursor-help"
                            >
                              <FileText size={11} className="text-wire-600" />
                              <span className="font-medium">{s.title}</span>
                              <span className="text-[10px] text-ink-400 font-mono">
                                {(s.similarity * 100).toFixed(0)}%
                              </span>
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {!turn.isStreaming && turn.content && (
                      <div className="flex items-center gap-3 pt-1">
                        <div className="flex items-center gap-1">
                          <button
                            onClick={() => giveFeedback(turn.id, 'UP')}
                            className={`p-1 rounded transition ${
                              turn.feedbackGiven === 'UP'
                                ? 'text-signal-green'
                                : 'text-ink-300 hover:text-ink-600'
                            }`}
                            title="Accurate and helpful"
                          >
                            <ThumbsUp size={13} />
                          </button>
                          <button
                            onClick={() => giveFeedback(turn.id, 'DOWN')}
                            className={`p-1 rounded transition ${
                              turn.feedbackGiven === 'DOWN'
                                ? 'text-signal-red'
                                : 'text-ink-300 hover:text-ink-600'
                            }`}
                            title="Inaccurate or needs improvement"
                          >
                            <ThumbsDown size={13} />
                          </button>
                        </div>
                        {turn.modelUsed && (
                          <span className="text-[11px] font-mono text-ink-400">
                            Engine: {turn.modelUsed}
                          </span>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}

          <div ref={bottomRef} />
        </div>

        <form onSubmit={handleSubmit} className="border-t border-paper-200 p-2.5 sm:p-4 flex gap-2 bg-white">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Command Ultron Brain: 'Clock me in remote', 'Apply 1 day SL tomorrow', 'Leave policy'..."
            className="flex-1 rounded-lg border border-paper-200 px-3 sm:px-4 py-2 sm:py-2.5 text-xs sm:text-sm outline-none focus:border-wire-500 transition"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="rounded-lg bg-ink-900 text-paper-50 px-3.5 sm:px-5 py-2 sm:py-2.5 hover:bg-ink-800 transition disabled:opacity-50 flex items-center gap-1.5 text-xs sm:text-sm font-medium shrink-0"
          >
            <Send size={14} />
            <span className="hidden sm:inline">Execute</span>
          </button>
        </form>
      </Card>
    </div>
  )
}
