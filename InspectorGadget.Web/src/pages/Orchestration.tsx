import { useEffect, useState } from 'react'
import { Network, RefreshCw, CheckCircle, XCircle, Zap, Globe, Send } from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface ModuleStatus {
  moduleName: string
  endpoint: string
  status: string
  latencyMs: number
  healthy: boolean
  version: string
}

interface BlockchainStatus {
  chain: string
  protocol: string
  connected: boolean
  bridgeStatus: string
}

interface RailStatus {
  active: boolean
  status: string
  latencyMs: number
  pendingSettlements: number
}

interface EscrowStatus {
  activeContracts: number
  pendingReleases: number
  totalLockedValueUSD: number
  smartContractState: string
  healthy: boolean
}

interface ValidationCheck {
  checkName: string
  category: string
  passed: boolean
  message: string
  durationMs: number
}

interface OrchestrationData {
  success: boolean
  orchestrationId: string
  moduleStatuses: ModuleStatus[]
  blockchainStatuses: BlockchainStatus[]
  settlementRails: {
    swift: RailStatus
    sepa: RailStatus
    fedwire: RailStatus
    chaps: RailStatus
    rtp: RailStatus
  }
  escrow: EscrowStatus
  overallState: string
}

interface ValidationData {
  success: boolean
  validationId: string
  checks: ValidationCheck[]
  totalChecks: number
  passedChecks: number
  failedChecks: number
  overallStatus: string
}

