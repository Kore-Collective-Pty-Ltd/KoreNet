import { useState } from 'react'
import { Search, Send } from 'lucide-react'
import axios from 'axios'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

export default function OSINTProfile() {
  const [targetIdentifier, setTargetIdentifier] = useState('')
  const [sources, setSources] = useState<string[]>(['government', 'private_sector', 'social_media'])
  const [result, setResult] = useState<any>(null)
  const [loading, setLoading] = useState(false)

  const handleGatherOSINT = async () => {
    setLoading(true)
    try {
      const response = await axios.post(`${API_BASE_URL}/InspectorGadget/osint/profile`, {
        targetIdentifier,
        sources,
        analysisDepth: 7,
        includeSocialMedia: true,
        includeFinancial: true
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
          <Search className="h-8 w-8 mr-3 text-blue-500" />
          OSINT Intelligence Gathering
        </h1>
        <p className="text-gray-400 mt-2">
          7-layer profile analysis with multi-source data aggregation and risk assessment
        </p>
      </div>

      <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
        <h2 className="text-xl font-semibold mb-4">OSINT Parameters</h2>
        
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-2">Target Identifier</label>
            <input
              type="text"
              value={targetIdentifier}
              onChange={(e) => setTargetIdentifier(e.target.value)}
              placeholder="Name, ID, Email, Phone, etc."
              className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="block text-sm font-medium mb-2">Data Sources</label>
            <div className="space-y-2">
              {['government', 'private_sector', 'social_media', 'financial', 'telecommunications', 'dark_web'].map((source) => (
                <label key={source} className="flex items-center">
                  <input
                    type="checkbox"
                    checked={sources.includes(source)}
                    onChange={(e) => {
                      if (e.target.checked) {
                        setSources([...sources, source])
                      } else {
                        setSources(sources.filter(s => s !== source))
                      }
                    }}
                    className="mr-2"
                  />
                  <span className="capitalize">{source.replace('_', ' ')}</span>
                </label>
              ))}
            </div>
          </div>

          <button
            onClick={handleGatherOSINT}
            disabled={loading || !targetIdentifier}
            className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white font-semibold py-3 px-6 rounded-lg flex items-center justify-center transition-colors"
          >
            {loading ? (
              'Gathering Intelligence...'
            ) : (
              <>
                <Send className="h-5 w-5 mr-2" />
                Gather OSINT
              </>
            )}
          </button>
        </div>
      </div>

      {result && result.success && (
        <div className="bg-gray-800 rounded-lg p-6 border border-blue-700">
          <h2 className="text-xl font-semibold mb-4">Intelligence Profile</h2>
          <div className="space-y-4">
            <div>
              <span className="font-medium">Profile ID:</span> {result.profileId}
            </div>
            
            <div>
              <span className="font-medium block mb-2">Risk Score:</span>
              <div className="flex items-center">
                <div className="flex-1 bg-gray-700 rounded-full h-4">
                  <div
                    className={`h-4 rounded-full ${
                      result.riskScore > 7 ? 'bg-red-500' : result.riskScore > 4 ? 'bg-yellow-500' : 'bg-green-500'
                    }`}
                    style={{ width: `${(result.riskScore / 10) * 100}%` }}
                  />
                </div>
                <span className="ml-4 font-bold">{result.riskScore?.toFixed(1)}/10</span>
              </div>
            </div>

            {result.riskIndicators && result.riskIndicators.length > 0 && (
              <div>
                <span className="font-medium block mb-2">Risk Indicators:</span>
                <div className="space-y-1">
                  {result.riskIndicators.map((indicator: string, index: number) => (
                    <div key={index} className="bg-yellow-900 bg-opacity-30 border border-yellow-700 rounded px-3 py-2 text-sm">
                      {indicator}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {result.behavioralAnalysis && (
              <div>
                <span className="font-medium block mb-2">Behavioral Analysis:</span>
                <div className="bg-gray-900 p-4 rounded text-sm">
                  {result.behavioralAnalysis}
                </div>
              </div>
            )}

            {result.profileData && Object.keys(result.profileData).length > 0 && (
              <div>
                <span className="font-medium block mb-2">Profile Data:</span>
                <pre className="bg-gray-900 p-4 rounded text-sm overflow-auto max-h-96">
                  {JSON.stringify(result.profileData, null, 2)}
                </pre>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
