import { useEffect, useState } from 'react'
import { Activity, Radio, MapPin, Search, Bitcoin, TrendingUp } from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

export default function Dashboard() {
  const [personaStatus, setPersonaStatus] = useState<any>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    fetchPersonaStatus()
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

  const capabilities = [
    { name: 'SS7 Exploitation', icon: Radio, description: 'Telecommunications network exploitation and GT code towers', color: 'text-red-500' },
    { name: 'Cellular Geolocation', icon: MapPin, description: 'Real-time device tracking and triangulation', color: 'text-green-500' },
    { name: 'OSINT Profiling', icon: Search, description: '7-layer intelligence gathering and risk assessment', color: 'text-blue-500' },
    { name: 'Blockchain Tracking', icon: Bitcoin, description: 'Multi-chain transaction analysis and wallet tracking', color: 'text-yellow-500' },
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

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        {capabilities.map((capability) => (
          <div key={capability.name} className="bg-gray-800 rounded-lg p-6 border border-gray-700 hover:border-gray-600 transition-colors">
            <capability.icon className={`h-8 w-8 ${capability.color} mb-4`} />
            <h3 className="text-lg font-semibold mb-2">{capability.name}</h3>
            <p className="text-sm text-gray-400">{capability.description}</p>
          </div>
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
