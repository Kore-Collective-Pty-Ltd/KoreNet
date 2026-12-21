import { useEffect, useState } from 'react'
import { Activity, RefreshCw, CheckCircle, XCircle, ArrowRight, Shield, Database, Globe } from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface ServiceHealth {
  serviceName: string
  endpoint: string
  status: string
  responseTimeMs: number
  healthy: boolean
  version: string
}

interface HealthSummary {
  overallStatus: string
  totalServices: number
  healthyServices: number
  degradedServices: number
  downServices: number
  uptimePercentage: number
}

interface APOPipeline {
  visibleCount: number
  dependableCount: number
  availableCount: number
  spendableCount: number
  totalInPipeline: number
  pipelineHealthy: boolean
}

interface LICKVariant {
  enabled: boolean
  status: string
}

interface LICKStatus {
  authenticated: boolean
  activeVariant: string
  standardLick: LICKVariant
  uvLick: LICKVariant
  omniViewLick: LICKVariant
  omegaCelestialLick: LICKVariant
  sovereignLick: LICKVariant
  liquidityLick: LICKVariant
  settlementLick: LICKVariant
}

interface LedgerStatus {
  postedCount: number
  settledCount: number
  syncedCount: number
  anchoredCount: number
  verifiedCount: number
  complianceBlockedCount: number
  schemaRejectCount: number
  beneficiaryUnmappedCount: number
  ledgerHealthy: boolean
}

interface UETRStatus {
  activeUETRs: number
  pendingApprovals: number
  completedToday: number
  hubNodeConnected: boolean
  hubNodeStatus: string
  incomingCreditsVisible: number
  outgoingDebitsVisible: number
}

interface MonitoringData {
  success: boolean
  monitoringId: string
  healthSummary: HealthSummary
  apoPipeline: APOPipeline
  services: ServiceHealth[]
  lickStatus: LICKStatus
  ledgerStatus: LedgerStatus
  uetrStatus: UETRStatus
}

