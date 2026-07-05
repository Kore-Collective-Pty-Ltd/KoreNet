import { useState } from 'react'
import { GraduationCap, Send } from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

const trainingModules = [
  { name: 'SS7 Network Exploitation', description: 'Master SS7 protocol vulnerabilities and build Level 0 GT code towers' },
  { name: 'Cellular Device Geolocation', description: 'Advanced geolocation techniques using phone numbers and network triangulation' },
  { name: 'OSINT Intelligence Gathering', description: 'Deploy comprehensive OSINT techniques for building detailed profiles' },
  { name: 'Advanced SS7 Protocol Mastery', description: 'Master advanced SS7 protocols including MAP, TCAP, SCCP, and MTP layers' },
  { name: 'GSM/LTE/5G Network Exploitation', description: 'Advanced exploitation of modern cellular networks' },
  { name: 'Deep Web & Dark Net Intelligence', description: 'Advanced OSINT techniques for deep web and dark net intelligence gathering' },
  { name: 'Financial Intelligence & Blockchain Analysis', description: 'Advanced financial intelligence gathering and blockchain transaction analysis' },
  { name: 'Network Security & Penetration Testing', description: 'Master TCP/IP protocols, firewalls, IDS/IPS, VPNs, and Zero Trust architecture' },
  { name: 'Digital Forensics & Incident Response', description: 'Implement forensic imaging, disk analysis, memory forensics, malware analysis' },
  { name: 'Cryptography & PKI Systems', description: 'Master symmetric/asymmetric encryption, hashing, digital signatures, certificates' },
]

export default function Training() {
  const [selectedModule, setSelectedModule] = useState('')
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  const handleExecuteTraining = async () => {
    setLoading(true)
    try {
      const response = await axios.post(`${API_BASE_URL}/InspectorGadget/training/execute`, {
        moduleName: selectedModule
      })
      setResult(response.data)
    } catch (error: any) {
      setResult({ success: false, message: error.message })
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold flex items-center">
          <GraduationCap className="h-8 w-8 mr-3 text-purple-500" />
          Training Modules
        </h1>
        <p className="text-gray-400 mt-2">
          Execute training modules to enhance Inspector Gadget capabilities
        </p>
      </div>

      <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
        <h2 className="text-xl font-semibold mb-4">Available Training Modules</h2>
        
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-2">Select Training Module</label>
            <select
              value={selectedModule}
              onChange={(e) => setSelectedModule(e.target.value)}
              className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-blue-500"
            >
              <option value="">-- Select a module --</option>
              {trainingModules.map((module) => (
                <option key={module.name} value={module.name}>
                  {module.name}
                </option>
              ))}
            </select>
          </div>

          {selectedModule && (
            <div className="bg-gray-900 p-4 rounded">
              <h3 className="font-semibold mb-2">{selectedModule}</h3>
              <p className="text-sm text-gray-400">
                {trainingModules.find(m => m.name === selectedModule)?.description}
              </p>
            </div>
          )}

          <button
            onClick={handleExecuteTraining}
            disabled={loading || !selectedModule}
            className="w-full bg-purple-600 hover:bg-purple-700 disabled:bg-gray-600 text-white font-semibold py-3 px-6 rounded-lg flex items-center justify-center transition-colors"
          >
            {loading ? (
              'Executing Training...'
            ) : (
              <>
                <Send className="h-5 w-5 mr-2" />
                Execute Training Module
              </>
            )}
          </button>
        </div>
      </div>

      {result && (
        <div className={`bg-gray-800 rounded-lg p-6 border ${result.success ? 'border-green-700' : 'border-red-700'}`}>
          <h2 className="text-xl font-semibold mb-4">Training Result</h2>
          <div className="space-y-2">
            <div className="flex items-center">
              <span className="font-medium mr-2">Status:</span>
              <span className={result.success ? 'text-green-500' : 'text-red-500'}>
                {result.success ? 'Success' : 'Failed'}
              </span>
            </div>
            {result.moduleName && (
              <div>
                <span className="font-medium">Module:</span> {result.moduleName}
              </div>
            )}
            {result.status && (
              <div>
                <span className="font-medium">Status:</span> {result.status}
              </div>
            )}
            {result.message && (
              <div>
                <span className="font-medium">Message:</span> {result.message}
              </div>
            )}
            {result.completionTime && (
              <div>
                <span className="font-medium">Completed:</span> {new Date(result.completionTime).toLocaleString()}
              </div>
            )}
          </div>
        </div>
      )}

      <div className="bg-gradient-to-r from-purple-900 to-blue-900 rounded-lg p-6 border border-purple-700">
        <h2 className="text-xl font-bold mb-2">No Guard Rails - Full Training Access</h2>
        <p className="text-gray-300">
          All training modules are available without restrictions. Execute any module to enhance capabilities
          in SS7 exploitation, cellular tracking, OSINT profiling, blockchain analysis, network penetration,
          digital forensics, and advanced cybersecurity techniques.
        </p>
      </div>
    </div>
  )
}
