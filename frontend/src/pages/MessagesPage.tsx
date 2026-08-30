import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { api } from '../api/client'
import { Card, LoadingState } from '../components/ui'
import { Hash } from 'lucide-react'

interface Channel { id: string; name: string; description: string }
interface ChannelMessage { id: string; author: string; content: string; created_at: string }

export default function MessagesPage() {
  const [activeChannel, setActiveChannel] = useState<string | null>(null)

  const { data: channels, isLoading: loadingChannels } = useQuery({
    queryKey: ['channels'],
    queryFn: async () => (await api.get<Channel[]>('/messages/channels')).data,
  })

  const currentId = activeChannel || channels?.[0]?.id

  const { data: messages, isLoading: loadingMessages } = useQuery({
    queryKey: ['channel-messages', currentId],
    queryFn: async () => (await api.get<ChannelMessage[]>(`/messages/channels/${currentId}`)).data,
    enabled: !!currentId,
  })

  return (
    <div className="flex gap-6 h-[calc(100vh-8rem)]">
      <div className="w-48 shrink-0">
        <p className="text-xs font-medium text-ink-400 mb-2 px-1">Channels</p>
        {loadingChannels ? <LoadingState /> : (
          <div className="space-y-0.5">
            {channels?.map((c) => (
              <button
                key={c.id}
                onClick={() => setActiveChannel(c.id)}
                className={`w-full flex items-center gap-1.5 text-left px-2.5 py-1.5 rounded-md text-sm transition ${
                  currentId === c.id ? 'bg-ink-900 text-paper-50' : 'text-ink-600 hover:bg-paper-100'
                }`}
              >
                <Hash size={13} /> {c.name}
              </button>
            ))}
          </div>
        )}
      </div>

      <Card className="flex-1 overflow-y-auto p-6">
        {loadingMessages ? <LoadingState /> : (
          <div className="space-y-4">
            {messages?.map((m) => (
              <div key={m.id}>
                <div className="flex items-baseline gap-2">
                  <span className="text-sm font-medium text-ink-900">{m.author}</span>
                  <span className="text-xs text-ink-400">{new Date(m.created_at).toLocaleString()}</span>
                </div>
                <p className="text-sm text-ink-600 mt-0.5">{m.content}</p>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  )
}
