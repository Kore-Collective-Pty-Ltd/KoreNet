import { useState } from 'react'

const API_BASE = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface MASSStream { streamId: string; target: string; status: string; dataType: string; throughputMbps: number; startedAt: string }
interface MASSAnalytics { totalDataProcessed: number; alertsGenerated: number; patternsDetected: number; anomalyScore: number; detectedPatterns: string[] }
interface MASSResult {
  success: boolean; operationId: string; status: string; operationMode: string; activeStreams: number
  streams: MASSStream[]; analytics: MASSAnalytics | null; timestamp: string
}

export default function MASSIntegration() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<MASSResult | null>(null)
  const [error, setError] = useState('')
  const [mode, setMode] = useState('surveillance')
  const [targets, setTargets] = useState('')

  const handleCheck = async () => {
    setLoading(true); setError('')
    try {
      const resp = await fetch(`${API_BASE}/integration/mass/status`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ targets: targets ? targets.split(',').map(t => t.trim()) : [], operationMode: mode, includeAnalytics: true })
      })
      setResult(await resp.json())
    } catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setLoading(false) }
  }

  const sc = (s: string) => s === 'active' || s === 'operational' ? 'text-green-400' : s === 'pending' ? 'text-yellow-400' : 'text-red-400'

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">MASS Integration</h1>
        <span className="text-sm text-gray-400">Multi-Agent Surveillance System</span>
      </div>
      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div className="flex items-center space-x-4">
          <div>
            <label className="block text-sm text-gray-300 mb-1">Operation Mode</label>
            <select value={mode} onChange={e => setMode(e.target.value)} className="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white">
              <option value="surveillance">Surveillance</option><option value="reconnaissance">Reconnaissance</option><option value="analysis">Analysis</option><option value="intercept">Intercept</option>
            </select>
          </div>
          <div className="flex-1">
            <label className="block text-sm text-gray-300 mb-1">Targets (comma-separated)</label>
            <input type="text" value={targets} onChange={e => setTargets(e.target.value)} className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white" placeholder="Target identifiers" />
          </div>
        </div>
        <button onClick={handleCheck} disabled={loading} className="bg-orange-600 hover:bg-orange-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          {loading ? 'Executing...' : 'Execute MASS Operation'}
        </button>
      </div>
      {error && <div className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}
      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Status</div><div className={`text-lg font-bold ${sc(result.status)}`}>{result.status}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Mode</div><div className="text-lg font-bold">{result.operationMode}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Active Streams</div><div className="text-lg font-bold">{result.activeStreams}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Anomaly Score</div><div className="text-lg font-bold">{result.analytics?.anomalyScore?.toFixed(2) ?? 'N/A'}</div></div>
          </div>
          {result.streams.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Active Streams</h3>
              <div className="space-y-2">{result.streams.map((s, i) => (
                <div key={i} className="bg-gray-700 rounded p-3 flex justify-between items-center">
                  <div><div className="font-medium">{s.streamId}</div><div className="text-sm text-gray-400">{s.target} | {s.dataType}</div></div>
                  <div className="flex items-center space-x-4">
                    <span className="text-sm text-gray-400">{s.throughputMbps} Mbps</span>
                    <span className={`font-medium ${sc(s.status)}`}>{s.status}</span>
                  </div>
                </div>
              ))}</div>
            </div>
          )}
          {result.analytics && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Analytics</h3>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div><div className="text-sm text-gray-400">Data Processed</div><div className="font-bold">{result.analytics.totalDataProcessed.toLocaleString()} bytes</div></div>
                <div><div className="text-sm text-gray-400">Alerts</div><div className="font-bold">{result.analytics.alertsGenerated}</div></div>
                <div><div className="text-sm text-gray-400">Patterns</div><div className="font-bold">{result.analytics.patternsDetected}</div></div>
                <div><div className="text-sm text-gray-400">Anomaly</div><div className="font-bold">{result.analytics.anomalyScore.toFixed(3)}</div></div>
              </div>
              {result.analytics.detectedPatterns.length > 0 && (
                <div className="mt-3"><div className="text-sm text-gray-400 mb-1">Detected Patterns</div>
                  <div className="flex flex-wrap gap-2">{result.analytics.detectedPatterns.map((p, i) => (
                    <span key={i} className="bg-orange-900/50 text-orange-300 px-2 py-1 rounded text-sm">{p}</span>
                  ))}</div>
                </div>
              )}
            </div>
          )}
          <div className="text-sm text-gray-500">Operation: {result.operationId} | {result.timestamp}</div>
        </div>
      )}
    </div>
  )
}
