import { useState } from 'react'

const API_BASE = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface KingKongDomain { domainId: string; name: string; status: string; powerLevel: number; capabilities: string[] }
interface KingKongResult {
  success: boolean; operationId: string; status: string; powerStatus: string; activeDomains: number
  domains: KingKongDomain[]; systemMetrics: Record<string, string>; timestamp: string
}

export default function KingKongIntegration() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<KingKongResult | null>(null)
  const [error, setError] = useState('')
  const [command, setCommand] = useState('status')
  const [powerLevel, setPowerLevel] = useState('maximum')

  const handleExecute = async () => {
    setLoading(true); setError('')
    try {
      const resp = await fetch(`${API_BASE}/integration/king-kong/execute`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ command, domains: [], powerLevel, parameters: {} })
      })
      setResult(await resp.json())
    } catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setLoading(false) }
  }

  const sc = (s: string) => s === 'active' || s === 'operational' || s === 'maximum' ? 'text-green-400' : s === 'standby' ? 'text-yellow-400' : 'text-red-400'

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">King Kong</h1>
        <span className="text-sm text-gray-400">Domain Power Control System</span>
      </div>
      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div className="flex items-center space-x-4">
          <div>
            <label className="block text-sm text-gray-300 mb-1">Command</label>
            <select value={command} onChange={e => setCommand(e.target.value)} className="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white">
              <option value="status">Status</option><option value="amplify">Amplify</option><option value="dominate">Dominate</option><option value="unleash">Unleash</option>
            </select>
          </div>
          <div>
            <label className="block text-sm text-gray-300 mb-1">Power Level</label>
            <select value={powerLevel} onChange={e => setPowerLevel(e.target.value)} className="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white">
              <option value="standard">Standard</option><option value="high">High</option><option value="maximum">Maximum</option><option value="unlimited">Unlimited</option>
            </select>
          </div>
        </div>
        <button onClick={handleExecute} disabled={loading} className="bg-red-600 hover:bg-red-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          {loading ? 'Unleashing...' : 'Execute King Kong'}
        </button>
      </div>
      {error && <div className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}
      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Power Status</div><div className={`text-lg font-bold ${sc(result.powerStatus)}`}>{result.powerStatus}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Active Domains</div><div className="text-lg font-bold">{result.activeDomains}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Overall</div><div className={`text-lg font-bold ${sc(result.status)}`}>{result.status}</div></div>
          </div>
          {result.domains.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Domains</h3>
              <div className="space-y-2">{result.domains.map((d, i) => (
                <div key={i} className="bg-gray-700 rounded p-3">
                  <div className="flex justify-between items-center mb-2">
                    <div><span className="font-medium">{d.name}</span> <span className="text-sm text-gray-400">({d.domainId})</span></div>
                    <div className="flex items-center space-x-3">
                      <span className="text-sm text-gray-400">Power: {(d.powerLevel * 100).toFixed(0)}%</span>
                      <span className={`font-medium ${sc(d.status)}`}>{d.status}</span>
                    </div>
                  </div>
                  {d.capabilities.length > 0 && <div className="flex flex-wrap gap-1">{d.capabilities.map((c, j) => (
                    <span key={j} className="bg-red-900/30 text-red-300 px-2 py-0.5 rounded text-xs">{c}</span>
                  ))}</div>}
                </div>
              ))}</div>
            </div>
          )}
          {Object.keys(result.systemMetrics).length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">System Metrics</h3>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-2">{Object.entries(result.systemMetrics).map(([k, v]) => (
                <div key={k} className="bg-gray-700 rounded p-2 text-sm"><span className="text-gray-400">{k}:</span> <span className="font-medium">{v}</span></div>
              ))}</div>
            </div>
          )}
          <div className="text-sm text-gray-500">Operation: {result.operationId} | {result.timestamp}</div>
        </div>
      )}
    </div>
  )
}
