import { useState } from 'react'

const API_BASE = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface FleetUnit { unitId: string; name: string; status: string; assignment: string; readinessScore: number }
interface AdmiralTogoResult {
  success: boolean; operationId: string; status: string; missionStatus: string
  fleet: FleetUnit[]; strategyAnalysis: string; intelligenceReport: Record<string, string>; timestamp: string
}

export default function AdmiralTogoIntegration() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<AdmiralTogoResult | null>(null)
  const [error, setError] = useState('')
  const [mission, setMission] = useState('')
  const [strategy, setStrategy] = useState('standard')

  const handleExecute = async () => {
    setLoading(true); setError('')
    try {
      const resp = await fetch(`${API_BASE}/integration/admiral-togo/execute`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ mission, fleetUnits: [], strategy, parameters: {} })
      })
      setResult(await resp.json())
    } catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setLoading(false) }
  }

  const sc = (s: string) => s === 'active' || s === 'operational' || s === 'ready' ? 'text-green-400' : s === 'standby' ? 'text-yellow-400' : 'text-red-400'

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Admiral Togo</h1>
        <span className="text-sm text-gray-400">Fleet Command & Strategy</span>
      </div>
      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div>
          <label className="block text-sm text-gray-300 mb-1">Mission</label>
          <input type="text" value={mission} onChange={e => setMission(e.target.value)} className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white" placeholder="Mission objective" />
        </div>
        <div>
          <label className="block text-sm text-gray-300 mb-1">Strategy</label>
          <select value={strategy} onChange={e => setStrategy(e.target.value)} className="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white">
            <option value="standard">Standard</option><option value="offensive">Offensive</option><option value="defensive">Defensive</option><option value="stealth">Stealth</option><option value="overwhelming">Overwhelming Force</option>
          </select>
        </div>
        <button onClick={handleExecute} disabled={loading} className="bg-blue-600 hover:bg-blue-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          {loading ? 'Deploying...' : 'Deploy Fleet'}
        </button>
      </div>
      {error && <div className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}
      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Mission Status</div><div className={`text-lg font-bold ${sc(result.missionStatus)}`}>{result.missionStatus}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Fleet Size</div><div className="text-lg font-bold">{result.fleet.length}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Strategy</div><div className="text-lg font-bold capitalize">{strategy}</div></div>
          </div>
          {result.strategyAnalysis && <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-2">Strategy Analysis</h3><p className="text-gray-300">{result.strategyAnalysis}</p></div>}
          {result.fleet.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Fleet Units</h3>
              <div className="space-y-2">{result.fleet.map((u, i) => (
                <div key={i} className="bg-gray-700 rounded p-3 flex justify-between items-center">
                  <div><div className="font-medium">{u.name}</div><div className="text-sm text-gray-400">{u.unitId} | {u.assignment}</div></div>
                  <div className="flex items-center space-x-4">
                    <span className="text-sm text-gray-400">Readiness: {(u.readinessScore * 100).toFixed(0)}%</span>
                    <span className={`font-medium ${sc(u.status)}`}>{u.status}</span>
                  </div>
                </div>
              ))}</div>
            </div>
          )}
          {Object.keys(result.intelligenceReport).length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Intelligence Report</h3>
              <div className="space-y-1">{Object.entries(result.intelligenceReport).map(([k, v]) => (
                <div key={k} className="text-sm"><span className="text-gray-400">{k}:</span> <span>{v}</span></div>
              ))}</div>
            </div>
          )}
          <div className="text-sm text-gray-500">Operation: {result.operationId} | {result.timestamp}</div>
        </div>
      )}
    </div>
  )
}
