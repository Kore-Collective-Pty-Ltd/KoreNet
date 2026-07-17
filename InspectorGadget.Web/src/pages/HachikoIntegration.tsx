import { useState } from 'react'

const API_BASE = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface HachikoWatcher { watcherId: string; target: string; status: string; mode: string; uptimeHours: number; alertsTriggered: number }
interface HachikoSentinel { connected: boolean; sentinelNodeId: string; syncLatencyMs: number; lastSyncStatus: string }
interface HachikoResult {
  success: boolean; operationId: string; status: string; guardianStatus: string; activeWatchers: number
  watchers: HachikoWatcher[]; sentinelIntegration: HachikoSentinel | null; loyaltyMetrics: Record<string, string>; timestamp: string
}

export default function HachikoIntegration() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<HachikoResult | null>(null)
  const [error, setError] = useState('')
  const [command, setCommand] = useState('status')
  const [loyaltyMode, setLoyaltyMode] = useState('guardian')
  const [watchTargets, setWatchTargets] = useState('')

  const handleExecute = async () => {
    setLoading(true); setError('')
    try {
      const resp = await fetch(`${API_BASE}/integration/hachiko/execute`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ command, watchTargets: watchTargets ? watchTargets.split(',').map(t => t.trim()) : [], loyaltyMode, parameters: {} })
      })
      setResult(await resp.json())
    } catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setLoading(false) }
  }

  const sc = (s: string) => s === 'active' || s === 'operational' || s === 'connected' || s === 'vigilant' ? 'text-green-400' : s === 'standby' || s === 'watching' ? 'text-yellow-400' : 'text-red-400'

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Hachiko</h1>
        <span className="text-sm text-gray-400">Guardian Watcher & Sentinel Integration</span>
      </div>
      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div className="flex items-center space-x-4">
          <div>
            <label className="block text-sm text-gray-300 mb-1">Command</label>
            <select value={command} onChange={e => setCommand(e.target.value)} className="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white">
              <option value="status">Status</option><option value="watch">Watch</option><option value="guard">Guard</option><option value="alert">Alert</option>
            </select>
          </div>
          <div>
            <label className="block text-sm text-gray-300 mb-1">Loyalty Mode</label>
            <select value={loyaltyMode} onChange={e => setLoyaltyMode(e.target.value)} className="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white">
              <option value="guardian">Guardian</option><option value="sentinel">Sentinel</option><option value="protector">Protector</option><option value="eternal">Eternal Watch</option>
            </select>
          </div>
        </div>
        <div>
          <label className="block text-sm text-gray-300 mb-1">Watch Targets (comma-separated)</label>
          <input type="text" value={watchTargets} onChange={e => setWatchTargets(e.target.value)} className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white" placeholder="Targets to watch" />
        </div>
        <button onClick={handleExecute} disabled={loading} className="bg-violet-600 hover:bg-violet-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          {loading ? 'Deploying...' : 'Deploy Hachiko'}
        </button>
      </div>
      {error && <div className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}
      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Guardian Status</div><div className={`text-lg font-bold ${sc(result.guardianStatus)}`}>{result.guardianStatus}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Active Watchers</div><div className="text-lg font-bold">{result.activeWatchers}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Sentinel</div><div className={`text-lg font-bold ${result.sentinelIntegration?.connected ? 'text-green-400' : 'text-red-400'}`}>{result.sentinelIntegration?.connected ? 'Connected' : 'Disconnected'}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Mode</div><div className="text-lg font-bold capitalize">{loyaltyMode}</div></div>
          </div>
          {result.sentinelIntegration && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Sentinel Integration</h3>
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div><div className="text-sm text-gray-400">Node ID</div><div className="font-bold">{result.sentinelIntegration.sentinelNodeId}</div></div>
                <div><div className="text-sm text-gray-400">Sync Latency</div><div className="font-bold">{result.sentinelIntegration.syncLatencyMs}ms</div></div>
                <div><div className="text-sm text-gray-400">Last Sync</div><div className={`font-bold ${sc(result.sentinelIntegration.lastSyncStatus)}`}>{result.sentinelIntegration.lastSyncStatus}</div></div>
                <div><div className="text-sm text-gray-400">Connected</div><div className={`font-bold ${result.sentinelIntegration.connected ? 'text-green-400' : 'text-red-400'}`}>{result.sentinelIntegration.connected ? 'Yes' : 'No'}</div></div>
              </div>
            </div>
          )}
          {result.watchers.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Watchers</h3>
              <div className="space-y-2">{result.watchers.map((w, i) => (
                <div key={i} className="bg-gray-700 rounded p-3 flex justify-between items-center">
                  <div><div className="font-medium">{w.watcherId}</div><div className="text-sm text-gray-400">Target: {w.target} | Mode: {w.mode}</div></div>
                  <div className="flex items-center space-x-4">
                    <span className="text-sm text-gray-400">{w.uptimeHours.toFixed(1)}h uptime</span>
                    <span className="text-sm text-gray-400">{w.alertsTriggered} alerts</span>
                    <span className={`font-medium ${sc(w.status)}`}>{w.status}</span>
                  </div>
                </div>
              ))}</div>
            </div>
          )}
          {Object.keys(result.loyaltyMetrics).length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Loyalty Metrics</h3>
              <div className="grid grid-cols-2 md:grid-cols-3 gap-2">{Object.entries(result.loyaltyMetrics).map(([k, v]) => (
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
