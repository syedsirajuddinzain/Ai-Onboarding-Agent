import { useEffect, useState, type FormEvent } from 'react'
import { api, type BrainStatusResponse } from '../../api/client'
import { Badge, Card, LoadingState, PageHeader } from '../../components/ui'
import { Brain, CheckCircle2, KeyRound, Play, RefreshCw, Save, XCircle } from 'lucide-react'

const PROVIDER_OPTIONS = [
  { id: 'auto', label: 'Auto Ladder (Gemini -> Groq -> xAI Grok -> OpenAI -> Custom)' },
  { id: 'gemini', label: 'Google Gemini REST (Primary)' },
  { id: 'groq', label: 'Groq Cloud (Primary)' },
  { id: 'xai', label: 'xAI Grok (Primary)' },
  { id: 'openai', label: 'OpenAI (Primary)' },
  { id: 'openrouter', label: 'OpenRouter (Primary)' },
  { id: 'deepseek', label: 'DeepSeek (Primary)' },
  { id: 'custom', label: 'Custom OpenAI-Compatible Endpoint' },
  { id: 'ollama', label: 'Local Ollama' },
]

export default function AiBrainPage() {
  const [status, setStatus] = useState<BrainStatusResponse | null>(null)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [notice, setNotice] = useState<{ ok: boolean; text: string } | null>(null)
  const [probeResults, setProbeResults] = useState<Record<string, { ok: boolean; message: string }>>({})
  const [probing, setProbing] = useState<string | null>(null)

  const [primaryProvider, setPrimaryProvider] = useState('auto')
  const [geminiKey, setGeminiKey] = useState('')
  const [geminiModel, setGeminiModel] = useState('gemini-3.1-flash-lite')
  const [groqKey, setGroqKey] = useState('')
  const [groqModel, setGroqModel] = useState('llama-3.3-70b-versatile')
  const [xaiKey, setXaiKey] = useState('')
  const [xaiModel, setXaiModel] = useState('grok-3-mini')
  const [openaiKey, setOpenaiKey] = useState('')
  const [openaiModel, setOpenaiModel] = useState('gpt-4o-mini')
  const [openrouterKey, setOpenrouterKey] = useState('')
  const [openrouterModel, setOpenrouterModel] = useState('meta-llama/llama-3.3-70b-instruct:free')
  const [customBaseUrl, setCustomBaseUrl] = useState('')
  const [customKey, setCustomKey] = useState('')
  const [customModel, setCustomModel] = useState('')
  const [enableOllama, setEnableOllama] = useState(false)
  const [systemInstructions, setSystemInstructions] = useState('')

  async function loadStatus() {
    setLoading(true)
    try {
      const res = await api.get<BrainStatusResponse>('/brain/status')
      const d = res.data
      setStatus(d)
      setPrimaryProvider(d.primary_provider || 'auto')
      setGeminiKey(d.providers.gemini?.masked_key || '')
      setGeminiModel(d.providers.gemini?.model || 'gemini-3.1-flash-lite')
      setGroqKey(d.providers.groq?.masked_key || '')
      setGroqModel(d.providers.groq?.model || 'llama-3.3-70b-versatile')
      setXaiKey(d.providers.xai?.masked_key || '')
      setXaiModel(d.providers.xai?.model || 'grok-3-mini')
      setOpenaiKey(d.providers.openai?.masked_key || '')
      setOpenaiModel(d.providers.openai?.model || 'gpt-4o-mini')
      setOpenrouterKey(d.providers.openrouter?.masked_key || '')
      setOpenrouterModel(d.providers.openrouter?.model || 'meta-llama/llama-3.3-70b-instruct:free')
      setCustomBaseUrl(d.providers.custom?.base_url || '')
      setCustomKey(d.providers.custom?.masked_key || '')
      setCustomModel(d.providers.custom?.model || '')
      setEnableOllama(Boolean(d.providers.ollama?.configured))
      setSystemInstructions(d.system_instructions || '')
    } catch {
      setNotice({ ok: false, text: 'Failed to load AI Brain configuration.' })
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadStatus()
  }, [])

  async function handleSave(e: FormEvent) {
    e.preventDefault()
    setSaving(true)
    setNotice(null)
    try {
      const res = await api.put<BrainStatusResponse>('/brain/config', {
        primary_provider: primaryProvider,
        gemini_api_key: geminiKey,
        gemini_model: geminiModel,
        groq_api_key: groqKey,
        groq_model: groqModel,
        xai_api_key: xaiKey,
        xai_model: xaiModel,
        openai_api_key: openaiKey,
        openai_model: openaiModel,
        openrouter_api_key: openrouterKey,
        openrouter_model: openrouterModel,
        custom_base_url: customBaseUrl,
        custom_api_key: customKey,
        custom_model: customModel,
        enable_local_ollama: enableOllama,
        system_instructions: systemInstructions,
      })
      setStatus(res.data)
      setNotice({ ok: true, text: 'Ultron Brain configuration saved and cooldowns reset.' })
    } catch (err: any) {
      setNotice({ ok: false, text: err.response?.data?.detail || 'Failed to save configuration.' })
    } finally {
      setSaving(false)
    }
  }

  async function runProbe(provider: string, keyVal?: string, modelVal?: string, baseUrlVal?: string) {
    setProbing(provider)
    try {
      const res = await api.post<{ ok: boolean; message: string }>('/brain/probe', {
        provider,
        api_key: keyVal,
        model: modelVal,
        base_url: baseUrlVal,
      })
      setProbeResults((prev) => ({ ...prev, [provider]: { ok: res.data.ok, message: res.data.message } }))
    } catch (err: any) {
      setProbeResults((prev) => ({
        ...prev,
        [provider]: { ok: false, message: err.response?.data?.detail || 'Probe request failed' },
      }))
    } finally {
      setProbing(null)
    }
  }

  async function handleResetCooldowns() {
    try {
      const res = await api.post<BrainStatusResponse>('/brain/reset-cooldowns')
      setStatus(res.data)
      setNotice({ ok: true, text: 'All model cooldowns cleared.' })
    } catch {
      /* ignore */
    }
  }

  if (loading) return <LoadingState label="Loading Ultron Brain configuration..." />

  return (
    <div className="space-y-6">
      <PageHeader
        title="Ultron AI Brain Setup"
        subtitle="Configure multi-provider LLM API keys, failover ladder priority, live connectivity probes, and autonomous rules."
        action={
          <button
            onClick={handleResetCooldowns}
            className="inline-flex items-center gap-1.5 text-xs px-3 py-2 rounded-lg border border-paper-200 bg-white hover:border-wire-500 transition text-ink-700"
          >
            <RefreshCw size={14} />
            Reset Cooldowns
          </button>
        }
      />

      {notice && (
        <div
          className={`px-4 py-3 rounded-lg text-sm flex items-center gap-2 border ${
            notice.ok
              ? 'bg-signal-green/10 text-signal-green border-signal-green/20'
              : 'bg-signal-red/10 text-signal-red border-signal-red/20'
          }`}
        >
          {notice.ok ? <CheckCircle2 size={16} /> : <XCircle size={16} />}
          <span>{notice.text}</span>
        </div>
      )}

      <form onSubmit={handleSave} className="space-y-6">
        <Card className="p-5 space-y-4">
          <div className="flex items-center gap-2 text-ink-900 font-display font-semibold text-base">
            <Brain size={18} className="text-amber-600" />
            <span>Primary Ladder Strategy</span>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-medium text-ink-600 mb-1">Lead Provider</label>
              <select
                value={primaryProvider}
                onChange={(e) => setPrimaryProvider(e.target.value)}
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm bg-white outline-none focus:border-wire-500"
              >
                {PROVIDER_OPTIONS.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>

            <div className="flex items-end pb-2">
              <label className="inline-flex items-center gap-2 text-sm text-ink-700 cursor-pointer">
                <input
                  type="checkbox"
                  checked={enableOllama}
                  onChange={(e) => setEnableOllama(e.target.checked)}
                  className="rounded border-paper-300"
                />
                <span>Include Local Ollama (127.0.0.1:11434) in failover ladder</span>
              </label>
            </div>
          </div>

          <div>
            <label className="block text-xs font-medium text-ink-600 mb-1">
              Custom Organization Brain Rules (Optional)
            </label>
            <textarea
              rows={2}
              value={systemInstructions}
              onChange={(e) => setSystemInstructions(e.target.value)}
              placeholder="e.g. Always encourage employees to attach doctor notes for sick leaves over 2 days."
              className="w-full rounded-lg border border-paper-200 px-3 py-2 text-sm outline-none focus:border-wire-500"
            />
          </div>
        </Card>

        <Card className="p-5 space-y-5">
          <div className="flex items-center gap-2 text-ink-900 font-display font-semibold text-base">
            <KeyRound size={18} className="text-wire-600" />
            <span>API Keys & Failover Providers</span>
          </div>

          {/* Gemini */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end border-b border-paper-200 pb-4">
            <div className="md:col-span-5">
              <label className="block text-xs font-medium text-ink-700 mb-1">
                Google Gemini API Key (comma-separate multiple keys for backup!)
              </label>
              <input
                type="text"
                value={geminiKey}
                onChange={(e) => setGeminiKey(e.target.value)}
                placeholder="AIzaSy..."
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>
            <div className="md:col-span-4">
              <label className="block text-xs font-medium text-ink-700 mb-1">Gemini Lead Model</label>
              <input
                type="text"
                value={geminiModel}
                onChange={(e) => setGeminiModel(e.target.value)}
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>
            <div className="md:col-span-3 flex flex-col gap-1">
              <button
                type="button"
                disabled={probing === 'gemini'}
                onClick={() => runProbe('gemini', geminiKey, geminiModel)}
                className="inline-flex items-center justify-center gap-1.5 text-xs px-3 py-2 rounded-lg border border-paper-200 hover:border-wire-500 transition bg-paper-50"
              >
                <Play size={12} />
                {probing === 'gemini' ? 'Testing...' : 'Test Gemini'}
              </button>
              {probeResults.gemini && (
                <span className={`text-[11px] ${probeResults.gemini.ok ? 'text-signal-green' : 'text-signal-red'}`}>
                  {probeResults.gemini.message}
                </span>
              )}
            </div>
          </div>

          {/* Groq */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end border-b border-paper-200 pb-4">
            <div className="md:col-span-5">
              <label className="block text-xs font-medium text-ink-700 mb-1">
                Groq Cloud API Key (Fast Free-Tier Failover)
              </label>
              <input
                type="text"
                value={groqKey}
                onChange={(e) => setGroqKey(e.target.value)}
                placeholder="gsk_..."
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>
            <div className="md:col-span-4">
              <label className="block text-xs font-medium text-ink-700 mb-1">Groq Model</label>
              <input
                type="text"
                value={groqModel}
                onChange={(e) => setGroqModel(e.target.value)}
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>
            <div className="md:col-span-3 flex flex-col gap-1">
              <button
                type="button"
                disabled={probing === 'groq'}
                onClick={() => runProbe('groq', groqKey, groqModel)}
                className="inline-flex items-center justify-center gap-1.5 text-xs px-3 py-2 rounded-lg border border-paper-200 hover:border-wire-500 transition bg-paper-50"
              >
                <Play size={12} />
                {probing === 'groq' ? 'Testing...' : 'Test Groq'}
              </button>
              {probeResults.groq && (
                <span className={`text-[11px] ${probeResults.groq.ok ? 'text-signal-green' : 'text-signal-red'}`}>
                  {probeResults.groq.message}
                </span>
              )}
            </div>
          </div>

          {/* xAI Grok */}
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-end border-b border-paper-200 pb-4">
            <div className="md:col-span-5">
              <label className="block text-xs font-medium text-ink-700 mb-1">
                xAI (Grok) API Key
              </label>
              <input
                type="text"
                value={xaiKey}
                onChange={(e) => setXaiKey(e.target.value)}
                placeholder="xai-..."
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>
            <div className="md:col-span-4">
              <label className="block text-xs font-medium text-ink-700 mb-1">Grok Model</label>
              <input
                type="text"
                value={xaiModel}
                onChange={(e) => setXaiModel(e.target.value)}
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>
            <div className="md:col-span-3 flex flex-col gap-1">
              <button
                type="button"
                disabled={probing === 'xai'}
                onClick={() => runProbe('xai', xaiKey, xaiModel)}
                className="inline-flex items-center justify-center gap-1.5 text-xs px-3 py-2 rounded-lg border border-paper-200 hover:border-wire-500 transition bg-paper-50"
              >
                <Play size={12} />
                {probing === 'xai' ? 'Testing...' : 'Test Grok'}
              </button>
              {probeResults.xai && (
                <span className={`text-[11px] ${probeResults.xai.ok ? 'text-signal-green' : 'text-signal-red'}`}>
                  {probeResults.xai.message}
                </span>
              )}
            </div>
          </div>

          {/* OpenAI & OpenRouter */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 border-b border-paper-200 pb-4">
            <div className="space-y-2">
              <label className="block text-xs font-medium text-ink-700">OpenAI Key & Model</label>
              <input
                type="text"
                value={openaiKey}
                onChange={(e) => setOpenaiKey(e.target.value)}
                placeholder="sk-..."
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
              <input
                type="text"
                value={openaiModel}
                onChange={(e) => setOpenaiModel(e.target.value)}
                className="w-full rounded-lg border border-paper-200 px-3 py-1.5 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>

            <div className="space-y-2">
              <label className="block text-xs font-medium text-ink-700">OpenRouter Key & Model</label>
              <input
                type="text"
                value={openrouterKey}
                onChange={(e) => setOpenrouterKey(e.target.value)}
                placeholder="sk-or-..."
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
              <input
                type="text"
                value={openrouterModel}
                onChange={(e) => setOpenrouterModel(e.target.value)}
                className="w-full rounded-lg border border-paper-200 px-3 py-1.5 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>
          </div>

          {/* Custom */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
            <div>
              <label className="block text-xs font-medium text-ink-700 mb-1">Custom OpenAI Base URL</label>
              <input
                type="text"
                value={customBaseUrl}
                onChange={(e) => setCustomBaseUrl(e.target.value)}
                placeholder="http://127.0.0.1:1234/v1"
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-ink-700 mb-1">Custom API Key</label>
              <input
                type="text"
                value={customKey}
                onChange={(e) => setCustomKey(e.target.value)}
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-ink-700 mb-1">Custom Model Name</label>
              <input
                type="text"
                value={customModel}
                onChange={(e) => setCustomModel(e.target.value)}
                className="w-full rounded-lg border border-paper-200 px-3 py-2 text-xs font-mono outline-none focus:border-wire-500"
              />
            </div>
          </div>

          <div className="pt-2 flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 rounded-lg bg-ink-900 text-paper-50 px-5 py-2.5 text-sm font-medium hover:bg-ink-800 transition disabled:opacity-50"
            >
              <Save size={15} />
              {saving ? 'Saving...' : 'Save Brain Settings'}
            </button>
          </div>
        </Card>
      </form>

      {/* Active Failover Ladder Status */}
      <Card className="p-5">
        <h3 className="font-display font-semibold text-base text-ink-900 mb-3">
          Active Model Failover Ladder ({status?.rungs.length || 0} Rungs)
        </h3>
        {status && status.rungs.length === 0 ? (
          <p className="text-xs text-ink-500">
            No API keys configured yet. Add a Gemini, Groq, or xAI Grok key above (or in Render Environment Variables) to activate the autonomous LLM Brain.
          </p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-paper-200 text-ink-400">
                  <th className="py-2 pr-4 font-medium">#</th>
                  <th className="py-2 pr-4 font-medium">Provider</th>
                  <th className="py-2 pr-4 font-medium">Model</th>
                  <th className="py-2 pr-4 font-medium">State</th>
                </tr>
              </thead>
              <tbody>
                {status?.rungs.map((r, i) => (
                  <tr key={r.rung_id} className="border-b border-paper-100 last:border-0">
                    <td className="py-2 pr-4 text-ink-400 font-mono">{i + 1}</td>
                    <td className="py-2 pr-4 font-medium uppercase">{r.provider}</td>
                    <td className="py-2 pr-4 font-mono">{r.model}</td>
                    <td className="py-2 pr-4">
                      <Badge tone={r.status === 'ready' ? 'green' : r.status === 'cooldown' ? 'amber' : 'red'}>
                        {r.status === 'ready'
                          ? 'READY'
                          : `${r.status.toUpperCase()} (${r.cooldown_seconds_left}s)`}
                      </Badge>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>
    </div>
  )
}
