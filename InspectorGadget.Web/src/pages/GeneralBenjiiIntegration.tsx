import { useState } from 'react'

const API_BASE = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface Division { divisionId: string; name: string; status: string; commander: string; readinessScore: number; personnelCount: number; activeOperations: string[] }
interface GeneralBenjiiResult {
  success: boolean; operationId: string; status: string; commandStatus: string
  divisions: Division[]; strategicAssessment: string; commandReport: Record<string, string>; overallReadiness: number; timestamp: string
}

export default function GeneralBenjiiIntegration() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<GeneralBenjiiResult | null>(null)
  const [error, setError] = useState('')
  const [directive, setDirective] = useState('')
  const [commandLevel, setCommandLevel] = useState('strategic')

  const handleExecute = async () => {
    setLoading(true); setError('')
    try {
      const resp = await fetch(`${API_BASE}/integration/general-benjii/execute`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ directive, divisions: [], commandLevel, parameters: {} })
      })
      setResult(await resp.json())
    } catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setLoading(false) }
  }

  const sc = (s: string) => s === 'active' || s === 'operational' || s === 'ready' ? 'text-green-400' : s === 'standby' || s === 'mobilizing' ? 'text-yellow-400' : 'text-red-400'

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">General Benjii</h1>
        <span className="text-sm text-gray-400">Strategic Command & Division Control</span>
      </div>
      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div>
          <label className="block text-sm text-gray-300 mb-1">Directive</label>
          <input type="text" value={directive} onChange={e => setDirective(e.target.value)} className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white" placeholder="Strategic directive" />
        </div>
        <div>
          <label className="block text-sm text-gray-300 mb-1">Command Level</label>
          <select value={commandLevel} onChange={e => setCommandLevel(e.target.value)} className="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white">
            <option value="tactical">Tactical</option><option value="operational">Operational</option><option value="strategic">Strategic</option><option value="supreme">Supreme</option>
          </select>
        </div>
        <button onClick={handleExecute} disabled={loading} className="bg-amber-600 hover:bg-amber-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          {loading ? 'Issuing...' : 'Issue Directive'}
        </button>
      </div>
      {error && <div className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}
      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Command Status</div><div className={`text-lg font-bold ${sc(result.commandStatus)}`}>{result.commandStatus}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Divisions</div><div className="text-lg font-bold">{result.divisions.length}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Overall Readiness</div><div className="text-lg font-bold">{(result.overallReadiness * 100).toFixed(0)}%</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Level</div><div className="text-lg font-bold capitalize">{commandLevel}</div></div>
          </div>
          {result.strategicAssessment && <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-2">Strategic Assessment</h3><p className="text-gray-300">{result.strategicAssessment}</p></div>}
          {result.divisions.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Divisions</h3>
              <div className="space-y-2">{result.divisions.map((d, i) => (
                <div key={i} className="bg-gray-700 rounded p-3">
                  <div className="flex justify-between items-center mb-2">
                    <div><span className="font-medium">{d.name}</span> <span className="text-sm text-gray-400">({d.divisionId}) | Cmd: {d.commander}</span></div>
                    <div className="flex items-center space-x-3">
                      <span className="text-sm text-gray-400">{d.personnelCount} personnel</span>
                      <span className="text-sm text-gray-400">Ready: {(d.readinessScore * 100).toFixed(0)}%</span>
                      <span className={`font-medium ${sc(d.status)}`}>{d.status}</span>
                    </div>
                  </div>
                  {d.activeOperations.length > 0 && <div className="flex flex-wrap gap-1">{d.activeOperations.map((op, j) => (
                    <span key={j} className="bg-amber-900/30 text-amber-300 px-2 py-0.5 rounded text-xs">{op}</span>
                  ))}</div>}
                </div>
              ))}</div>
            </div>
          )}
          {Object.keys(result.commandReport).length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Command Report</h3>
              <div className="space-y-1">{Object.entries(result.commandReport).map(([k, v]) => (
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
