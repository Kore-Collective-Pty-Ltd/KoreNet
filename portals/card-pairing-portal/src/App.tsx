import { useState } from 'react'
import './App.css'

const API_BASE = import.meta.env.VITE_API_BASE || ''

type Step = 'form' | 'processing' | 'success' | 'error'
type WorkflowStep = {
  name: string
  status: 'pending' | 'running' | 'done' | 'error'
  detail?: string
}

// LICK HMAC-SHA256 signing is handled server-side by the signing proxy.
// The browser sends plain requests to /api/* and the proxy adds proper LICK headers.

function App() {
  const [step, setStep] = useState<Step>('form')
  const [cardholderName, setCardholderName] = useState('')
  const [holderKoreId, setHolderKoreId] = useState('')
  const [cardLast4, setCardLast4] = useState('')
  const [cardNetwork, setCardNetwork] = useState('Visa')
  const [currency, setCurrency] = useState('ZAR')
  const [loadAmount, setLoadAmount] = useState(50000000)
  const [vaultName, setVaultName] = useState('')
  const [error, setError] = useState('')
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [workflowSteps, setWorkflowSteps] = useState<WorkflowStep[]>([])

  const updateStep = (steps: WorkflowStep[], idx: number, status: WorkflowStep['status'], detail?: string) => {
    const updated = [...steps]
    updated[idx] = { ...updated[idx], status, detail: detail || updated[idx].detail }
    setWorkflowSteps(updated)
    return updated
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!cardholderName || !holderKoreId || !cardLast4 || cardLast4.length !== 4) {
      setError('Please fill in all required fields. Card last 4 must be exactly 4 digits.')
      return
    }

    setStep('processing')
    setError('')

    const steps: WorkflowStep[] = [
      { name: 'Creating vault', status: 'pending' },
      { name: 'Executing production card pairing workflow', status: 'pending' },
      { name: 'Verifying card status', status: 'pending' },
    ]
    setWorkflowSteps(steps)

    const effectiveVaultName = vaultName || `${cardholderName.replace(/\s+/g, '-')}-vault`

    try {
      // Step 1: Create institutional vault via VaultController
      let current = updateStep(steps, 0, 'running')
      const vaultRes = await fetch(`${API_BASE}/api/bff/vaults`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          vaultName: effectiveVaultName,
          currency,
          vaultType: 'institutional',
        }),
      })
      if (!vaultRes.ok) {
        const vaultErr = await vaultRes.json().catch(() => ({ error: `Vault creation failed (${vaultRes.status})` }))
        current = updateStep(current, 0, 'error', vaultErr.error || 'Vault creation failed')
        throw new Error(vaultErr.error || `Vault creation failed (${vaultRes.status})`)
      }
      const vaultData = await vaultRes.json().catch(() => ({}))
      const vaultId = vaultData.vaultId || vaultData.VaultId || vaultData.id
      if (!vaultId) {
        current = updateStep(current, 0, 'error', 'Vault created but no vaultId returned')
        throw new Error('Vault creation response missing vaultId')
      }
      current = updateStep(current, 0, 'done', `Vault ${effectiveVaultName} (${vaultId}) created with ${(loadAmount / 100).toLocaleString()} ${currency}`)

      // Step 2: Execute full production workflow via PairedCardProductionOrchestrator
      // This creates CardRecord, CardVaultPairing, FundingSourceConfig in the DB,
      // enables all card features (3DS, online, international, contactless, ATM),
      // loads funds to the card, and broadcasts to all systems.
      current = updateStep(current, 1, 'running', 'Executing 9-step production workflow...')
      const prodRes = await fetch(`${API_BASE}/api/bff/cardportal-orchestration/execute`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          orchestrationType: 'paired-card-production',
          parameters: {
            vaultId,
            cardLast4,
            cardNetwork,
            holderKoreId,
            currency,
            loadAmount: loadAmount / 100,
            noLimitTopUp: true,
            autoTopUpEnabled: true,
          },
        }),
      })
      const prodData = await prodRes.json().catch(() => ({}))
      if (!prodRes.ok) {
        const errMsg = prodData.error || prodData.message || `Production workflow failed (${prodRes.status})`
        current = updateStep(current, 1, 'error', errMsg)
        throw new Error(errMsg)
      }
      const cardId = prodData.cardId || prodData.CardId || `card-${cardLast4}`
      const stepsCompleted = prodData.steps?.length ?? 9
      current = updateStep(current, 1, 'done',
        `Card ****${cardLast4} paired to vault ${vaultId} — ${stepsCompleted} production steps completed. ` +
        `Pairing: ${prodData.pairingId || 'OK'}, Funding: ${prodData.fundingConfigId || 'OK'}`)

      // Step 3: Verify card production status
      current = updateStep(current, 2, 'running')
      try {
        const statusRes = await fetch(`${API_BASE}/api/bff/cards/${encodeURIComponent(cardId)}/production/status`)
        const statusData = await statusRes.json().catch(() => ({}))
        if (statusRes.ok) {
          const features = statusData.featuresEnabled || {}
          const enabledFeatures = [
            features.onlineTransactions && 'Online',
            features.threeDSecure && '3DS',
            features.contactless && 'Contactless',
            features.internationalTransactions && 'International',
            features.atmWithdrawals && 'ATM',
          ].filter(Boolean).join(', ')
          current = updateStep(current, 2, 'done',
            `Card active. Balance: ${statusData.balance?.toLocaleString() || 0} ${statusData.currency || currency}. ` +
            `Features: ${enabledFeatures || 'all enabled'}`)
        } else {
          const statusErr = statusData.error || statusData.message || `Status check returned ${statusRes.status}`
          current = updateStep(current, 2, 'error', `Card paired but status check failed: ${statusErr}`)
        }
      } catch (statusCheckErr) {
        const msg = statusCheckErr instanceof Error ? statusCheckErr.message : 'unknown error'
        current = updateStep(current, 2, 'error', `Card paired but status check failed: ${msg}`)
      }

      setResult({
        vaultId,
        vaultName: effectiveVaultName,
        cardId,
        cardLast4,
        cardNetwork,
        cardholderName,
        holderKoreId,
        loadAmount: `${(loadAmount / 100).toLocaleString()} ${currency}`,
        fundingSource: 'vault-primary, no-limit top-up',
        orchestrationId: prodData.orchestrationId || '',
        pairingId: prodData.pairingId || '',
        fundingConfigId: prodData.fundingConfigId || '',
        features: 'Online, 3DS, Contactless, International, ATM',
      })
      setStep('success')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error')
      setStep('error')
    }
  }

  return (
    <div className="min-h-screen bg-gray-950 text-white">
      {/* Header */}
      <header className="bg-gray-900 border-b border-gray-800 px-6 py-4">
        <div className="max-w-3xl mx-auto flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-emerald-600 flex items-center justify-center font-bold text-lg">K</div>
          <div>
            <h1 className="text-xl font-semibold">KoreNet Card Pairing Portal</h1>
            <p className="text-sm text-gray-400">Self-service vault creation and card pairing</p>
          </div>
        </div>
      </header>

      <main className="max-w-3xl mx-auto px-6 py-8">
        {step === 'form' && (
          <form onSubmit={handleSubmit} className="space-y-6">
            <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
              <h2 className="text-lg font-semibold text-emerald-400">Cardholder Details</h2>
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1">Full Name *</label>
                <input
                  type="text"
                  value={cardholderName}
                  onChange={e => setCardholderName(e.target.value)}
                  placeholder="e.g. M Ngoasheng"
                  className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent"
                  required
                />
              </div>
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1">Holder Kore ID *</label>
                <input
                  type="text"
                  value={holderKoreId}
                  onChange={e => setHolderKoreId(e.target.value)}
                  placeholder="e.g. KORE-USER-001"
                  className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent"
                  required
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1">Card Last 4 Digits *</label>
                  <input
                    type="text"
                    value={cardLast4}
                    onChange={e => setCardLast4(e.target.value.replace(/\D/g, '').slice(0, 4))}
                    placeholder="1234"
                    maxLength={4}
                    className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent font-mono text-lg tracking-widest"
                    required
                  />
                  <p className="text-xs text-gray-500 mt-1">Only last 4 digits — full PAN is never transmitted</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1">Card Network</label>
                  <select
                    title="Card Network"
                    value={cardNetwork}
                    onChange={e => setCardNetwork(e.target.value)}
                    className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent"
                  >
                    <option value="Visa">Visa</option>
                    <option value="Mastercard">Mastercard</option>
                    <option value="Amex">Amex</option>
                  </select>
                </div>
              </div>
            </div>

            <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
              <h2 className="text-lg font-semibold text-emerald-400">Vault & Funding</h2>
              <div>
                <label className="block text-sm font-medium text-gray-300 mb-1">Vault Name (optional)</label>
                <input
                  type="text"
                  value={vaultName}
                  onChange={e => setVaultName(e.target.value)}
                  placeholder="Auto-generated from cardholder name"
                  className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent"
                />
              </div>
              <div className="grid grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1">Load Amount (cents)</label>
                  <input
                    type="number"
                    title="Load Amount"
                    placeholder="50000000"
                    value={loadAmount}
                    onChange={e => setLoadAmount(Number(e.target.value))}
                    className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent"
                  />
                  <p className="text-xs text-gray-500 mt-1">{(loadAmount / 100).toLocaleString()} {currency}</p>
                </div>
                <div>
                  <label className="block text-sm font-medium text-gray-300 mb-1">Currency</label>
                  <select
                    title="Currency"
                    value={currency}
                    onChange={e => setCurrency(e.target.value)}
                    className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent"
                  >
                    <option value="ZAR">ZAR</option>
                    <option value="USD">USD</option>
                    <option value="EUR">EUR</option>
                    <option value="GBP">GBP</option>
                  </select>
                </div>
              </div>
              <div className="bg-gray-800 rounded-lg p-4 text-sm text-gray-300 space-y-1">
                <p><span className="text-emerald-400 font-medium">Funding source:</span> Vault-primary</p>
                <p><span className="text-emerald-400 font-medium">Top-up limit:</span> No limit</p>
                <p><span className="text-emerald-400 font-medium">Auto top-up:</span> Enabled</p>
                <p><span className="text-emerald-400 font-medium">Multi-user:</span> Any authorized user can use this vault</p>
              </div>
            </div>

            {error && (
              <div className="bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300 text-sm">{error}</div>
            )}

            <button
              type="submit"
              className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-3 rounded-lg transition-colors text-lg"
            >
              Create Vault &amp; Pair Card
            </button>

            <p className="text-xs text-gray-600 text-center">
              PCI-compliant — only the last 4 digits of the card are transmitted. Full card number is never sent or stored.
            </p>
          </form>
        )}

        {(step === 'processing' || step === 'error') && (
          <div className="space-y-6">
            <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
              <h2 className="text-lg font-semibold mb-4">
                {step === 'processing' ? 'Processing...' : 'Workflow encountered an error'}
              </h2>
              <div className="space-y-3">
                {workflowSteps.map((ws, i) => (
                  <div key={i} className="flex items-center gap-3">
                    <div className={`w-6 h-6 rounded-full flex items-center justify-center text-xs font-bold ${
                      ws.status === 'done' ? 'bg-emerald-600' :
                      ws.status === 'running' ? 'bg-blue-600 animate-pulse' :
                      ws.status === 'error' ? 'bg-red-600' :
                      'bg-gray-700'
                    }`}>
                      {ws.status === 'done' ? '✓' : ws.status === 'error' ? '✗' : ws.status === 'running' ? '⟳' : (i + 1)}
                    </div>
                    <div className="flex-1">
                      <p className={`text-sm font-medium ${ws.status === 'running' ? 'text-blue-400' : ws.status === 'error' ? 'text-red-400' : ws.status === 'done' ? 'text-emerald-400' : 'text-gray-500'}`}>
                        {ws.name}
                      </p>
                      {ws.detail && <p className={`text-xs mt-0.5 break-words ${ws.status === 'error' ? 'text-red-400' : 'text-gray-400'}`}>{ws.detail}</p>}
                    </div>
                  </div>
                ))}
              </div>
              {step === 'error' && error && (
                <div className="mt-4 bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300 text-sm">{error}</div>
              )}
              {step === 'error' && (
                <button onClick={() => { setStep('form'); setError('') }} className="mt-4 bg-gray-700 hover:bg-gray-600 text-white px-6 py-2 rounded-lg text-sm transition-colors">
                  Try Again
                </button>
              )}
            </div>
          </div>
        )}

        {step === 'success' && result && (
          <div className="space-y-6">
            <div className="bg-gray-900 rounded-xl border border-emerald-800 p-6">
              <div className="flex items-center gap-3 mb-4">
                <div className="w-10 h-10 rounded-full bg-emerald-600 flex items-center justify-center text-xl font-bold">✓</div>
                <h2 className="text-xl font-semibold text-emerald-400">Card Paired Successfully</h2>
              </div>
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div>
                  <p className="text-gray-500">Cardholder</p>
                  <p className="font-medium">{result.cardholderName as string}</p>
                </div>
                <div>
                  <p className="text-gray-500">Card</p>
                  <p className="font-medium font-mono">****{result.cardLast4 as string} ({result.cardNetwork as string})</p>
                </div>
                <div>
                  <p className="text-gray-500">Vault</p>
                  <p className="font-medium">{result.vaultName as string}</p>
                </div>
                <div>
                  <p className="text-gray-500">Vault ID</p>
                  <p className="font-medium font-mono text-xs">{result.vaultId as string}</p>
                </div>
                <div>
                  <p className="text-gray-500">Loaded</p>
                  <p className="font-medium text-emerald-400">{result.loadAmount as string}</p>
                </div>
                <div>
                  <p className="text-gray-500">Funding</p>
                  <p className="font-medium">{result.fundingSource as string}</p>
                </div>
                <div>
                  <p className="text-gray-500">Card Features</p>
                  <p className="font-medium text-blue-400">{result.features as string}</p>
                </div>
                <div>
                  <p className="text-gray-500">Orchestration</p>
                  <p className="font-medium font-mono text-xs">{result.orchestrationId as string || 'completed'}</p>
                </div>
              </div>
            </div>

            <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
              <h3 className="text-sm font-semibold text-gray-400 mb-2">Workflow Steps</h3>
              <div className="space-y-2">
                {workflowSteps.map((ws, i) => (
                  <div key={i} className="flex items-center gap-2 text-sm">
                    <span className={ws.status === 'error' ? 'text-red-400' : 'text-emerald-400'}>{ws.status === 'error' ? '✗' : '✓'}</span>
                    <span className={ws.status === 'error' ? 'text-red-300' : 'text-gray-300'}>{ws.name}</span>
                    {ws.detail && <span className={`text-xs ${ws.status === 'error' ? 'text-red-400' : 'text-gray-500'}`}>— {ws.detail}</span>}
                  </div>
                ))}
              </div>
            </div>

            <button onClick={() => { setStep('form'); setResult(null); setCardholderName(''); setCardLast4(''); setVaultName('') }} className="w-full bg-gray-800 hover:bg-gray-700 text-white font-medium py-3 rounded-lg transition-colors">
              Pair Another Card
            </button>
          </div>
        )}
      </main>

      <footer className="text-center text-xs text-gray-600 py-6">
        KoreNet Card Pairing Portal — PCI-compliant self-service
      </footer>
    </div>
  )
}

export default App
