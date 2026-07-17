import { useState } from 'react'
import { Search, Send, Users, Activity, BarChart3, Clock } from 'lucide-react'
import { securityApiCall, DEFAULT_SECURITY_CONFIG } from '../lib/lickSecurity'

const API_BASE_URL = import.meta.env.VITE_API_URL || 'https://gadget.korenet.cloud/api/v1'

interface AgentResult {
  agentId: string
  agentType: string
  status: string
  confidence: number
  findings: Record<string, string>
  indicators: string[]
  startedAt: string
  completedAt: string
  summary: string
}

interface MultiAgentResult {
  success: boolean
  operationId: string
  targetIdentifier: string
  agentResults: AgentResult[]
  aggregatedProfile: { success: boolean; profileData: Record<string, string>; riskIndicators: string[] }
  aggregatedRisk: { riskScore: number; riskLevel: string; riskFactors: string[] }
  aggregatedBehavior: { summary: string; behavioralPatterns: Record<string, number>; predictions: string[] }
  overallConfidence: number
  status: string
  totalAgentsDeployed: number
  agentsCompleted: number
  elapsedTime: string
}

interface SingleResult {
  success: boolean
  profileId?: string
  riskScore?: number
  riskIndicators?: string[]
  behavioralAnalysis?: string
  profileData?: Record<string, string>
  message?: string
}

