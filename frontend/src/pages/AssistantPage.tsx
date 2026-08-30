import { useState, useRef, useEffect, type FormEvent } from 'react'
import { api, type ChatResponse, type Source } from '../api/client'
import { Card, PageHeader } from '../components/ui'
import { Send, FileText, ThumbsUp, ThumbsDown, Wrench } from 'lucide-react'

interface ChatTurn {
  id: string
  role: 'user' | 'assistant'
  content: string
  sources?: Source[]
  confidence?: number
  toolCalls?: ChatResponse['tool_calls']
  feedbackGiven?: 'UP' | 'DOWN'
}

const SUGGESTIONS = [
  'How many casual leave days do I get?',
  'Where is JWT validation implemented?',
  'What should I do next in my onboarding?',
  'I need VPN access',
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
    try {
      const res = await api.post<ChatResponse>('/chat', { message, conversation_id: conversationId })
      setConversationId(res.data.conversation_id)
      setTurns((prev) => [
        ...prev,
        {
          id: res.data.message_id,
          role: 'assistant',
          content: res.data.answer,
          sources: res.data.sources,
          confidence: res.data.confidence,
          toolCalls: res.data.tool_calls,
        },
      ])
    } catch {
      setTurns((prev) => [
        ...prev,
        { id: crypto.randomUUID(), role: 'assistant', content: 'Something went wrong reaching the assistant. Please try again.' },
      ])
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
    <div className="flex flex-col h-[calc(100vh-4rem)]">
      <PageHeader title="AI Assistant" subtitle="Answers are grounded in current company documents, with sources." />

      <Card className="flex-1 flex flex-col overflow-hidden">
        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {turns.length === 0 && (
            <div className="h-full flex flex-col items-center justify-center text-center px-8">
              <p className="text-sm font-medium text-ink-600">Ask about policies, engineering docs, onboarding, or the codebase.</p>
              <div className="mt-4 flex flex-wrap gap-2 justify-center max-w-md">
                {SUGGESTIONS.map((s) => (
                  <button
                    key={s}
                    onClick={() => send(s)}
                    className="text-xs px-3 py-1.5 rounded-full border border-paper-200 text-ink-600 hover:border-wire-500 hover:text-wire-600 transition"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {turns.map((turn) => (
            <div key={turn.id} className={`flex ${turn.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[75%] ${turn.role === 'user' ? '' : 'w-full'}`}>
                <div
                  className={`rounded-2xl px-4 py-2.5 text-sm whitespace-pre-wrap ${
                    turn.role === 'user' ? 'bg-ink-900 text-paper-50' : 'bg-paper-100 text-ink-900'
                  }`}
                >
                  {turn.content}
                </div>

                {turn.role === 'assistant' && (
                  <div className="mt-2 space-y-2">
                    {turn.confidence !== undefined && turn.sources && turn.sources.length > 0 && (
                      <p className={`text-xs font-mono ${confidenceTone(turn.confidence)}`}>
                        confidence: {(turn.confidence * 100).toFixed(0)}%
                      </p>
                    )}

                    {turn.sources && turn.sources.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {turn.sources.map((s, i) => (
                          <span
                            key={i}
                            title={s.snippet}
                            className="inline-flex items-center gap-1 text-xs px-2 py-1 rounded-md bg-wire-500/8 text-wire-600 cursor-help"
                          >
                            <FileText size={11} /> {s.title}
                          </span>
                        ))}
                      </div>
                    )}

                    {turn.toolCalls && turn.toolCalls.length > 0 && turn.toolCalls[0].tool !== 'search_documents' && (
                      <p className="text-xs text-ink-400 flex items-center gap-1">
                        <Wrench size={11} /> used tool: <span className="font-mono">{turn.toolCalls[0].tool}</span>
                      </p>
                    )}

                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => giveFeedback(turn.id, 'UP')}
                        className={`p-1 rounded transition ${turn.feedbackGiven === 'UP' ? 'text-signal-green' : 'text-ink-200 hover:text-ink-600'}`}
                      >
                        <ThumbsUp size={13} />
                      </button>
                      <button
                        onClick={() => giveFeedback(turn.id, 'DOWN')}
                        className={`p-1 rounded transition ${turn.feedbackGiven === 'DOWN' ? 'text-signal-red' : 'text-ink-200 hover:text-ink-600'}`}
                      >
                        <ThumbsDown size={13} />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex justify-start">
              <div className="bg-paper-100 rounded-2xl px-4 py-2.5 text-sm text-ink-400">Thinking…</div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <form onSubmit={handleSubmit} className="border-t border-paper-200 p-4 flex gap-2">
          <input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask a question…"
            className="flex-1 rounded-lg border border-paper-200 px-3.5 py-2.5 text-sm outline-none focus:border-wire-500 transition"
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="rounded-lg bg-ink-900 text-paper-50 px-4 py-2.5 hover:bg-ink-800 transition disabled:opacity-50"
          >
            <Send size={16} />
          </button>
        </form>
      </Card>
    </div>
  )
}