export default function Monitoring() {
  const [data, setData] = useState<MonitoringData | null>(null)
  const [loading, setLoading] = useState(false)
  const [autoRefresh, setAutoRefresh] = useState(false)
  const [activeTab, setActiveTab] = useState<'overview' | 'services' | 'apo' | 'lick' | 'ledger' | 'uetr'>('overview')

  const fetchMonitoring = async () => {
    setLoading(true)
    try {
      const response = await axios.get(`${API_BASE_URL}/Monitoring/system`)
      setData(response.data)
    } catch (error) {
      console.error('Monitoring fetch failed:', error)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchMonitoring()
  }, [])

  useEffect(() => {
    if (!autoRefresh) return
    const interval = setInterval(fetchMonitoring, 15000)
    return () => clearInterval(interval)
  }, [autoRefresh])

  const statusBadge = (status: string) => {
    const colors: Record<string, string> = {
      HEALTHY: 'bg-green-900 text-green-400 border-green-700',
      DEGRADED: 'bg-yellow-900 text-yellow-400 border-yellow-700',
      CRITICAL: 'bg-red-900 text-red-400 border-red-700',
    }
    return colors[status] || 'bg-gray-700 text-gray-400 border-gray-600'
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold flex items-center">
            <Activity className="h-8 w-8 mr-3 text-emerald-500" />
            System Monitoring
          </h1>
          <p className="text-gray-400 mt-2">
            Real-time KoreNet ecosystem health, APO pipeline, LICK, ledger, and UETR monitoring
          </p>
        </div>
        <div className="flex items-center space-x-3">
          <label className="flex items-center text-sm text-gray-400 cursor-pointer">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="mr-2"
            />
            Auto-refresh (15s)
          </label>
          <button
            onClick={fetchMonitoring}
            disabled={loading}
            className="bg-emerald-600 hover:bg-emerald-700 disabled:bg-gray-600 text-white px-4 py-2 rounded-lg flex items-center text-sm transition-colors"
          >
            <RefreshCw className={`h-4 w-4 mr-2 ${loading ? 'animate-spin' : ''}`} />
            Refresh
          </button>
        </div>
      </div>

      {data?.healthSummary && (
        <div className={`rounded-lg p-4 border ${statusBadge(data.healthSummary.overallStatus)}`}>
          <div className="flex items-center justify-between">
            <div className="flex items-center space-x-6">
              <div className="text-2xl font-bold">{data.healthSummary.overallStatus}</div>
              <div className="text-sm">
                Uptime: {data.healthSummary.uptimePercentage.toFixed(1)}%
              </div>
            </div>
            <div className="flex items-center space-x-6 text-sm">
              <span className="text-green-400">{data.healthSummary.healthyServices} Healthy</span>
              <span className="text-yellow-400">{data.healthSummary.degradedServices} Degraded</span>
              <span className="text-red-400">{data.healthSummary.downServices} Down</span>
              <span className="text-gray-400">{data.healthSummary.totalServices} Total</span>
            </div>
          </div>
        </div>
      )}

      <div className="flex space-x-1 bg-gray-800 rounded-lg p-1 overflow-x-auto">
        {(['overview', 'services', 'apo', 'lick', 'ledger', 'uetr'] as const).map(tab => (
          <button
            key={tab}
            onClick={() => setActiveTab(tab)}
            className={`flex-1 py-2 px-3 rounded-md text-sm font-medium transition-colors uppercase whitespace-nowrap ${
              activeTab === tab ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'
            }`}
          >
            {tab}
          </button>
        ))}
      </div>

      {activeTab === 'overview' && data && (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          <div className="bg-gray-800 rounded-lg p-5 border border-gray-700">
            <div className="flex items-center mb-3">
              <Globe className="h-5 w-5 mr-2 text-cyan-500" />
              <h3 className="font-semibold">Services</h3>
            </div>
            <div className="text-3xl font-bold text-cyan-400">{data.healthSummary?.healthyServices}/{data.healthSummary?.totalServices}</div>
            <div className="text-sm text-gray-400 mt-1">Healthy services</div>
          </div>

          <div className="bg-gray-800 rounded-lg p-5 border border-gray-700">
            <div className="flex items-center mb-3">
              <ArrowRight className="h-5 w-5 mr-2 text-blue-500" />
              <h3 className="font-semibold">APO Pipeline</h3>
            </div>
            <div className="text-3xl font-bold text-blue-400">{data.apoPipeline?.totalInPipeline || 0}</div>
            <div className="text-sm text-gray-400 mt-1">Transactions in pipeline</div>
          </div>

          <div className="bg-gray-800 rounded-lg p-5 border border-gray-700">
            <div className="flex items-center mb-3">
              <Shield className="h-5 w-5 mr-2 text-purple-500" />
              <h3 className="font-semibold">LICK Auth</h3>
            </div>
            <div className={`text-3xl font-bold ${data.lickStatus?.authenticated ? 'text-green-400' : 'text-red-400'}`}>
              {data.lickStatus?.authenticated ? 'ACTIVE' : 'INACTIVE'}
            </div>
            <div className="text-sm text-gray-400 mt-1">Variant: {data.lickStatus?.activeVariant}</div>
          </div>

          <div className="bg-gray-800 rounded-lg p-5 border border-gray-700">
            <div className="flex items-center mb-3">
              <Database className="h-5 w-5 mr-2 text-emerald-500" />
              <h3 className="font-semibold">Ledger</h3>
            </div>
            <div className={`text-3xl font-bold ${data.ledgerStatus?.ledgerHealthy ? 'text-green-400' : 'text-red-400'}`}>
              {data.ledgerStatus?.ledgerHealthy ? 'HEALTHY' : 'ISSUES'}
            </div>
            <div className="text-sm text-gray-400 mt-1">
              {data.ledgerStatus?.verifiedCount || 0} verified
            </div>
          </div>

          <div className="bg-gray-800 rounded-lg p-5 border border-gray-700">
            <div className="flex items-center mb-3">
              <Activity className="h-5 w-5 mr-2 text-yellow-500" />
              <h3 className="font-semibold">UETR</h3>
            </div>
            <div className="text-3xl font-bold text-yellow-400">{data.uetrStatus?.activeUETRs || 0}</div>
            <div className="text-sm text-gray-400 mt-1">
              Hub: {data.uetrStatus?.hubNodeConnected ? 'Connected' : 'Disconnected'}
            </div>
          </div>

          <div className="bg-gray-800 rounded-lg p-5 border border-gray-700">
            <div className="flex items-center mb-3">
              <Activity className="h-5 w-5 mr-2 text-orange-500" />
              <h3 className="font-semibold">Error Buckets</h3>
            </div>
            <div className="text-sm space-y-1 mt-2">
              <div className="flex justify-between">
                <span className="text-gray-400">Compliance Blocked</span>
                <span className={data.ledgerStatus?.complianceBlockedCount ? 'text-red-400' : 'text-green-400'}>
                  {data.ledgerStatus?.complianceBlockedCount || 0}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-400">Schema Reject</span>
                <span className={data.ledgerStatus?.schemaRejectCount ? 'text-red-400' : 'text-green-400'}>
                  {data.ledgerStatus?.schemaRejectCount || 0}
                </span>
              </div>
              <div className="flex justify-between">
                <span className="text-gray-400">Beneficiary Unmapped</span>
                <span className={data.ledgerStatus?.beneficiaryUnmappedCount ? 'text-red-400' : 'text-green-400'}>
                  {data.ledgerStatus?.beneficiaryUnmappedCount || 0}
                </span>
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'services' && data && (
        <div className="space-y-2">
          {data.services?.map(svc => (
            <div key={svc.serviceName} className={`bg-gray-800 rounded-lg p-4 border ${svc.healthy ? 'border-gray-700' : 'border-red-800'} flex items-center justify-between`}>
              <div className="flex items-center space-x-3">
                {svc.healthy ? (
                  <CheckCircle className="h-5 w-5 text-green-500 flex-shrink-0" />
                ) : (
                  <XCircle className="h-5 w-5 text-red-500 flex-shrink-0" />
                )}
                <div>
                  <div className="font-medium">{svc.serviceName}</div>
                  <div className="text-xs text-gray-500 font-mono">{svc.endpoint}</div>
                </div>
              </div>
              <div className="flex items-center space-x-4 text-sm">
                <span className={svc.healthy ? 'text-green-400' : 'text-red-400'}>{svc.status}</span>
                <span className="text-gray-500">{svc.responseTimeMs.toFixed(0)}ms</span>
                <span className="text-gray-500">v{svc.version}</span>
              </div>
            </div>
          ))}
        </div>
      )}

      {activeTab === 'apo' && data?.apoPipeline && (
        <div className="space-y-4">
          <h2 className="text-xl font-semibold">APO Visibility Pipeline</h2>
          <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <div className="flex items-center justify-between mb-6">
              {(['VISIBLE', 'DEPENDABLE', 'AVAILABLE', 'SPENDABLE'] as const).map((state, idx) => (
                <div key={state} className="flex items-center">
                  <div className="text-center">
                    <div className={`text-3xl font-bold ${
                      state === 'VISIBLE' ? 'text-blue-400' :
                      state === 'DEPENDABLE' ? 'text-cyan-400' :
                      state === 'AVAILABLE' ? 'text-green-400' :
                      'text-emerald-400'
                    }`}>
                      {state === 'VISIBLE' ? data.apoPipeline.visibleCount :
                       state === 'DEPENDABLE' ? data.apoPipeline.dependableCount :
                       state === 'AVAILABLE' ? data.apoPipeline.availableCount :
                       data.apoPipeline.spendableCount}
                    </div>
                    <div className="text-sm text-gray-400 mt-1">{state}</div>
                  </div>
                  {idx < 3 && <ArrowRight className="h-6 w-6 mx-4 text-gray-600" />}
                </div>
              ))}
            </div>
            <div className="flex items-center justify-between text-sm text-gray-400 border-t border-gray-700 pt-4">
              <span>Total in Pipeline: {data.apoPipeline.totalInPipeline}</span>
              <span className={data.apoPipeline.pipelineHealthy ? 'text-green-400' : 'text-red-400'}>
                Pipeline: {data.apoPipeline.pipelineHealthy ? 'HEALTHY' : 'DEGRADED'}
              </span>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'lick' && data?.lickStatus && (
        <div className="space-y-4">
          <h2 className="text-xl font-semibold">LICK Authentication Variants</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {([
              ['Standard LICK', data.lickStatus.standardLick],
              ['UV LICK', data.lickStatus.uvLick],
              ['OmniView LICK', data.lickStatus.omniViewLick],
              ['Omega Celestial LICK', data.lickStatus.omegaCelestialLick],
              ['Sovereign LICK', data.lickStatus.sovereignLick],
              ['Liquidity LICK', data.lickStatus.liquidityLick],
              ['Settlement LICK', data.lickStatus.settlementLick],
            ] as [string, LICKVariant][]).map(([name, variant]) => (
              <div key={name} className={`bg-gray-800 rounded-lg p-4 border ${variant?.enabled ? 'border-green-800' : 'border-gray-700'}`}>
                <div className="flex items-center justify-between mb-2">
                  <span className="font-medium text-sm">{name}</span>
                  <span className={`text-xs px-2 py-1 rounded ${variant?.enabled ? 'bg-green-900 text-green-400' : 'bg-gray-700 text-gray-400'}`}>
                    {variant?.enabled ? 'ENABLED' : 'DISABLED'}
                  </span>
                </div>
                <div className="text-sm text-gray-400">
                  Status: <span className={variant?.status === 'ACTIVE' ? 'text-green-400' : 'text-gray-400'}>{variant?.status || 'UNKNOWN'}</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'ledger' && data?.ledgerStatus && (
        <div className="space-y-4">
          <h2 className="text-xl font-semibold">Ledger Monitoring</h2>
          <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <h3 className="font-medium mb-4 text-gray-300">Core Ledger States</h3>
            <div className="grid grid-cols-2 md:grid-cols-5 gap-4 mb-6">
              <div className="text-center">
                <div className="text-2xl font-bold text-blue-400">{data.ledgerStatus.postedCount}</div>
                <div className="text-sm text-gray-400">POSTED</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-cyan-400">{data.ledgerStatus.settledCount}</div>
                <div className="text-sm text-gray-400">SETTLED</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-green-400">{data.ledgerStatus.syncedCount}</div>
                <div className="text-sm text-gray-400">SYNCED</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-emerald-400">{data.ledgerStatus.anchoredCount}</div>
                <div className="text-sm text-gray-400">ANCHORED</div>
              </div>
              <div className="text-center">
                <div className="text-2xl font-bold text-teal-400">{data.ledgerStatus.verifiedCount}</div>
                <div className="text-sm text-gray-400">VERIFIED</div>
              </div>
            </div>
            <h3 className="font-medium mb-3 text-gray-300 border-t border-gray-700 pt-4">Error Buckets</h3>
            <div className="grid grid-cols-3 gap-4">
              <div className={`text-center p-3 rounded ${data.ledgerStatus.complianceBlockedCount > 0 ? 'bg-red-900 bg-opacity-30' : 'bg-gray-900'}`}>
                <div className={`text-2xl font-bold ${data.ledgerStatus.complianceBlockedCount > 0 ? 'text-red-400' : 'text-green-400'}`}>
                  {data.ledgerStatus.complianceBlockedCount}
                </div>
                <div className="text-xs text-gray-400">compliance_blocked</div>
              </div>
              <div className={`text-center p-3 rounded ${data.ledgerStatus.schemaRejectCount > 0 ? 'bg-red-900 bg-opacity-30' : 'bg-gray-900'}`}>
                <div className={`text-2xl font-bold ${data.ledgerStatus.schemaRejectCount > 0 ? 'text-red-400' : 'text-green-400'}`}>
                  {data.ledgerStatus.schemaRejectCount}
                </div>
                <div className="text-xs text-gray-400">schema_reject</div>
              </div>
              <div className={`text-center p-3 rounded ${data.ledgerStatus.beneficiaryUnmappedCount > 0 ? 'bg-red-900 bg-opacity-30' : 'bg-gray-900'}`}>
                <div className={`text-2xl font-bold ${data.ledgerStatus.beneficiaryUnmappedCount > 0 ? 'text-red-400' : 'text-green-400'}`}>
                  {data.ledgerStatus.beneficiaryUnmappedCount}
                </div>
                <div className="text-xs text-gray-400">beneficiary_unmapped</div>
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'uetr' && data?.uetrStatus && (
        <div className="space-y-4">
          <h2 className="text-xl font-semibold">UETR Hub Node Monitoring</h2>
          <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
            <div className="grid grid-cols-2 md:grid-cols-4 gap-6 mb-6">
              <div>
                <div className="text-sm text-gray-400 mb-1">Active UETRs</div>
                <div className="text-3xl font-bold text-yellow-400">{data.uetrStatus.activeUETRs}</div>
              </div>
              <div>
                <div className="text-sm text-gray-400 mb-1">Pending Approvals</div>
                <div className="text-3xl font-bold text-orange-400">{data.uetrStatus.pendingApprovals}</div>
              </div>
              <div>
                <div className="text-sm text-gray-400 mb-1">Completed Today</div>
                <div className="text-3xl font-bold text-green-400">{data.uetrStatus.completedToday}</div>
              </div>
              <div>
                <div className="text-sm text-gray-400 mb-1">Hub Node</div>
                <div className={`text-xl font-bold ${data.uetrStatus.hubNodeConnected ? 'text-green-400' : 'text-red-400'}`}>
                  {data.uetrStatus.hubNodeStatus}
                </div>
              </div>
            </div>
            <div className="border-t border-gray-700 pt-4 grid grid-cols-2 gap-4">
              <div className="bg-gray-900 rounded p-4">
                <div className="text-sm text-gray-400 mb-1">Incoming Credits Visible</div>
                <div className="text-2xl font-bold text-cyan-400">{data.uetrStatus.incomingCreditsVisible}</div>
              </div>
              <div className="bg-gray-900 rounded p-4">
                <div className="text-sm text-gray-400 mb-1">Outgoing Debits Visible</div>
                <div className="text-2xl font-bold text-purple-400">{data.uetrStatus.outgoingDebitsVisible}</div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
