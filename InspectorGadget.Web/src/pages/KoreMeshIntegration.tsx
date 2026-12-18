import { useState } from 'react'

const API_BASE = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface MeshNode {
  nodeId: string
  region: string
  status: string
  type: string
  latency: number
  connectedPeers: string[]
}

interface MeshTopology {
  totalConnections: number
  topologyType: string
  meshDensity: number
  primaryNodes: string[]
  secondaryNodes: string[]
}

interface MeshLiquidity {
  balances: Record<string, number>
  activePairings: string[]
  vaeleBridgeStatus: string
  totalLiquidityUSD: number
}

interface KoreMeshResult {
  success: boolean
  operationId: string
  meshStatus: string
  totalNodes: number
  activeNodes: number
  nodes: MeshNode[]
  topology: MeshTopology | null
  liquidity: MeshLiquidity | null
  investecHubStatus: string
  timestamp: string
}

export default function KoreMeshIntegration() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<KoreMeshResult | null>(null)
  const [error, setError] = useState('')
  const [nodeIds, setNodeIds] = useState('')
  const [includeTopology, setIncludeTopology] = useState(true)
  const [includeLiquidity, setIncludeLiquidity] = useState(true)
  const [activeTab, setActiveTab] = useState('nodes')

  const handleCheck = async () => {
    setLoading(true)
    setError('')
    try {
      const resp = await fetch(`${API_BASE}/integration/koremesh/status`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          nodeIds: nodeIds ? nodeIds.split(',').map(n => n.trim()) : [],
          includeTopology,
          includeLiquidity
        })
      })
      setResult(await resp.json())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Request failed')
    } finally {
      setLoading(false)
    }
  }

  const statusColor = (s: string) => {
    if (s === 'active' || s === 'operational') return 'text-green-400'
    if (s === 'degraded') return 'text-yellow-400'
    return 'text-red-400'
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold">KoreMesh Integration</h1>
        <span className="text-sm text-gray-400">Global Infinity Mesh Network</span>
      </div>

      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-1">Node IDs (comma-separated, leave empty for all)</label>
          <input type="text" value={nodeIds} onChange={e => setNodeIds(e.target.value)}
            className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white" placeholder="e.g. node-eu-1, node-us-east-1" />
        </div>
        <div className="flex items-center space-x-6">
          <label className="flex items-center space-x-2">
            <input type="checkbox" checked={includeTopology} onChange={e => setIncludeTopology(e.target.checked)} className="rounded" />
            <span className="text-sm text-gray-300">Include Topology</span>
          </label>
          <label className="flex items-center space-x-2">
            <input type="checkbox" checked={includeLiquidity} onChange={e => setIncludeLiquidity(e.target.checked)} className="rounded" />
            <span className="text-sm text-gray-300">Include Liquidity</span>
          </label>
        </div>
        <button onClick={handleCheck} disabled={loading}
          className="bg-cyan-600 hover:bg-cyan-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          {loading ? 'Querying...' : 'Query KoreMesh'}
        </button>
      </div>

      {error && <div className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}

      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="text-sm text-gray-400">Mesh Status</div>
              <div className={`text-lg font-bold ${statusColor(result.meshStatus)}`}>{result.meshStatus}</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="text-sm text-gray-400">Active / Total Nodes</div>
              <div className="text-lg font-bold">{result.activeNodes} / {result.totalNodes}</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="text-sm text-gray-400">Investec Hub</div>
              <div className={`text-lg font-bold ${statusColor(result.investecHubStatus)}`}>{result.investecHubStatus}</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4">
              <div className="text-sm text-gray-400">Liquidity (USD)</div>
              <div className="text-lg font-bold">${result.liquidity?.totalLiquidityUSD?.toLocaleString() ?? 'N/A'}</div>
            </div>
          </div>

          <div className="flex space-x-2 border-b border-gray-700">
            {['nodes', 'topology', 'liquidity'].map(tab => (
              <button key={tab} onClick={() => setActiveTab(tab)}
                className={`px-4 py-2 text-sm font-medium ${activeTab === tab ? 'text-cyan-400 border-b-2 border-cyan-400' : 'text-gray-400'}`}>
                {tab.charAt(0).toUpperCase() + tab.slice(1)}
              </button>
            ))}
          </div>

          {activeTab === 'nodes' && result.nodes.length > 0 && (
            <div className="space-y-2">
              {result.nodes.map((n, i) => (
                <div key={i} className="bg-gray-800 rounded-lg p-4 flex items-center justify-between">
                  <div>
                    <div className="font-medium">{n.nodeId}</div>
                    <div className="text-sm text-gray-400">{n.region} | {n.type} | {n.connectedPeers.length} peers</div>
                  </div>
                  <div className="flex items-center space-x-4">
                    <span className="text-sm text-gray-400">{n.latency > 0 ? `${n.latency}ms` : 'N/A'}</span>
                    <span className={`font-medium ${statusColor(n.status)}`}>{n.status}</span>
                  </div>
                </div>
              ))}
            </div>
          )}

          {activeTab === 'topology' && result.topology && (
            <div className="bg-gray-800 rounded-lg p-4 space-y-3">
              <div className="grid grid-cols-3 gap-4">
                <div><div className="text-sm text-gray-400">Type</div><div className="font-bold">{result.topology.topologyType}</div></div>
                <div><div className="text-sm text-gray-400">Connections</div><div className="font-bold">{result.topology.totalConnections}</div></div>
                <div><div className="text-sm text-gray-400">Density</div><div className="font-bold">{(result.topology.meshDensity * 100).toFixed(1)}%</div></div>
              </div>
              <div><div className="text-sm text-gray-400 mb-1">Primary Nodes</div><div className="text-sm">{result.topology.primaryNodes.join(', ') || 'None'}</div></div>
              <div><div className="text-sm text-gray-400 mb-1">Secondary Nodes</div><div className="text-sm">{result.topology.secondaryNodes.join(', ') || 'None'}</div></div>
            </div>
          )}

          {activeTab === 'liquidity' && result.liquidity && (
            <div className="bg-gray-800 rounded-lg p-4 space-y-3">
              <div className="grid grid-cols-2 gap-4">
                <div><div className="text-sm text-gray-400">VAELE Bridge</div><div className={`font-bold ${statusColor(result.liquidity.vaeleBridgeStatus)}`}>{result.liquidity.vaeleBridgeStatus}</div></div>
                <div><div className="text-sm text-gray-400">Total Liquidity</div><div className="font-bold">${result.liquidity.totalLiquidityUSD.toLocaleString()}</div></div>
              </div>
              {Object.entries(result.liquidity.balances).length > 0 && (
                <div>
                  <div className="text-sm text-gray-400 mb-2">Balances</div>
                  <div className="grid grid-cols-3 gap-2">
                    {Object.entries(result.liquidity.balances).map(([k, v]) => (
                      <div key={k} className="bg-gray-700 rounded p-2 text-sm"><span className="text-gray-400">{k}:</span> <span className="font-medium">{v.toLocaleString()}</span></div>
                    ))}
                  </div>
                </div>
              )}
              <div><div className="text-sm text-gray-400 mb-1">Active Pairings</div><div className="text-sm">{result.liquidity.activePairings.join(', ') || 'None'}</div></div>
            </div>
          )}

          <div className="text-sm text-gray-500">Operation: {result.operationId} | {result.timestamp}</div>
        </div>
      )}
    </div>
  )
}
