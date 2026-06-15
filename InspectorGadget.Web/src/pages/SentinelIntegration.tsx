import { useState } from 'react'

const API_BASE = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface SentinelModuleHealth {
  moduleName: string
  status: string
  latency: number
  version: string
}

interface SentinelAIMetrics {
  activeModels: number
  inferenceLatencyMs: number
  totalRequests: number
  successRate: number
  availableModels: string[]
}

interface SentinelResult {
  success: boolean
  operationId: string
  status: string
  koreAIStatus: string
  modelRouterStatus: string
  soraStatus: string
  dalleStatus: string
  moduleHealth: SentinelModuleHealth[]
  aiMetrics: SentinelAIMetrics | null
  timestamp: string
}

export default function SentinelIntegration() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<SentinelResult | null>(null)
  const [error, setError] = useState('')
  const [modules, setModules] = useState('')
  const [includeAI, setIncludeAI] = useState(true)

  const handleCheck = async () => {
    setLoading(true)
    setError('')
    try {
      const resp = await fetch(`${API_BASE}/integration/sentinel/status`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          modules: modules ? modules.split(',').map(m => m.trim()) : [],
          includeAIMetrics: includeAI,
          includeModelRouter: true
        })
      })
      const data = await resp.json()
      setResult(data)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Request failed')
    } finally {
      setLoading(false)
    }
  }

  const statusColor = (s: string) => {
    if (s === 'operational' || s === 'active' || s === 'healthy') return 'text-green-400'
    if (s === 'degraded' || s === 'warning') return 'text-yellow-400'
    return 'text-red-400'
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Sentinel Integration</h1>
        <span className="text-sm text-gray-400">KoreAI / Model Router / Sora / DALL-E</span>
      </div>

      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-1">Modules (comma-separated)</label>
          <input type="text" value={modules} onChange={e => setModules(e.target.value)}
            className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white"
            placeholder="e.g. fabric, gateway, vaults" />
        </div>
        <div className="flex items-center space-x-4">
          <label className="flex items-center space-x-2">
            <input type="checkbox" checked={includeAI} onChange={e => setIncludeAI(e.target.checked)} className="rounded" />
            <span className="text-sm text-gray-300">Include AI Metrics</span>
          </label>
        </div>
        <button onClick={handleCheck} disabled={loading}
          className="bg-purple-600 hover:bg-purple-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          {loading ? 'Checking...' : 'Check Sentinel Status'}
        </button>
      </div>

      {error && <div className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}

      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="text-sm text-gray-400">KoreAI</div>
              <div className={`text-lg font-bold ${statusColor(result.koreAIStatus)}`}>{result.koreAIStatus}</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="text-sm text-gray-400">Model Router</div>
              <div className={`text-lg font-bold ${statusColor(result.modelRouterStatus)}`}>{result.modelRouterStatus}</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="text-sm text-gray-400">Sora</div>
              <div className={`text-lg font-bold ${statusColor(result.soraStatus)}`}>{result.soraStatus}</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="text-sm text-gray-400">DALL-E</div>
              <div className={`text-lg font-bold ${statusColor(result.dalleStatus)}`}>{result.dalleStatus}</div>
            </div>
          </div>

          {result.moduleHealth.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4">
              <h3 className="text-lg font-semibold mb-3">Module Health</h3>
              <div className="space-y-2">
                {result.moduleHealth.map((m, i) => (
                  <div key={i} className="flex items-center justify-between bg-gray-700 rounded p-3">
                    <span className="font-medium">{m.moduleName}</span>
                    <div className="flex items-center space-x-4">
                      <span className="text-sm text-gray-400">{m.latency > 0 ? `${m.latency}ms` : 'N/A'}</span>
                      <span className="text-sm text-gray-400">v{m.version}</span>
                      <span className={`font-medium ${statusColor(m.status)}`}>{m.status}</span>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {result.aiMetrics && (
            <div className="bg-gray-800 rounded-lg p-4">
              <h3 className="text-lg font-semibold mb-3">AI Metrics</h3>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div><div className="text-sm text-gray-400">Active Models</div><div className="text-xl font-bold">{result.aiMetrics.activeModels}</div></div>
                <div><div className="text-sm text-gray-400">Inference Latency</div><div className="text-xl font-bold">{result.aiMetrics.inferenceLatencyMs}ms</div></div>
                <div><div className="text-sm text-gray-400">Total Requests</div><div className="text-xl font-bold">{result.aiMetrics.totalRequests.toLocaleString()}</div></div>
                <div><div className="text-sm text-gray-400">Success Rate</div><div className="text-xl font-bold">{(result.aiMetrics.successRate * 100).toFixed(1)}%</div></div>
              </div>
            </div>
          )}

          <div className="text-sm text-gray-500">Operation: {result.operationId} | {result.timestamp}</div>
        </div>
      )}
    </div>
  )
}
