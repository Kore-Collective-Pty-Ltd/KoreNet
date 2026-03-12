import { useEffect, useState } from 'react'
import { Activity, Radio, MapPin, Search, Bitcoin, TrendingUp, Network, CheckCircle, XCircle, ArrowRight, Shield, Award } from 'lucide-react'
import { Link } from 'react-router-dom'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface OrchestrationQuickStatus {
  success: boolean
  overallState: string
  moduleStatuses: { moduleName: string; healthy: boolean }[]
}

interface MonitoringQuickStatus {
  healthSummary: {
    overallStatus: string
    totalServices: number
    healthyServices: number
    uptimePercentage: number
  }
  apoPipeline: {
    totalInPipeline: number
    pipelineHealthy: boolean
  }
  uetrStatus: {
    hubNodeConnected: boolean
    activeUETRs: number
  }
}

export default function Dashboard() {
  const [personaStatus, setPersonaStatus] = useState<any>(null)
  const [orchStatus, setOrchStatus] = useState<OrchestrationQuickStatus | null>(null)
  const [monStatus, setMonStatus] = useState<MonitoringQuickStatus | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchPersonaStatus()
    fetchOrchestrationQuick()
    fetchMonitoringQuick()
  }, [])

  const fetchPersonaStatus = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/InspectorGadget/persona/status`)
      setPersonaStatus(response.data)
    } catch (error) {
      console.error('Failed to fetch persona status:', error)
    } finally {
      setLoading(false)
    }
  }

  const fetchOrchestrationQuick = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/Orchestration/status`)
      setOrchStatus(response.data)
    } catch (error) {
      console.error('Failed to fetch orchestration status:', error)
    }
  }

  const fetchMonitoringQuick = async () => {
    try {
      const response = await axios.get(`${API_BASE_URL}/Monitoring/system`)
      setMonStatus(response.data)
    } catch (error) {
      console.error('Failed to fetch monitoring status:', error)
    }
  }

  const capabilities = [
    { name: 'SS7 Exploitation', icon: Radio, description: 'Telecommunications network exploitation and GT code towers', color: 'text-red-500', path: '/ss7' },
    { name: 'Cellular Geolocation', icon: MapPin, description: 'Real-time device tracking and triangulation', color: 'text-green-500', path: '/cellular' },
    { name: 'OSINT Profiling', icon: Search, description: '7-layer intelligence gathering and risk assessment', color: 'text-blue-500', path: '/osint' },
    { name: 'Blockchain Tracking', icon: Bitcoin, description: 'Multi-chain transaction analysis and wallet tracking', color: 'text-yellow-500', path: '/blockchain' },
  ]

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold">Inspector Gadget Intelligence Platform</h1>
          <p className="text-gray-400 mt-2">Intelligence Investigator & Forensics Specialist</p>
        </div>
        {personaStatus && (
          <div className="bg-gray-800 rounded-lg px-6 py-4 border border-gray-700">
            <div className="flex items-center space-x-2">
              <Activity className="h-5 w-5 text-green-500" />
              <span className="text-sm font-medium">Status: {personaStatus.status}</span>
            </div>
            <div className="mt-2 text-sm text-gray-400">
              Training: {personaStatus.trainingCompletion?.toFixed(1)}%
            </div>
          </div>
        )}
      </div>

      {/* Badges & Achievements */}
      <div className="bg-gradient-to-r from-yellow-900/40 to-amber-900/40 rounded-lg p-6 border border-yellow-700/50">
        <h2 className="text-xl font-bold mb-4 flex items-center">
          <Award className="h-6 w-6 mr-2 text-yellow-400" />
          Badges & Achievements
        </h2>
        <div className="flex flex-wrap gap-4">
          <div className="flex flex-col items-center bg-gray-800/80 rounded-lg p-4 border border-yellow-600/60 min-w-[140px]">
            <div className="relative">
              <Award className="h-12 w-12 text-yellow-400" />
              <CheckCircle className="h-5 w-5 text-green-400 absolute -bottom-1 -right-1" />
            </div>
            <span className="mt-2 text-sm font-bold text-yellow-300">Forensic Master</span>
            <span className="text-xs text-gray-400">R98M Deep Trace</span>
          </div>
          <div className="flex flex-col items-center bg-gray-800/80 rounded-lg p-4 border border-blue-600/60 min-w-[140px]">
            <div className="relative">
              <Shield className="h-12 w-12 text-blue-400" />
              <CheckCircle className="h-5 w-5 text-green-400 absolute -bottom-1 -right-1" />
            </div>
            <span className="mt-2 text-sm font-bold text-blue-300">PASA Guardian</span>
            <span className="text-xs text-gray-400">Rail Crossing Enforced</span>
          </div>
          <div className="flex flex-col items-center bg-gray-800/80 rounded-lg p-4 border border-purple-600/60 min-w-[140px]">
            <div className="relative">
              <Network className="h-12 w-12 text-purple-400" />
              <CheckCircle className="h-5 w-5 text-green-400 absolute -bottom-1 -right-1" />
            </div>
            <span className="mt-2 text-sm font-bold text-purple-300">Global Sweep</span>
            <span className="text-xs text-gray-400">391 Payments Resynced</span>
          </div>
          <div className="flex flex-col items-center bg-gray-800/80 rounded-lg p-4 border border-emerald-600/60 min-w-[140px]">
            <div className="relative">
              <Activity className="h-12 w-12 text-emerald-400" />
              <CheckCircle className="h-5 w-5 text-green-400 absolute -bottom-1 -right-1" />
            </div>
            <span className="mt-2 text-sm font-bold text-emerald-300">Sentinel Armed</span>
            <span className="text-xs text-gray-400">Autonomous Mode</span>
          </div>
          <div className="flex flex-col items-center bg-gray-800/80 rounded-lg p-4 border border-cyan-600/60 min-w-[140px]">
            <div className="relative">
              <TrendingUp className="h-12 w-12 text-cyan-400" />
              <CheckCircle className="h-5 w-5 text-green-400 absolute -bottom-1 -right-1" />
            </div>
            <span className="mt-2 text-sm font-bold text-cyan-300">Truthful Ledger</span>
            <span className="text-xs text-gray-400">Consensus Enforced</span>
          </div>
          <div className="flex flex-col items-center bg-gray-800/80 rounded-lg p-4 border border-red-600/60 min-w-[140px]">
            <div className="relative">
              <Search className="h-12 w-12 text-red-400" />
              <CheckCircle className="h-5 w-5 text-green-400 absolute -bottom-1 -right-1" />
            </div>
            <span className="mt-2 text-sm font-bold text-red-300">Deep Root Trace</span>
            <span className="text-xs text-gray-400">L4 + L5 Downstream</span>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <Link to="/orchestration" className="block">
          <div className="bg-gradient-to-br from-gray-800 to-cyan-900 rounded-lg p-5 border border-cyan-800 hover:border-cyan-600 transition-colors">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center">
                <Network className="h-6 w-6 mr-2 text-cyan-400" />
                <h3 className="font-bold text-lg">Orchestration</h3>
              </div>
              {orchStatus && (
                <span className={`text-xs px-2 py-1 rounded font-medium ${
                  orchStatus.overallState === 'FULLY_OPERATIONAL' ? 'bg-green-900 text-green-400' :
                  orchStatus.overallState === 'PARTIALLY_DEGRADED' ? 'bg-yellow-900 text-yellow-400' :
                  'bg-red-900 text-red-400'
                }`}>
                  {orchStatus.overallState}
                </span>
              )}
            </div>
            {orchStatus?.moduleStatuses && (
              <div className="flex items-center space-x-4 text-sm">
                <span className="text-green-400 flex items-center">
                  <CheckCircle className="h-4 w-4 mr-1" />
                  {orchStatus.moduleStatuses.filter(m => m.healthy).length} Modules OK
                </span>
                <span className="text-red-400 flex items-center">
                  <XCircle className="h-4 w-4 mr-1" />
                  {orchStatus.moduleStatuses.filter(m => !m.healthy).length} Down
                </span>
              </div>
            )}
          </div>
        </Link>

        <Link to="/monitoring" className="block">
          <div className="bg-gradient-to-br from-gray-800 to-emerald-900 rounded-lg p-5 border border-emerald-800 hover:border-emerald-600 transition-colors">
            <div className="flex items-center justify-between mb-3">
              <div className="flex items-center">
                <Shield className="h-6 w-6 mr-2 text-emerald-400" />
                <h3 className="font-bold text-lg">Monitoring</h3>
              </div>
              {monStatus?.healthSummary && (
                <span className={`text-xs px-2 py-1 rounded font-medium ${
                  monStatus.healthSummary.overallStatus === 'HEALTHY' ? 'bg-green-900 text-green-400' :
                  monStatus.healthSummary.overallStatus === 'DEGRADED' ? 'bg-yellow-900 text-yellow-400' :
                  'bg-red-900 text-red-400'
                }`}>
                  {monStatus.healthSummary.overallStatus}
                </span>
              )}
            </div>
            <div className="flex items-center space-x-4 text-sm">
              {monStatus?.healthSummary && (
                <span className="text-emerald-400">
                  {monStatus.healthSummary.healthyServices}/{monStatus.healthSummary.totalServices} Services
                </span>
              )}
              {monStatus?.apoPipeline && (
                <span className="text-blue-400 flex items-center">
                  <ArrowRight className="h-4 w-4 mr-1" />
                  APO: {monStatus.apoPipeline.totalInPipeline} in pipeline
                </span>
              )}
              {monStatus?.uetrStatus && (
                <span className={monStatus.uetrStatus.hubNodeConnected ? 'text-green-400' : 'text-red-400'}>
                  Hub: {monStatus.uetrStatus.hubNodeConnected ? 'Connected' : 'Disconnected'}
                </span>
              )}
            </div>
          </div>
        </Link>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {capabilities.map((capability) => (
          <Link key={capability.name} to={capability.path}>
            <div className="bg-gray-800 rounded-lg p-6 border border-gray-700 hover:border-gray-600 transition-colors h-full">
              <capability.icon className={`h-8 w-8 ${capability.color} mb-4`} />
              <h3 className="text-lg font-semibold mb-2">{capability.name}</h3>
              <p className="text-sm text-gray-400">{capability.description}</p>
            </div>
          </Link>
        ))}
      </div>

      <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
        <h2 className="text-xl font-bold mb-4 flex items-center">
          <TrendingUp className="h-6 w-6 mr-2 text-blue-500" />
          Specialties
        </h2>
        {loading ? (
          <div className="text-gray-400">Loading...</div>
        ) : personaStatus?.specialties ? (
          <div className="flex flex-wrap gap-2">
            {personaStatus.specialties.map((specialty: string) => (
              <span key={specialty} className="bg-gray-700 px-3 py-1 rounded-full text-sm">
                {specialty}
              </span>
            ))}
          </div>
        ) : (
          <div className="text-gray-400">No specialties loaded</div>
        )}
      </div>

      <div className="bg-gradient-to-r from-blue-900 to-purple-900 rounded-lg p-6 border border-blue-700">
        <h2 className="text-xl font-bold mb-2">Full Capabilities - No Guard Rails</h2>
        <p className="text-gray-300">
          This platform provides unrestricted access to all intelligence gathering, telecommunications exploitation,
          cellular tracking, OSINT profiling, and multi-blockchain cryptocurrency tracking capabilities.
          All training modules are available for execution without limitations.
        </p>
      </div>
    </div>
  )
}