export default function OSINTProfile() {
  const [targetIdentifier, setTargetIdentifier] = useState('')
  const [sources, setSources] = useState<string[]>(['government', 'private_sector', 'social_media'])
  const [singleResult, setSingleResult] = useState<SingleResult | null>(null)
  const [multiResult, setMultiResult] = useState<MultiAgentResult | null>(null)
  const [loading, setLoading] = useState(false)
  const [mode, setMode] = useState<'single' | 'multi'>('multi')
  const [agentTypes, setAgentTypes] = useState<string[]>(['ProfileAgent', 'RiskAgent', 'BehaviorAgent', 'NetworkAgent', 'FinancialAgent', 'DarkWebAgent', 'TelecomAgent'])
  const [activeTab, setActiveTab] = useState<'agents' | 'profile' | 'risk' | 'behavior'>('agents')

  const allAgentTypes = ['ProfileAgent', 'RiskAgent', 'BehaviorAgent', 'NetworkAgent', 'FinancialAgent', 'DarkWebAgent', 'TelecomAgent']

  const handleSingleOSINT = async () => {
    setLoading(true)
    try {
      const response = await securityApiCall<SingleResult>(
        API_BASE_URL,
        'InspectorGadget/osint/profile',
        { targetIdentifier, sources, analysisDepth: 7, includeSocialMedia: true, includeFinancial: true },
        { ...DEFAULT_SECURITY_CONFIG, variant: 'omniView', uvMode: 'expert' }
      )
      setSingleResult(response.data)
    } catch (error: unknown) {
      const err = error as { message?: string }
      setSingleResult({ success: false, message: err.message })
    } finally { setLoading(false) }
  }

  const handleMultiAgent = async () => {
    setLoading(true)
    try {
      const response = await securityApiCall<MultiAgentResult>(
        API_BASE_URL,
        'InspectorGadget/osint/multi-agent',
        { targetIdentifier, sources, agentTypes, analysisDepth: 7 },
        { ...DEFAULT_SECURITY_CONFIG, variant: 'omegaUltraPrimeInfinity', uvMode: 'military' }
      )
      setMultiResult(response.data)
      setActiveTab('agents')
    } catch (error: unknown) {
      const err = error as { message?: string }
      setMultiResult({ success: false, operationId: '', targetIdentifier, agentResults: [], aggregatedProfile: { success: false, profileData: {}, riskIndicators: [] }, aggregatedRisk: { riskScore: 0, riskLevel: 'Unknown', riskFactors: [] }, aggregatedBehavior: { summary: err.message || 'Failed', behavioralPatterns: {}, predictions: [] }, overallConfidence: 0, status: 'Failed', totalAgentsDeployed: 0, agentsCompleted: 0, elapsedTime: '0' })
    } finally { setLoading(false) }
  }

  const statusColor = (status: string) => status === 'Completed' ? 'text-green-400' : status === 'Failed' ? 'text-red-400' : 'text-yellow-400'

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-3xl font-bold flex items-center"><Search className="h-8 w-8 mr-3 text-blue-500" />OSINT Intelligence Gathering</h1>
        <p className="text-gray-400 mt-2">Multi-agent parallel intelligence gathering with 7-layer profile analysis and risk assessment</p>
      </div>

      <div className="flex space-x-2 mb-4">
        <button onClick={() => setMode('single')} className={`px-4 py-2 rounded-lg text-sm font-medium ${mode === 'single' ? 'bg-gray-600 text-white' : 'bg-gray-800 text-gray-400 hover:bg-gray-700'}`}>Single Profile</button>
        <button onClick={() => setMode('multi')} className={`px-4 py-2 rounded-lg text-sm font-medium ${mode === 'multi' ? 'bg-blue-600 text-white' : 'bg-gray-800 text-gray-400 hover:bg-gray-700'}`}>Multi-Agent OSINT</button>
      </div>

      <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
        <h2 className="text-xl font-semibold mb-4">OSINT Parameters</h2>
        <div className="space-y-4">
          <div>
            <label className="block text-sm font-medium mb-2">Target Identifier</label>
            <input type="text" value={targetIdentifier} onChange={(e) => setTargetIdentifier(e.target.value)} placeholder="Name, ID, Email, Phone, etc." className="w-full bg-gray-700 border border-gray-600 rounded-lg px-4 py-2 focus:outline-none focus:border-blue-500" />
          </div>
          <div>
            <label className="block text-sm font-medium mb-2">Data Sources</label>
            <div className="flex flex-wrap gap-3">
              {['government', 'private_sector', 'social_media', 'financial', 'telecommunications', 'dark_web'].map((source) => (
                <label key={source} className="flex items-center">
                  <input type="checkbox" checked={sources.includes(source)} onChange={(e) => e.target.checked ? setSources([...sources, source]) : setSources(sources.filter(s => s !== source))} className="mr-2" />
                  <span className="capitalize text-sm">{source.replace('_', ' ')}</span>
                </label>
              ))}
            </div>
          </div>

          {mode === 'multi' && (
            <div>
              <label className="block text-sm font-medium mb-2">Agent Types</label>
              <div className="flex flex-wrap gap-2">
                {allAgentTypes.map((agent) => (
                  <button key={agent} onClick={() => agentTypes.includes(agent) ? setAgentTypes(agentTypes.filter(a => a !== agent)) : setAgentTypes([...agentTypes, agent])}
                    className={`px-3 py-1 rounded text-sm font-medium border ${agentTypes.includes(agent) ? 'bg-blue-600 border-blue-500 text-white' : 'bg-gray-700 border-gray-600 text-gray-400 hover:bg-gray-600'}`}>{agent.replace('Agent', '')}</button>
                ))}
              </div>
            </div>
          )}

          <button onClick={mode === 'single' ? handleSingleOSINT : handleMultiAgent} disabled={loading || !targetIdentifier}
            className="w-full bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 text-white font-semibold py-3 px-6 rounded-lg flex items-center justify-center transition-colors">
            {loading ? 'Gathering Intelligence...' : (<><Send className="h-5 w-5 mr-2" />{mode === 'single' ? 'Gather OSINT' : 'Deploy Multi-Agent OSINT'}</>)}
          </button>
        </div>
      </div>

      {mode === 'single' && singleResult && singleResult.success && (
        <div className="bg-gray-800 rounded-lg p-6 border border-blue-700">
          <h2 className="text-xl font-semibold mb-4">Intelligence Profile</h2>
          <div className="space-y-4">
            <div><span className="font-medium">Profile ID:</span> {singleResult.profileId}</div>
            {singleResult.riskScore !== undefined && (
              <div>
                <span className="font-medium block mb-2">Risk Score:</span>
                <div className="flex items-center">
                  <div className="flex-1 bg-gray-700 rounded-full h-4">
                    <div className={`h-4 rounded-full ${singleResult.riskScore > 7 ? 'bg-red-500' : singleResult.riskScore > 4 ? 'bg-yellow-500' : 'bg-green-500'}`} style={{ width: `${(singleResult.riskScore / 10) * 100}%` }} />
                  </div>
                  <span className="ml-4 font-bold">{singleResult.riskScore?.toFixed(1)}/10</span>
                </div>
              </div>
            )}
            {singleResult.riskIndicators && singleResult.riskIndicators.length > 0 && (
              <div><span className="font-medium block mb-2">Risk Indicators:</span>{singleResult.riskIndicators.map((indicator, index) => (<div key={index} className="bg-yellow-900 bg-opacity-30 border border-yellow-700 rounded px-3 py-2 text-sm mb-1">{indicator}</div>))}</div>
            )}
            {singleResult.behavioralAnalysis && (<div><span className="font-medium block mb-2">Behavioral Analysis:</span><div className="bg-gray-900 p-4 rounded text-sm">{singleResult.behavioralAnalysis}</div></div>)}
            {singleResult.profileData && Object.keys(singleResult.profileData).length > 0 && (<div><span className="font-medium block mb-2">Profile Data:</span><pre className="bg-gray-900 p-4 rounded text-sm overflow-auto max-h-96">{JSON.stringify(singleResult.profileData, null, 2)}</pre></div>)}
          </div>
        </div>
      )}

      {mode === 'multi' && multiResult && (
        <>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="flex items-center text-sm text-gray-400 mb-1"><Users className="h-4 w-4 mr-1" />Agents Deployed</div>
              <div className="text-2xl font-bold">{multiResult.totalAgentsDeployed}</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="flex items-center text-sm text-gray-400 mb-1"><Activity className="h-4 w-4 mr-1" />Completed</div>
              <div className="text-2xl font-bold text-green-400">{multiResult.agentsCompleted}</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="flex items-center text-sm text-gray-400 mb-1"><BarChart3 className="h-4 w-4 mr-1" />Confidence</div>
              <div className="text-2xl font-bold">{(multiResult.overallConfidence * 100).toFixed(0)}%</div>
            </div>
            <div className="bg-gray-800 rounded-lg p-4 border border-gray-700">
              <div className="flex items-center text-sm text-gray-400 mb-1"><Clock className="h-4 w-4 mr-1" />Elapsed</div>
              <div className="text-2xl font-bold">{multiResult.elapsedTime}</div>
            </div>
          </div>

          <div className="flex space-x-2 border-b border-gray-700 pb-2">
            {(['agents', 'profile', 'risk', 'behavior'] as const).map(tab => (
              <button key={tab} onClick={() => setActiveTab(tab)} className={`px-4 py-2 rounded-t-lg text-sm font-medium ${activeTab === tab ? 'bg-gray-700 text-white' : 'text-gray-400 hover:text-white'}`}>
                {tab === 'agents' ? 'Agent Results' : tab === 'profile' ? 'Aggregated Profile' : tab === 'risk' ? 'Risk Assessment' : 'Behavior Analysis'}
              </button>
            ))}
          </div>

          {activeTab === 'agents' && (
            <div className="space-y-3">
              {multiResult.agentResults.map((agent, i) => (
                <div key={i} className="bg-gray-800 rounded-lg p-4 border border-gray-700">
                  <div className="flex items-center justify-between mb-3">
                    <div className="flex items-center">
                      <span className="font-medium">{agent.agentType.replace('Agent', ' Agent')}</span>
                      <span className="text-xs text-gray-500 ml-2 font-mono">{agent.agentId}</span>
                    </div>
                    <div className="flex items-center space-x-3">
                      <span className="text-sm">{(agent.confidence * 100).toFixed(0)}%</span>
                      <span className={`text-sm font-medium ${statusColor(agent.status)}`}>{agent.status}</span>
                    </div>
                  </div>
                  <p className="text-sm text-gray-400 mb-2">{agent.summary}</p>
                  {agent.indicators.length > 0 && (
                    <div className="flex flex-wrap gap-1 mb-2">{agent.indicators.map((ind, j) => (<span key={j} className="bg-blue-900/30 border border-blue-700 rounded px-2 py-0.5 text-xs">{ind}</span>))}</div>
                  )}
                  {Object.keys(agent.findings).length > 0 && (
                    <details className="text-sm"><summary className="cursor-pointer text-gray-400 hover:text-white">Findings ({Object.keys(agent.findings).length})</summary>
                      <div className="mt-2 grid grid-cols-2 gap-2">{Object.entries(agent.findings).map(([k, v]) => (<div key={k} className="bg-gray-900 rounded px-3 py-2"><span className="text-xs text-gray-400">{k}</span><div className="font-mono text-sm">{v}</div></div>))}</div>
                    </details>
                  )}
                </div>
              ))}
            </div>
          )}

          {activeTab === 'profile' && multiResult.aggregatedProfile && (
            <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
              <h2 className="text-xl font-semibold mb-4">Aggregated Profile</h2>
              {multiResult.aggregatedProfile.riskIndicators.length > 0 && (
                <div className="mb-4"><h3 className="font-medium mb-2 text-sm text-gray-400">Risk Indicators</h3>{multiResult.aggregatedProfile.riskIndicators.map((ind, i) => (<div key={i} className="bg-yellow-900/30 border border-yellow-700 rounded px-3 py-2 text-sm mb-1">{ind}</div>))}</div>
              )}
              {Object.keys(multiResult.aggregatedProfile.profileData).length > 0 && (<pre className="bg-gray-900 p-4 rounded text-sm overflow-auto max-h-96">{JSON.stringify(multiResult.aggregatedProfile.profileData, null, 2)}</pre>)}
            </div>
          )}

          {activeTab === 'risk' && multiResult.aggregatedRisk && (
            <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
              <h2 className="text-xl font-semibold mb-4">Risk Assessment</h2>
              <div className="grid grid-cols-2 gap-4 mb-4">
                <div className="bg-gray-900 rounded p-4">
                  <span className="text-xs text-gray-400 block">Risk Score</span>
                  <div className="flex items-center mt-1">
                    <div className="flex-1 bg-gray-700 rounded-full h-3"><div className={`h-3 rounded-full ${multiResult.aggregatedRisk.riskScore > 7 ? 'bg-red-500' : multiResult.aggregatedRisk.riskScore > 4 ? 'bg-yellow-500' : 'bg-green-500'}`} style={{ width: `${(multiResult.aggregatedRisk.riskScore / 10) * 100}%` }} /></div>
                    <span className="ml-3 font-bold">{multiResult.aggregatedRisk.riskScore.toFixed(1)}/10</span>
                  </div>
                </div>
                <div className="bg-gray-900 rounded p-4"><span className="text-xs text-gray-400 block">Risk Level</span><span className={`text-xl font-bold ${multiResult.aggregatedRisk.riskLevel === 'High' ? 'text-red-400' : multiResult.aggregatedRisk.riskLevel === 'Medium' ? 'text-yellow-400' : 'text-green-400'}`}>{multiResult.aggregatedRisk.riskLevel}</span></div>
              </div>
              {multiResult.aggregatedRisk.riskFactors.length > 0 && (<div><h3 className="font-medium mb-2 text-sm text-gray-400">Risk Factors</h3>{multiResult.aggregatedRisk.riskFactors.map((f, i) => (<div key={i} className="bg-red-900/20 border border-red-800 rounded px-3 py-2 text-sm mb-1">{f}</div>))}</div>)}
            </div>
          )}

          {activeTab === 'behavior' && multiResult.aggregatedBehavior && (
            <div className="bg-gray-800 rounded-lg p-6 border border-gray-700">
              <h2 className="text-xl font-semibold mb-4">Behavior Analysis</h2>
              <div className="bg-gray-900 rounded p-4 mb-4"><p className="text-sm">{multiResult.aggregatedBehavior.summary}</p></div>
              {Object.keys(multiResult.aggregatedBehavior.behavioralPatterns).length > 0 && (
                <div className="mb-4"><h3 className="font-medium mb-2 text-sm text-gray-400">Behavioral Patterns</h3><div className="grid grid-cols-2 md:grid-cols-3 gap-3">{Object.entries(multiResult.aggregatedBehavior.behavioralPatterns).map(([k, v]) => (<div key={k} className="bg-gray-900 rounded p-3"><span className="text-xs text-gray-400 block">{k}</span><div className="flex items-center mt-1"><div className="flex-1 bg-gray-700 rounded-full h-2"><div className="bg-blue-500 h-2 rounded-full" style={{ width: `${v * 100}%` }} /></div><span className="ml-2 text-sm">{(v * 100).toFixed(0)}%</span></div></div>))}</div></div>
              )}
              {multiResult.aggregatedBehavior.predictions.length > 0 && (<div><h3 className="font-medium mb-2 text-sm text-gray-400">Predictions</h3>{multiResult.aggregatedBehavior.predictions.map((p, i) => (<div key={i} className="bg-purple-900/20 border border-purple-800 rounded px-3 py-2 text-sm mb-1">{p}</div>))}</div>)}
            </div>
          )}
        </>
      )}
    </div>
  )
}
