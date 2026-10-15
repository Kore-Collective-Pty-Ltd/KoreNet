import { useState } from 'react'
import { LogIn, RefreshCw, Send } from 'lucide-react'
import { benjiiUserHeaders, signInToBenjii } from '../lib/benjiiAuthentication'

const API_BASE = import.meta.env.VITE_API_URL || '/api/v1'

interface Division { divisionId: string; name: string; status: string; commander: string; readinessScore: number; personnelCount: number; activeOperations: string[] }
interface GeneralBenjiiResult {
  success: boolean; operationId: string; status: string; commandStatus: string
  divisions: Division[]; strategicAssessment: string; commandReport: Record<string, string>; overallReadiness: number | null; timestamp: string
  planEvidence?: Record<string, unknown>
}

interface IntegrationSnapshot {
  correlationId: string
  state: string
  components: { name: string; state: string; evidence: Record<string, unknown> | null; source: string }[]
  teamsRoundTripState: string
  observedAt: string
}

export default function GeneralBenjiiIntegration() {
  const [loading, setLoading] = useState(false)
  const [result, setResult] = useState<GeneralBenjiiResult | null>(null)
  const [error, setError] = useState('')
  const [directive, setDirective] = useState('')
  const [snapshot, setSnapshot] = useState<IntegrationSnapshot | null>(null)
  const [refreshing, setRefreshing] = useState(false)
  const [signedIn, setSignedIn] = useState(false)
  const [signingIn, setSigningIn] = useState(false)

  const signIn = async () => {
    setSigningIn(true); setError('')
    try {
      await signInToBenjii()
      setSignedIn(true)
    } catch (failure) {
      setSignedIn(false)
      setError(failure instanceof Error ? failure.message : 'Sign-in failed.')
    } finally { setSigningIn(false) }
  }

  const refreshStatus = async () => {
    if (refreshing) return
    setRefreshing(true); setError(''); setSnapshot(null)
    try {
      const response = await fetch(`${API_BASE}/integration/benjii-prime/status`, {
        headers: await benjiiUserHeaders()
      })
      if (!response.ok) throw new Error(`Integration status unavailable (HTTP ${response.status}).`)
      const payload: unknown = await response.json()
      if (!payload || typeof payload !== 'object') throw new Error('Invalid status response.')
      const status = payload as Partial<IntegrationSnapshot>
      if (typeof status.correlationId !== 'string' || typeof status.state !== 'string'
        || typeof status.teamsRoundTripState !== 'string' || typeof status.observedAt !== 'string'
        || !Array.isArray(status.components) || status.components.some(component => !component
          || typeof component.name !== 'string' || typeof component.state !== 'string' || typeof component.source !== 'string')) {
        throw new Error('Incomplete status response.')
      }
      setSnapshot(status as IntegrationSnapshot)
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Status request failed.')
    } finally { setRefreshing(false) }
  }

  const handleExecute = async () => {
    if (!directive.trim() || loading) return
    setLoading(true); setError(''); setResult(null)
    try {
      const resp = await fetch(`${API_BASE}/integration/benjii-prime/plan`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', ...await benjiiUserHeaders() },
        body: JSON.stringify({ directive, divisions: [], parameters: {} })
      })
      if (!resp.ok) {
        throw new Error(resp.status === 401 || resp.status === 403
          ? 'Authentication or integration authorization is required.'
          : `Benjii Prime integration unavailable (HTTP ${resp.status}).`)
      }
      const payload: unknown = await resp.json()
      if (!payload || typeof payload !== 'object') throw new Error('Invalid integration response.')
      const response = payload as Partial<GeneralBenjiiResult>
      if (typeof response.success !== 'boolean' || typeof response.commandStatus !== 'string'
        || !Array.isArray(response.divisions) || !response.commandReport
        || typeof response.commandReport !== 'object'
        || (response.overallReadiness !== null && typeof response.overallReadiness !== 'number')) {
        throw new Error('Incomplete integration response.')
      }
      if (!response.success) throw new Error('Benjii Prime did not accept the directive.')
      setResult(response as GeneralBenjiiResult)
    } catch (e) { setError(e instanceof Error ? e.message : 'Failed') } finally { setLoading(false) }
  }

  const sc = (s: string) => s === 'active' || s === 'operational' || s === 'ready' ? 'text-green-400' : s === 'standby' || s === 'mobilizing' ? 'text-yellow-400' : 'text-red-400'

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold">Benjii Prime</h1>
        <button type="button" onClick={signIn} disabled={signingIn} title="Sign in with Microsoft Entra"
          className="inline-flex items-center gap-2 rounded px-3 py-2 bg-gray-700 disabled:opacity-50">
          <LogIn size={16} aria-hidden="true" />{signingIn ? 'Signing In...' : signedIn ? 'Change Account' : 'Sign In'}
        </button>
        <button type="button" onClick={refreshStatus} disabled={refreshing || !signedIn} title="Refresh integration status"
          className="inline-flex items-center gap-2 rounded px-3 py-2 bg-gray-700 disabled:opacity-50">
          <RefreshCw size={16} aria-hidden="true" />{refreshing ? 'Refreshing...' : 'Refresh Status'}
        </button>
      </div>
      {snapshot && (
        <section className="space-y-3" aria-label="Benjii integration observations">
          <div className="flex flex-wrap gap-4 text-sm text-gray-300">
            <span>Snapshot: {snapshot.state}</span>
            <span>Teams round trip: {snapshot.teamsRoundTripState}</span>
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            {snapshot.components.map(component => (
              <details key={component.name} className="min-w-0 rounded-lg bg-gray-800 p-4">
                <summary className="cursor-pointer text-sm font-medium break-words">{component.name}: {component.state}</summary>
                <p className="mt-2 text-xs text-gray-400 break-all">{component.source}</p>
                <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap break-all text-xs text-gray-300">{JSON.stringify(component.evidence, null, 2)}</pre>
              </details>
            ))}
          </div>
          <div className="text-xs text-gray-400 break-all">{snapshot.correlationId} | {snapshot.observedAt}</div>
        </section>
      )}
      <div className="bg-gray-800 rounded-lg p-6 space-y-4">
        <div>
          <label className="block text-sm text-gray-300 mb-1">Directive</label>
          <input type="text" value={directive} onChange={e => setDirective(e.target.value)} className="w-full bg-gray-700 border border-gray-600 rounded px-3 py-2 text-white" placeholder="Strategic directive" />
        </div>
        <button onClick={handleExecute} disabled={loading || !signedIn || !directive.trim()} className="inline-flex items-center gap-2 bg-amber-600 hover:bg-amber-700 disabled:opacity-50 px-6 py-2 rounded font-medium">
          <Send size={16} aria-hidden="true" />{loading ? 'Planning...' : 'Create Shadow Plan'}
        </button>
      </div>
      {error && <div role="alert" className="bg-red-900/50 border border-red-700 rounded-lg p-4 text-red-300">{error}</div>}
      {result && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Command Status</div><div className={`text-lg font-bold ${sc(result.commandStatus)}`}>{result.commandStatus}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Divisions</div><div className="text-lg font-bold">{result.divisions.length}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Overall Readiness</div><div className="text-lg font-bold">{result.overallReadiness === null ? 'Not measured' : `${(result.overallReadiness * 100).toFixed(0)}%`}</div></div>
            <div className="bg-gray-800 rounded-lg p-4"><div className="text-sm text-gray-400">Execution</div><div className="text-lg font-bold">Not executed</div></div>
          </div>
          {result.strategicAssessment && <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-2">Strategic Assessment</h3><p className="text-gray-300">{result.strategicAssessment}</p></div>}
          {result.divisions.length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Divisions</h3>
              <div className="space-y-2">{result.divisions.map((d, i) => (
                <div key={i} className="bg-gray-700 rounded p-3">
                  <div className="flex justify-between items-center mb-2">
                    <div><span className="font-medium">{d.name}</span> <span className="text-sm text-gray-400">({d.divisionId}) | Cmd: {d.commander}</span></div>
                    <div className="flex items-center space-x-3">
                      <span className="text-sm text-gray-400">{d.personnelCount} personnel</span>
                      <span className="text-sm text-gray-400">Ready: {(d.readinessScore * 100).toFixed(0)}%</span>
                      <span className={`font-medium ${sc(d.status)}`}>{d.status}</span>
                    </div>
                  </div>
                  {d.activeOperations.length > 0 && <div className="flex flex-wrap gap-1">{d.activeOperations.map((op, j) => (
                    <span key={j} className="bg-amber-900/30 text-amber-300 px-2 py-0.5 rounded text-xs">{op}</span>
                  ))}</div>}
                </div>
              ))}</div>
            </div>
          )}
          {Object.keys(result.commandReport).length > 0 && (
            <div className="bg-gray-800 rounded-lg p-4"><h3 className="text-lg font-semibold mb-3">Command Report</h3>
              <div className="space-y-1">{Object.entries(result.commandReport).map(([k, v]) => (
                <div key={k} className="text-sm"><span className="text-gray-400">{k}:</span> <span>{v}</span></div>
              ))}</div>
            </div>
          )}
          {result.planEvidence && <details className="border-t border-gray-700 pt-3">
            <summary className="cursor-pointer text-sm font-medium">Plan Evidence</summary>
            <pre className="mt-3 max-h-96 overflow-auto whitespace-pre-wrap break-all text-xs">{JSON.stringify(result.planEvidence, null, 2)}</pre>
          </details>}
          <div className="text-sm text-gray-500">Operation: {result.operationId} | {result.timestamp}</div>
        </div>
      )}
    </div>
  )
}
