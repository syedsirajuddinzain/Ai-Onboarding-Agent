import { useState, useRef, useEffect, type FormEvent } from 'react'
import { api, type ChatResponse, type Source } from '../api/client'
import { Card, PageHeader } from '../components/ui'
import {
  Send, FileText, ThumbsUp, ThumbsDown, Sparkles, Database, Cpu
} from 'lucide-react'

interface ToolCall {
  tool: string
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
}

const SUGGESTIONS = [
  'How many casual leave days do I have left?',
  'What is my net monthly salary breakdown?',
  'Show my assigned laptop and security tokens',
  'What is the company leave policy?',
  'What are the rules for Remote / WFH attendance?',
  'Where is JWT validation implemented?',
]

function confidenceTone(confidence: number) {
  if (confidence >= 0.6) return 'text-signal-green'
  if (confidence >= 0.25) return 'text-amber-600'
  return 'text-signal-red'
}

export default function AssistantPage() {
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const [input, setInput] = useState('')
  const [loading, setLoading] = useState(false)
  const [conversationId, setConversationId] = useState<string | null>(null)
  const bottomRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [turns])

  async function send(message: string) {
    if (!message.trim() || loading) return
    const userTurn: ChatTurn = { id: crypto.randomUUID(), role: 'user', content: message }
    setTurns((prev) => [...prev, userTurn])
    setInput('')
    setLoading(true)

    const token = localStorage.getItem('nexora_token')
    const assistantTurnId = crypto.randomUUID()

    // Add empty placeholder for assistant
    setTurns((prev) => [
      ...prev,
      {
        id: assistantTurnId,
        role: 'assistant',
        content: '',
        isStreaming: true,
      },
    ])

    try {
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
        return
      }

      // Attempt SSE streaming
      const response = await fetch('/api/chat/stream', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ message, conversation_id: conversationId }),
      })

      if (response.status === 401) {
        localStorage.removeItem('nexora_token')
        localStorage.removeItem('nexora_user')
        setTurns((prev) =>
          prev.map((t) =>
            t.id === assistantTurnId
              ? {
                  ...t,
                  content: 'Your authentication session has expired. Please refresh the page or log in again.',
                  isStreaming: false,
                }
              : t
          )
        )
        return
      }

      if (!response.ok || !response.body) {
        throw new Error(`STREAM_FAIL_${response.status}`)
      }

      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let accumulatedContent = ''
      let accumulatedSources: Source[] = []
      let accumulatedConfidence = 1.0
      let accumulatedTools: ToolCall[] = []
      let buffer = ''

      while (true) {
        const { value, done } = await reader.read()
        if (done) break

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        let currentEvent = 'message'
        for (const line of lines) {
          const trimmed = line.trim()
          if (!trimmed) continue

          if (trimmed.startsWith('event:')) {
            currentEvent = trimmed.replace('event:', '').trim()
          } else if (trimmed.startsWith('data:')) {
            const dataStr = trimmed.replace('data:', '').trim()
            try {
              const data = JSON.parse(dataStr)

              if (currentEvent === 'tools') {
                accumulatedTools = data.tool_calls || []
                setTurns((prev) =>
                  prev.map((t) => (t.id === assistantTurnId ? { ...t, toolCalls: accumulatedTools } : t))
                )
              } else if (currentEvent === 'token') {
                accumulatedContent += data.token
                setTurns((prev) =>
                  prev.map((t) => (t.id === assistantTurnId ? { ...t, content: accumulatedContent } : t))
                )
              } else if (currentEvent === 'done') {
                if (data.conversation_id) setConversationId(data.conversation_id)
                accumulatedSources = data.sources || []
                accumulatedConfidence = data.confidence ?? 1.0
                setTurns((prev) =>
                  prev.map((t) =>
                    t.id === assistantTurnId
                      ? {
                          ...t,
                          id: data.message_id || t.id,
                          sources: accumulatedSources,
                          confidence: accumulatedConfidence,
                          isStreaming: false,
                        }
                      : t
                  )
                )
              }
            } catch {
              // ignore parse errors
            }
          }
        }
      }

      // Finalize turn
      setTurns((prev) =>
        prev.map((t) => (t.id === assistantTurnId ? { ...t, isStreaming: false } : t))
      )
    } catch {
      // Fallback to standard HTTP endpoint
      try {
        let currentConvId = conversationId
        let res
        try {
          res = await api.post<ChatResponse>('/chat', { message, conversation_id: currentConvId })
        } catch (apiErr: any) {
          if (apiErr.response?.status === 404 && currentConvId) {
            // Conversation was stale or reset; retry without conversation_id
            setConversationId(null)
            res = await api.post<ChatResponse>('/chat', { message, conversation_id: null })
          } else {
            throw apiErr
          }
        }

        if (res && res.data) {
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
                    isStreaming: false,
                  }
                : t
            )
          )
        }
      } catch (err: any) {
        let errorMessage = 'Unable to reach assistant. Please verify backend connection.'
        const status = err.response?.status
        const detail = err.response?.data?.detail

        if (status === 401) {
          errorMessage = 'Your login session has expired. Please log in again to continue.'
        } else if (status === 502 || status === 503 || status === 504) {
          errorMessage = detail || 'The cloud backend is currently waking up from sleep. (Free tier instances on Render take ~30-50s to wake up). Please wait a moment and try again.'
        } else if (detail) {
          errorMessage = detail
        } else if (err.message) {
          errorMessage = `Connection error: ${err.message}. If deployed on Render, please allow 30 seconds for the free service to spin up.`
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
        title="Dual-Brain AI Assistant"
        subtitle="Intelligently routes between live transactional HR tables (SQL) and verified policy documents (Hybrid Vector/FTS RAG)."
      />

      <Card className="flex-1 flex flex-col overflow-hidden shadow-sm">
        <div className="flex-1 overflow-y-auto p-3.5 sm:p-6 space-y-4 sm:space-y-6">
          {turns.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center px-3 sm:px-8">
              <div className="w-12 h-12 rounded-2xl bg-amber-500/10 flex items-center justify-center text-amber-500 mb-4">
                <Sparkles size={24} />
              </div>
              <h3 className="text-base font-display font-semibold text-ink-900">
                Enterprise HR & Knowledge Assistant
              </h3>
              <p className="text-xs text-ink-400 mt-1 max-w-md">
                Try asking personal operational queries (leaves, payslip, attendance, assets) or organizational policies.
              </p>
              <div className="mt-5 flex flex-wrap gap-2 justify-center max-w-lg">
                {SUGGESTIONS.map((s) => (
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
              <div className={`max-w-[90%] sm:max-w-[80%] ${turn.role === 'user' ? '' : 'w-full'}`}>
                {/* Message Bubble */}
                <div
                  className={`rounded-2xl px-3.5 sm:px-5 py-2.5 sm:py-3 text-xs sm:text-sm leading-relaxed whitespace-pre-wrap ${
                    turn.role === 'user'
                      ? 'bg-ink-900 text-paper-50'
                      : 'bg-paper-100 text-ink-900 border border-paper-200/80'
                  }`}
                >
                  {turn.content || (turn.isStreaming ? 'Searching & synthesizing response...' : '')}
                </div>

                {turn.role === 'assistant' && (
                  <div className="mt-2.5 space-y-2">
                    {/* Tool Calls & Dual-Brain Routing Badges */}
                    {turn.toolCalls && turn.toolCalls.length > 0 && (
                      <div className="flex flex-wrap gap-2">
                        {turn.toolCalls.map((tc, idx) => {
                          const isHrmsTool = tc.tool.startsWith('get_my_')
                          return (
                            <span
                              key={idx}
                              className={`inline-flex items-center gap-1.5 text-xs px-2.5 py-1 rounded-md font-mono font-medium ${
                                isHrmsTool
                                  ? 'bg-amber-500/10 text-amber-700 border border-amber-500/20'
                                  : 'bg-wire-500/10 text-wire-700 border border-wire-500/20'
                              }`}
                            >
                              {isHrmsTool ? <Database size={12} /> : <Cpu size={12} />}
                              <span>
                                {isHrmsTool ? 'Relational SQL Tool' : 'Hybrid Search'}: {tc.tool}
                              </span>
                            </span>
                          )
                        })}
                      </div>
                    )}

                    {/* Sources & Citations */}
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

                    {/* Feedback Buttons */}
                    {!turn.isStreaming && turn.content && (
                      <div className="flex items-center gap-2 pt-1">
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
                    )}
                  </div>
                )}
              </div>
            </div>
          ))}

          {loading && !turns.some((t) => t.isStreaming) && (
            <div className="flex justify-start">
              <div className="bg-paper-100 rounded-2xl px-5 py-3 text-xs text-ink-400 flex items-center gap-2">
                <span className="w-2 h-2 rounded-full bg-wire-500 animate-ping" />
                <span>Dual-Brain routing query...</span>
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form onSubmit={handleSubmit} className="border-t border-paper-200 p-2.5 sm:p-4 flex gap-2 bg-white">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about leaves, salary, attendance..."
            className="flex-1 rounded-lg border border-paper-200 px-3 sm:px-4 py-2 sm:py-2.5 text-xs sm:text-sm outline-none focus:border-wire-500 transition"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="rounded-lg bg-ink-900 text-paper-50 px-3.5 sm:px-5 py-2 sm:py-2.5 hover:bg-ink-800 transition disabled:opacity-50 flex items-center gap-1.5 text-xs sm:text-sm font-medium shrink-0"
          >
            <Send size={14} />
            <span className="hidden sm:inline">Send</span>
          </button>
        </form>
      </Card>
    </div>
  )
}
