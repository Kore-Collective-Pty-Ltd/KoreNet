import { useState } from 'react'

const API_BASE = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface TacticalUnit { unitId: string; callsign: string; status: string; position: string; effectivenessScore: number }
interface CaptainBentonResult {
  success: boolean; operationId: string; status: string; operationalStatus: string
  units: TacticalUnit[]; reconReport: string; fieldIntelligence: Record<string, string>; timestamp: string
}

export default function CaptainBentonIntegration() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<CaptainBentonResult | null>(null)
  const [error, setError] = useState('')
  const [operation, setOperation] = useState('')
  const [tacticalMode, setTacticalMode] = useState('recon')

  const handleExecute = async () => {
    setLoading(true); setError('')
    try {
      const resp = await fetch(`${API_BASE}/integration/captain-benton/execute`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ operation, targets: [], tacticalMode, parameters: {} })
      })
      setResult(await resp.json())
    } catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setLoading(false) }
  }

  const sc = (s: string) => s === 'active' || s === 'operational' || s === 'deployed' ? 'text-green-400' : s === 'standby' ? 'text-yellow-400' : 'text-red-400'

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Captain Benton</h1>
        <span className="text-sm text-gray-400">Tactical Operations & Recon</span>
      </div>
      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div>
          <label className="block text-sm text-gray-300 mb-1">Operation</label>
          <input type="text" value={operation} onChange={e => setOperation(e.target.value)} className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white" placeholder="Operation name" />
        </div>
        <div>
          <label className="block text-sm text-gray-300 mb-1">Tactical Mode</label>
          <select value={tacticalMode} onChange={e => setTacticalMode(e.target.value)} className="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white">
            <option value="recon">Recon</option><option value="assault">Assault</option><option value="support">Support</option><option value="extraction">Extraction</option><option value="covert">Covert</option>
          </select>
        </div>
        <button onClick={handleExecute} disabled={loading} className="bg-emerald-600 hover:bg-emerald-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          {loading ? 'Deploying...' : 'Deploy Tactical Units'}
        </button>
      </div>
      {error && <div className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}
      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Op Status</div><div className={`text-lg font-bold ${sc(result.operationalStatus)}`}>{result.operationalStatus}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Units</div><div className="text-lg font-bold">{result.units.length}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Mode</div><div className="text-lg font-bold capitalize">{tacticalMode}</div></div>
          </div>
          {result.reconReport && <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-2">Recon Report</h3><p className="text-gray-300">{result.reconReport}</p></div>}
          {result.units.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Tactical Units</h3>
              <div className="space-y-2">{result.units.map((u, i) => (
                <div key={i} className="bg-gray-700 rounded p-3 flex justify-between items-center">
                  <div><div className="font-medium">{u.callsign}</div><div className="text-sm text-gray-400">{u.unitId} | Pos: {u.position}</div></div>
                  <div className="flex items-center space-x-4">
                    <span className="text-sm text-gray-400">Eff: {(u.effectivenessScore * 100).toFixed(0)}%</span>
                    <span className={`font-medium ${sc(u.status)}`}>{u.status}</span>
                  </div>
                </div>
              ))}</div>
            </div>
          )}
          {Object.keys(result.fieldIntelligence).length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Field Intelligence</h3>
              <div className="space-y-1">{Object.entries(result.fieldIntelligence).map(([k, v]) => (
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
