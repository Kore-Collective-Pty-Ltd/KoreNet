import { useState } from 'react'

const API_BASE = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface BenhiiProcess { processId: string; name: string; status: string; progress: number; priority: string }
interface BenhiiResult {
  success: boolean; operationId: string; status: string; engineStatus: string; activeProcesses: number
  processes: BenhiiProcess[]; capabilities: Record<string, string>; timestamp: string
}

export default function BenhiiIntegration() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<BenhiiResult | null>(null)
  const [error, setError] = useState('')
  const [command, setCommand] = useState('status')

  const handleExecute = async () => {
    setLoading(true); setError('')
    try {
      const resp = await fetch(`${API_BASE}/integration/benhii/execute`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ command, parameters: {} })
      })
      setResult(await resp.json())
    } catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setLoading(false) }
  }

  const sc = (s: string) => s === 'active' || s === 'operational' || s === 'running' ? 'text-green-400' : s === 'pending' || s === 'idle' ? 'text-yellow-400' : 'text-red-400'

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Benhii Engine</h1>
        <span className="text-sm text-gray-400">Process Orchestration Engine</span>
      </div>
      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div>
          <label className="block text-sm text-gray-300 mb-1">Command</label>
          <select value={command} onChange={e => setCommand(e.target.value)} className="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white">
            <option value="status">Status</option><option value="scan">Scan</option><option value="optimize">Optimize</option><option value="deploy">Deploy</option>
          </select>
        </div>
        <button onClick={handleExecute} disabled={loading} className="bg-teal-600 hover:bg-teal-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          {loading ? 'Executing...' : 'Execute Benhii Command'}
        </button>
      </div>
      {error && <div className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}
      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Engine Status</div><div className={`text-lg font-bold ${sc(result.engineStatus)}`}>{result.engineStatus}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Active Processes</div><div className="text-lg font-bold">{result.activeProcesses}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Overall</div><div className={`text-lg font-bold ${sc(result.status)}`}>{result.status}</div></div>
          </div>
          {result.processes.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Processes</h3>
              <div className="space-y-2">{result.processes.map((p, i) => (
                <div key={i} className="bg-gray-700 rounded p-3">
                  <div className="flex justify-between items-center mb-2">
                    <div><span className="font-medium">{p.name}</span> <span className="text-sm text-gray-400">({p.processId})</span></div>
                    <div className="flex items-center space-x-3">
                      <span className="text-sm text-gray-400">{p.priority}</span>
                      <span className={`font-medium ${sc(p.status)}`}>{p.status}</span>
                    </div>
                  </div>
                  <div className="w-full bg-gray-600 rounded-full h-2"><div className="bg-teal-500 h-2 rounded-full" style={{ width: `${p.progress * 100}%` }} /></div>
                  <div className="text-right text-sm text-gray-400 mt-1">{(p.progress * 100).toFixed(0)}%</div>
                </div>
              ))}</div>
            </div>
          )}
          {Object.keys(result.capabilities).length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Capabilities</h3>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-2">{Object.entries(result.capabilities).map(([k, v]) => (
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