export default function Orchestration() {
  const [orchData, setOrchData] = useState<OrchestrationData | null>(null)
  const [validationData, setValidationData] = useState<ValidationData | null>(null)
  const [loading, setLoading] = useState(false)
  const [validating, setValidating] = useState(false)
  const [activeTab, setActiveTab] = useState<'modules' | 'blockchain' | 'settlement' | 'validation'>('modules')

  const fetchOrchestrationStatus = async () => {
    setLoading(true)
    try {
      const response = await axios.get(`${API_BASE_URL}/Orchestration/status`)
      setOrchData(response.data)
    } catch (error) {
      console.error('Failed to fetch orchestration status:', error)
    } finally {
      setLoading(false)
    }
  }

  const runValidation = async () => {
    setValidating(true)
    try {
      const response = await axios.get(`${API_BASE_URL}/Orchestration/validate`)
      setValidationData(response.data)
      setActiveTab('validation')
    } catch (error) {
      console.error('Validation failed:', error)
    } finally {
      setValidating(false)
    }
  }

  useEffect(() => {
    fetchOrchestrationStatus()
  }, [])

  const stateColor = (state: string) => {
    if (state === 'FULLY_OPERATIONAL') return 'text-green-400'
    if (state === 'PARTIALLY_DEGRADED') return 'text-yellow-400'
    return 'text-red-400'
  }

  const railEntries: [string, RailStatus | undefined][] = orchData
    ? [
        ['SWIFT', orchData.settlementRails?.swift],
        ['SEPA', orchData.settlementRails?.sepa],
        ['FEDWIRE', orchData.settlementRails?.fedwire],
        ['CHAPS', orchData.settlementRails?.chaps],
        ['RTP', orchData.settlementRails?.rtp],
      ]
    : []

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold flex items-center">
            <Network className="h-8 w-8 mr-3 text-cyan-500" />
            Cross-Module Orchestration
          </h1>
          <p className="text-gray-400 mt-2">
            KoreNet ecosystem orchestration, cross-integration, and validation
          </p>
        </div>
        <div className="flex space-x-3">
          <button
            onClick={fetchOrchestrationStatus}
            disabled={loading}
            className="bg-cyan-600 hover:bg-cyan-700 disabled:bg-gray-600 text-white px-4 py-2 rounded-lg flex items-center text-sm transition-colors"
          >
            <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
          <button
            onClick={runValidation}
            disabled={validating}
            className="bg-purple-600 hover:bg-purple-700 disabled:bg-gray-600 text-white px-4 py-2 rounded-lg flex items-center text-sm transition-colors"
          >
            <Send className={`h-4 w-4 mr-2 ${validating ? 'animate-spin' : ''}`} />
            Run Validation
          </button>
        </div>
      </div>

      {orchData && (
        <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 flex items-center justify-between">
          <div className="flex items-center space-x-6">
            <div>
              <span className="text-sm text-gray-400">Orchestration ID</span>
              <div className="font-mono text-sm">{orchData.orchestrationId}</div>
            </div>
            <div>
              <span className="text-sm text-gray-400">Overall State</span>
              <div className={`font-bold ${stateColor(orchData.overallState)}`}>{orchData.overallState}</div>
            </div>
          </div>
          <div className="flex items-center space-x-4 text-sm">
            <span className="text-green-400">{orchData.moduleStatuses?.filter(m => m.healthy).length || 0} Healthy</span>
            <span className="text-red-400">{orchData.moduleStatuses?.filter(m => !m.healthy).length || 0} Down</span>
          </div>
        </div>
      )}

      <div className="flex space-x-1 bg-gray-800 rounded-lg p-1">
        {(['modules', 'blockchain', 'settlement', 'validation'] as const).map(tab => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`flex-1 py-2 px-4 rounded-md text-sm font-medium transition-colors capitalize ${
              activeTab === tab ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {activeTab === 'modules' && orchData && (
        <div className="space-y-3">
          <h2 className="text-xl font-semibold flex items-center">
            <Globe className="h-5 w-5 mr-2 text-cyan-500" />
            KoreNet Module Integration Status
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {orchData.moduleStatuses?.map(module => (
              <div key={module.moduleName} className={`bg-gray-800 rounded-lg p-4 border ${module.healthy ? 'border-green-700' : 'border-red-700'}`}>
                <div className="flex items-center justify-between mb-2">
                  <span className="font-semibold">{module.moduleName}</span>
                  {module.healthy ? (
                    <CheckCircle className="h-5 w-5 text-green-500" />
                  ) : (
                    <XCircle className="h-5 w-5 text-red-500" />
                  )}
                </div>
                <div className="text-sm space-y-1 text-gray-400">
                  <div>Status: <span className={module.healthy ? 'text-green-400' : 'text-red-400'}>{module.status}</span></div>
                  <div>Latency: {module.latencyMs.toFixed(1)}ms</div>
                  <div>Version: {module.version}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'blockchain' && orchData && (
        <div className="space-y-3">
          <h2 className="text-xl font-semibold flex items-center">
            <Zap className="h-5 w-5 mr-2 text-yellow-500" />
            Blockchain Integration (KoreBridge 2.0)
          </h2>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            {orchData.blockchainStatuses?.map(chain => (
              <div key={chain.chain} className={`bg-gray-800 rounded-lg p-4 border ${chain.connected ? 'border-green-700' : 'border-red-700'}`}>
                <div className="flex items-center justify-between mb-2">
                  <span className="font-semibold">{chain.chain}</span>
                  <span className={`text-xs px-2 py-1 rounded ${chain.connected ? 'bg-green-900 text-green-400' : 'bg-red-900 text-red-400'}`}>
                    {chain.protocol}
                  </span>
                </div>
                <div className="text-sm text-gray-400">
                  <div>Bridge: <span className={chain.connected ? 'text-green-400' : 'text-red-400'}>{chain.bridgeStatus}</span></div>
                  <div>Connected: {chain.connected ? 'Yes' : 'No'}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'settlement' && orchData && (
        <div className="space-y-4">
          <h2 className="text-xl font-semibold">Settlement Rails</h2>
          <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
            {railEntries.map(([name, rail]) => (
              <div key={name} className={`bg-gray-800 rounded-lg p-4 border ${rail?.active ? 'border-green-700' : 'border-red-700'}`}>
                <div className="font-bold text-lg mb-2">{name}</div>
                <div className="text-sm text-gray-400 space-y-1">
                  <div>Status: <span className={rail?.active ? 'text-green-400' : 'text-red-400'}>{rail?.status || 'UNKNOWN'}</span></div>
                  <div>Pending: {rail?.pendingSettlements || 0}</div>
                </div>
              </div>
            ))}
          </div>

          <div className={`bg-gray-800 rounded-lg p-4 border ${orchData.escrow?.healthy ? 'border-green-700' : 'border-yellow-700'}`}>
            <h3 className="font-semibold mb-2">Escrow Smart Contracts</h3>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-4 text-sm">
              <div>
                <span className="text-gray-400">State</span>
                <div className="font-medium">{orchData.escrow?.smartContractState}</div>
              </div>
              <div>
                <span className="text-gray-400">Active Contracts</span>
                <div className="font-medium">{orchData.escrow?.activeContracts}</div>
              </div>
              <div>
                <span className="text-gray-400">Pending Releases</span>
                <div className="font-medium">{orchData.escrow?.pendingReleases}</div>
              </div>
              <div>
                <span className="text-gray-400">Locked Value</span>
                <div className="font-medium">${orchData.escrow?.totalLockedValueUSD?.toLocaleString()}</div>
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'validation' && (
        <div className="space-y-4">
          <h2 className="text-xl font-semibold">Cross-Integration Validation</h2>
          {validationData ? (
            <>
              <div className="bg-gray-800 rounded-lg p-4 border border-gray-700 flex items-center justify-between">
                <div className="flex items-center space-x-6">
                  <div>
                    <span className="text-sm text-gray-400">Validation ID</span>
                    <div className="font-mono text-sm">{validationData.validationId}</div>
                  </div>
                  <div>
                    <span className="text-sm text-gray-400">Status</span>
                    <div className={`font-bold ${validationData.success ? 'text-green-400' : 'text-red-400'}`}>
                      {validationData.overallStatus}
                    </div>
                  </div>
                </div>
                <div className="flex items-center space-x-4 text-sm">
                  <span className="text-green-400">{validationData.passedChecks} Passed</span>
                  <span className="text-red-400">{validationData.failedChecks} Failed</span>
                  <span className="text-gray-400">{validationData.totalChecks} Total</span>
                </div>
              </div>

              <div className="space-y-2">
                {validationData.checks?.map((check, idx) => (
                  <div key={idx} className={`bg-gray-800 rounded-lg p-3 border ${check.passed ? 'border-green-800' : 'border-red-800'} flex items-center justify-between`}>
                    <div className="flex items-center space-x-3">
                      {check.passed ? (
                        <CheckCircle className="h-5 w-5 text-green-500 flex-shrink-0" />
                      ) : (
                        <XCircle className="h-5 w-5 text-red-500 flex-shrink-0" />
                      )}
                      <div>
                        <div className="font-medium text-sm">{check.checkName}</div>
                        <div className="text-xs text-gray-500">{check.message}</div>
                      </div>
                    </div>
                    <div className="flex items-center space-x-3 text-xs text-gray-500">
                      <span className="bg-gray-700 px-2 py-1 rounded">{check.category}</span>
                      <span>{check.durationMs.toFixed(0)}ms</span>
                    </div>
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="bg-gray-800 rounded-lg p-8 border border-gray-700 text-center text-gray-400">
              Click "Run Validation" to execute cross-integration validation checks across all KoreNet modules, settlement rails, ledger, hub nodes, and escrow contracts.
            </div>
          )}
        </div>
      )}
    </div>
  )
}
