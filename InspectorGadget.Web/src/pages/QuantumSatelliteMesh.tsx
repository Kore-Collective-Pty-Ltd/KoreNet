import { useState } from 'react'

const API_BASE = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface SatelliteNode {
  satelliteId: string; orbit: string; status: string; altitude: number; latencyMs: number; coverageRegions: string[]; quantumKeyStatus: string
}
interface QuantumChannelStatus {
  activeChannels: number; qkdProtocol: string; keyRate: number; qber: number; entanglementStatus: string
}
interface QSMResult {
  success: boolean; operationId: string; meshStatus: string; activeSatellites: number; totalSatellites: number
  satellites: SatelliteNode[]; quantumChannels: QuantumChannelStatus | null; encryptionStatus: string; timestamp: string
}

export default function QuantumSatelliteMesh() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<QSMResult | null>(null)
  const [error, setError] = useState('')
  const [encMode, setEncMode] = useState('QKD')
  const [includeChannels, setIncludeChannels] = useState(true)

  const handleCheck = async () => {
    setLoading(true); setError('')
    try {
      const resp = await fetch(`${API_BASE}/integration/quantum-satellite-mesh/status`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ satelliteIds: [], includeOrbitalData: true, includeQuantumChannels: includeChannels, encryptionMode: encMode })
      })
      setResult(await resp.json())
    } catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setLoading(false) }
  }

  const sc = (s: string) => s === 'active' || s === 'operational' ? 'text-green-400' : s === 'degraded' ? 'text-yellow-400' : 'text-red-400'

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">Quantum Satellite Mesh</h1>
        <span className="text-sm text-gray-400">Post-Quantum Encrypted Satellite Network</span>
      </div>
      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div className="flex items-center space-x-4">
          <div>
            <label className="block text-sm text-gray-300 mb-1">Encryption Mode</label>
            <select value={encMode} onChange={e => setEncMode(e.target.value)} className="bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white">
              <option value="QKD">QKD</option><option value="BB84">BB84</option><option value="E91">E91</option><option value="CRYSTALS-Kyber">CRYSTALS-Kyber</option>
            </select>
          </div>
          <label className="flex items-center space-x-2 mt-5">
            <input type="checkbox" checked={includeChannels} onChange={e => setIncludeChannels(e.target.checked)} className="rounded" />
            <span className="text-sm text-gray-300">Quantum Channels</span>
          </label>
        </div>
        <button onClick={handleCheck} disabled={loading} className="bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          {loading ? 'Scanning...' : 'Scan Satellite Mesh'}
        </button>
      </div>
      {error && <div className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}
      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Mesh Status</div><div className={`text-lg font-bold ${sc(result.meshStatus)}`}>{result.meshStatus}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Satellites</div><div className="text-lg font-bold">{result.activeSatellites} / {result.totalSatellites}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Encryption</div><div className={`text-lg font-bold ${sc(result.encryptionStatus)}`}>{result.encryptionStatus}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">QKD Channels</div><div className="text-lg font-bold">{result.quantumChannels?.activeChannels ?? 'N/A'}</div></div>
          </div>
          {result.satellites.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Satellites</h3>
              <div className="space-y-2">{result.satellites.map((s, i) => (
                <div key={i} className="bg-gray-700 rounded p-3 flex justify-between items-center">
                  <div><div className="font-medium">{s.satelliteId}</div><div className="text-sm text-gray-400">{s.orbit} | Alt: {s.altitude}km | {s.coverageRegions.join(', ')}</div></div>
                  <div className="flex items-center space-x-4">
                    <span className="text-sm text-gray-400">{s.latencyMs}ms</span>
                    <span className="text-sm text-gray-400">{s.quantumKeyStatus}</span>
                    <span className={`font-medium ${sc(s.status)}`}>{s.status}</span>
                  </div>
                </div>
              ))}</div>
            </div>
          )}
          {result.quantumChannels && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Quantum Channels</h3>
              <div className="grid grid-cols-2 md:grid-cols-5 gap-4">
                <div><div className="text-sm text-gray-400">Protocol</div><div className="font-bold">{result.quantumChannels.qkdProtocol}</div></div>
                <div><div className="text-sm text-gray-400">Key Rate</div><div className="font-bold">{result.quantumChannels.keyRate} bps</div></div>
                <div><div className="text-sm text-gray-400">QBER</div><div className="font-bold">{(result.quantumChannels.qber * 100).toFixed(2)}%</div></div>
                <div><div className="text-sm text-gray-400">Entanglement</div><div className={`font-bold ${sc(result.quantumChannels.entanglementStatus)}`}>{result.quantumChannels.entanglementStatus}</div></div>
                <div><div className="text-sm text-gray-400">Active</div><div className="font-bold">{result.quantumChannels.activeChannels}</div></div>
              </div>
            </div>
          )}
          <div className="text-sm text-gray-500">Operation: {result.operationId} | {result.timestamp}</div>
        </div>
      )}
    </div>
  )
}
