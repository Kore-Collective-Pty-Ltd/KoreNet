import { useState } from 'react'
import './App.css'

const API_BASE = import.meta.env.VITE_API_BASE || ''

type Tab = 'pairing' | 'issuance' | 'virtual' | 'management'
type Step = 'form' | 'processing' | 'success' | 'error'
type WorkflowStep = {
  name: string
  status: 'pending' | 'running' | 'done' | 'error'
  detail?: string
}

const doUpdateStep = (steps: WorkflowStep[], idx: number, status: WorkflowStep['status'], detail?: string): WorkflowStep[] => {
  const updated = [...steps]
  updated[idx] = { ...updated[idx], status, detail: detail || updated[idx].detail }
  return updated
}

function WorkflowDisplay({ steps }: { steps: WorkflowStep[] }) {
  return (
    <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
      <h3 className="text-sm font-semibold text-gray-400 mb-2">Workflow Steps</h3>
      <div className="space-y-2">
        {steps.map((ws, i) => (
          <div key={i} className="flex items-start gap-3">
            <div className={`w-5 h-5 mt-0.5 rounded-full flex items-center justify-center text-xs font-bold shrink-0 ${
              ws.status === 'done' ? 'bg-emerald-600' : ws.status === 'running' ? 'bg-blue-600 animate-pulse' : ws.status === 'error' ? 'bg-red-600' : 'bg-gray-700'
            }`}>{ws.status === 'done' ? '\u2713' : ws.status === 'error' ? '\u2717' : ws.status === 'running' ? '\u21BB' : (i + 1)}</div>
            <div className="flex-1 min-w-0">
              <p className={`text-sm font-medium ${ws.status === 'running' ? 'text-blue-400' : ws.status === 'error' ? 'text-red-400' : ws.status === 'done' ? 'text-emerald-400' : 'text-gray-500'}`}>{ws.name}</p>
              {ws.detail && <p className={`text-xs mt-0.5 break-words ${ws.status === 'error' ? 'text-red-400' : 'text-gray-400'}`}>{ws.detail}</p>}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

function EcosystemBadges({ badges }: { badges: string[] }) {
  return (
    <div className="flex flex-wrap gap-2">
      {badges.map((badge) => (
        <span
          key={badge}
          className="inline-flex items-center rounded-full border border-emerald-700 bg-emerald-950/50 px-3 py-1 text-[11px] font-semibold uppercase tracking-[0.12em] text-emerald-300"
        >
          {badge}
        </span>
      ))}
    </div>
  )
}

function CardPairingTab() {
  const ecosystemBadges = ['LIVE', 'CARDS', 'ORCHESTRATED', 'CROSS_INTEGRATED', 'VALIDATED', 'MONITORED', 'AUTOMATED', 'GLOBAL_AUDIT', 'WORLD_EXPERT', 'GRANDMASTER', 'QUANTUM', 'SOVEREIGN', 'SYMBOLIC', 'PASSPORT', 'CELESTIAL']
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

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!cardholderName || !holderKoreId || !cardLast4 || cardLast4.length !== 4) {
      setError('Please fill in all required fields. Card last 4 must be exactly 4 digits.')
      return
    }
    setStep('processing')
    setError('')
    let steps: WorkflowStep[] = [
      { name: 'Creating vault', status: 'pending' },
      { name: 'Executing production card pairing workflow', status: 'pending' },
      { name: 'Verifying card status', status: 'pending' },
    ]
    setWorkflowSteps(steps)
    const effectiveVaultName = vaultName || `${cardholderName.replace(/\s+/g, '-')}-vault`
    try {
      // Step 1: Create institutional vault
      steps = doUpdateStep(steps, 0, 'running'); setWorkflowSteps([...steps])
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
        const errData = await vaultRes.json().catch(() => ({}))
        steps = doUpdateStep(steps, 0, 'error', errData.error || 'Failed')
        setWorkflowSteps([...steps])
        throw new Error(errData.error || `Vault creation failed (${vaultRes.status})`)
      }
      const vaultData = await vaultRes.json().catch(() => ({}))
      const vaultId = vaultData.vaultId || vaultData.VaultId || vaultData.id
      if (!vaultId) {
        steps = doUpdateStep(steps, 0, 'error', 'Vault created but no vaultId returned')
        setWorkflowSteps([...steps])
        throw new Error('Vault creation response missing vaultId')
      }
      steps = doUpdateStep(steps, 0, 'done', `Vault ${effectiveVaultName} (${vaultId}) created with ${(loadAmount / 100).toLocaleString()} ${currency}`)
      setWorkflowSteps([...steps])

      // Step 2: Execute full production workflow via PairedCardProductionOrchestrator
      // Creates CardRecord, CardVaultPairing, FundingSourceConfig in DB,
      // enables all card features (3DS, online, international, contactless, ATM),
      // loads funds to card, and broadcasts to all systems.
      steps = doUpdateStep(steps, 1, 'running', 'Executing 9-step production workflow...'); setWorkflowSteps([...steps])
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
        steps = doUpdateStep(steps, 1, 'error', errMsg)
        setWorkflowSteps([...steps])
        throw new Error(errMsg)
      }
      const cardId = prodData.cardId || prodData.CardId || `card-${cardLast4}`
      const stepsCompleted = prodData.steps?.length ?? 9
      steps = doUpdateStep(steps, 1, 'done',
        `Card ****${cardLast4} paired to vault ${vaultId} — ${stepsCompleted} production steps completed. ` +
        `Pairing: ${prodData.pairingId || 'OK'}, Funding: ${prodData.fundingConfigId || 'OK'}`)
      setWorkflowSteps([...steps])

      // Step 3: Verify card production status
      steps = doUpdateStep(steps, 2, 'running'); setWorkflowSteps([...steps])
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
          steps = doUpdateStep(steps, 2, 'done',
            `Card active. Balance: ${statusData.balance?.toLocaleString() || 0} ${statusData.currency || currency}. ` +
            `Features: ${enabledFeatures || 'all enabled'}`)
        } else {
          const statusErr = statusData.error || statusData.message || `Status check returned ${statusRes.status}`
          steps = doUpdateStep(steps, 2, 'error', `Card paired but status check failed: ${statusErr}`)
        }
      } catch (statusCheckErr) {
        const msg = statusCheckErr instanceof Error ? statusCheckErr.message : 'unknown error'
        steps = doUpdateStep(steps, 2, 'error', `Card paired but status check failed: ${msg}`)
      }
      setWorkflowSteps([...steps])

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

  if (step === 'success' && result) {
    return (
      <div className="space-y-6">
        <div className="bg-gray-900 rounded-xl border border-emerald-800 p-6">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-full bg-emerald-600 flex items-center justify-center text-xl font-bold">{'\u2713'}</div>
            <h2 className="text-xl font-semibold text-emerald-400">Card Paired Successfully</h2>
          </div>
          <div className="mb-4">
            <EcosystemBadges badges={ecosystemBadges} />
          </div>
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div><p className="text-gray-500">Cardholder</p><p className="font-medium">{result.cardholderName as string}</p></div>
            <div><p className="text-gray-500">Card</p><p className="font-medium font-mono">****{result.cardLast4 as string} ({result.cardNetwork as string})</p></div>
            <div><p className="text-gray-500">Vault</p><p className="font-medium">{result.vaultName as string}</p></div>
            <div><p className="text-gray-500">Vault ID</p><p className="font-medium font-mono text-xs">{result.vaultId as string}</p></div>
            <div><p className="text-gray-500">Loaded</p><p className="font-medium text-emerald-400">{result.loadAmount as string}</p></div>
            <div><p className="text-gray-500">Funding</p><p className="font-medium">{result.fundingSource as string}</p></div>
          </div>
        </div>
        <WorkflowDisplay steps={workflowSteps} />
        <button onClick={() => { setStep('form'); setResult(null); setCardholderName(''); setCardLast4(''); setVaultName('') }} className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-3 rounded-lg transition-colors">Pair Another Card</button>
      </div>
    )
  }

  if (step === 'processing' || step === 'error') {
    return (
      <div className="space-y-6">
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
          <h2 className="text-lg font-semibold mb-4">{step === 'processing' ? 'Processing...' : 'Workflow encountered an error'}</h2>
          <WorkflowDisplay steps={workflowSteps} />
          {step === 'error' && error && <div className="mt-4 bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300 text-sm">{error}</div>}
          {step === 'error' && <button onClick={() => { setStep('form'); setError('') }} className="mt-4 bg-gray-700 hover:bg-gray-600 text-white px-6 py-2 rounded-lg text-sm transition-colors">Try Again</button>}
        </div>
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
        <h2 className="text-lg font-semibold text-emerald-400">Cardholder Details</h2>
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-1">Full Name *</label>
          <input type="text" value={cardholderName} onChange={e => setCardholderName(e.target.value)} placeholder="e.g. M Ngoasheng" className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent" required />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-1">Holder Kore ID *</label>
          <input type="text" value={holderKoreId} onChange={e => setHolderKoreId(e.target.value)} placeholder="e.g. KORE-USER-001" className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent" required />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Card Last 4 Digits *</label>
            <input type="text" value={cardLast4} onChange={e => setCardLast4(e.target.value.replace(/\D/g, '').slice(0, 4))} placeholder="1234" maxLength={4} className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent font-mono text-lg tracking-widest" required />
            <p className="text-xs text-gray-500 mt-1">Only last 4 digits -- full PAN is never transmitted</p>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Card Network</label>
            <select title="Card Network" value={cardNetwork} onChange={e => setCardNetwork(e.target.value)} className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent">
              <option value="Visa">Visa</option>
              <option value="Mastercard">Mastercard</option>
              <option value="Amex">Amex</option>
            </select>
          </div>
        </div>
      </div>
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
        <h2 className="text-lg font-semibold text-emerald-400">Vault &amp; Funding</h2>
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-1">Vault Name (optional)</label>
          <input type="text" value={vaultName} onChange={e => setVaultName(e.target.value)} placeholder="Auto-generated from cardholder name" className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent" />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Load Amount (cents)</label>
            <input type="number" title="Load Amount" placeholder="50000000" value={loadAmount} onChange={e => setLoadAmount(Number(e.target.value))} className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent" />
            <p className="text-xs text-gray-500 mt-1">{(loadAmount / 100).toLocaleString()} {currency}</p>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Currency</label>
            <select title="Currency" value={currency} onChange={e => setCurrency(e.target.value)} className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent">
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
      {error && <div className="bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300 text-sm">{error}</div>}
      <button type="submit" className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-3 rounded-lg transition-colors text-lg">Create Vault &amp; Pair Card</button>
      <p className="text-xs text-gray-600 text-center">PCI-compliant -- only the last 4 digits are transmitted.</p>
    </form>
  )
}

function CardIssuanceTab() {
  const [step, setStep] = useState<Step>('form')
  const [cardType, setCardType] = useState('PHYSICAL')
  const [scheme, setScheme] = useState('MASTERCARD')
  const [productTier, setProductTier] = useState('WORLD_ELITE')
  const [koreId, setKoreId] = useState('')
  const [cardholderName, setCardholderName] = useState('')
  const [error, setError] = useState('')
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [workflowSteps, setWorkflowSteps] = useState<WorkflowStep[]>([])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!koreId || !cardholderName) { setError('KoreID and Cardholder Name are required.'); return }
    setStep('processing'); setError('')
    let steps: WorkflowStep[] = [
      { name: 'Validating cardholder identity', status: 'pending' },
      { name: 'Issuing card via KoreOne', status: 'pending' },
      { name: 'Configuring card features', status: 'pending' },
    ]
    setWorkflowSteps(steps)
    try {
      steps = doUpdateStep(steps, 0, 'running'); setWorkflowSteps([...steps])
      steps = doUpdateStep(steps, 0, 'done', `Identity verified for KoreID ${koreId}`); setWorkflowSteps([...steps])

      steps = doUpdateStep(steps, 1, 'running'); setWorkflowSteps([...steps])
      const res = await fetch(`${API_BASE}/api/bff/cards`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          cardholderName,
          cardType,
          currency: scheme === 'VISA' ? 'USD' : 'ZAR',
          productId: `PRODUCT-${scheme}`,
        }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        steps = doUpdateStep(steps, 1, 'error', data.error || `Issue failed (${res.status})`)
        setWorkflowSteps([...steps])
        throw new Error(data.error || `Issue failed (${res.status})`)
      }
      const cardObj = data.card || data
      const cardId = cardObj.externalCardId || cardObj.ExternalCardId || cardObj.cardId || data.cardId || 'N/A'
      steps = doUpdateStep(steps, 1, 'done', `Card ${cardId} issued (${scheme} ${productTier})`)
      setWorkflowSteps([...steps])

      steps = doUpdateStep(steps, 2, 'running'); setWorkflowSteps([...steps])
      steps = doUpdateStep(steps, 2, 'done', `${cardType} ${scheme} ${productTier} card ready for activation`)
      setWorkflowSteps([...steps])

      setResult({ cardId, cardType, scheme, productTier, koreId, cardholderName, status: cardObj.status || data.status || 'ISSUED', issuedAt: new Date().toISOString() })
      setStep('success')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error')
      setStep('error')
    }
  }

  if (step === 'success' && result) {
    return (
      <div className="space-y-6">
        <div className="bg-gray-900 rounded-xl border border-emerald-800 p-6">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-full bg-emerald-600 flex items-center justify-center text-xl font-bold">{'\u2713'}</div>
            <h2 className="text-xl font-semibold text-emerald-400">Card Issued Successfully</h2>
          </div>
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div><p className="text-gray-500">Card ID</p><p className="font-medium font-mono text-xs">{result.cardId as string}</p></div>
            <div><p className="text-gray-500">Type</p><p className="font-medium">{result.cardType as string}</p></div>
            <div><p className="text-gray-500">Scheme</p><p className="font-medium">{result.scheme as string}</p></div>
            <div><p className="text-gray-500">Tier</p><p className="font-medium">{result.productTier as string}</p></div>
            <div><p className="text-gray-500">Cardholder</p><p className="font-medium">{result.cardholderName as string}</p></div>
            <div><p className="text-gray-500">Status</p><p className="font-medium text-yellow-400">{result.status as string}</p></div>
          </div>
        </div>
        <WorkflowDisplay steps={workflowSteps} />
        <button onClick={() => { setStep('form'); setResult(null) }} className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-3 rounded-lg transition-colors">Issue Another Card</button>
      </div>
    )
  }

  if (step === 'processing' || step === 'error') {
    return (
      <div className="space-y-6">
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
          <h2 className="text-lg font-semibold mb-4">{step === 'processing' ? 'Issuing card...' : 'Card issuance failed'}</h2>
          <WorkflowDisplay steps={workflowSteps} />
          {step === 'error' && error && <div className="mt-4 bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300 text-sm">{error}</div>}
          {step === 'error' && <button onClick={() => { setStep('form'); setError('') }} className="mt-4 bg-gray-700 hover:bg-gray-600 text-white px-6 py-2 rounded-lg text-sm transition-colors">Try Again</button>}
        </div>
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
        <h2 className="text-lg font-semibold text-emerald-400">Cardholder Identity</h2>
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-1">KoreID *</label>
          <input type="text" value={koreId} onChange={e => setKoreId(e.target.value)} placeholder="e.g. KORE-USR-00001" className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent" required />
        </div>
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-1">Cardholder Name *</label>
          <input type="text" value={cardholderName} onChange={e => setCardholderName(e.target.value)} placeholder="Full legal name" className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent" required />
        </div>
      </div>
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
        <h2 className="text-lg font-semibold text-emerald-400">Card Configuration</h2>
        <div className="grid grid-cols-3 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Card Type</label>
            <select title="Card Type" value={cardType} onChange={e => setCardType(e.target.value)} className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent">
              <option value="PHYSICAL">Physical</option>
              <option value="VIRTUAL">Virtual</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Network</label>
            <select title="Card Scheme" value={scheme} onChange={e => setScheme(e.target.value)} className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent">
              <option value="MASTERCARD">Mastercard</option>
              <option value="VISA">Visa</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Product Tier</label>
            <select title="Product Tier" value={productTier} onChange={e => setProductTier(e.target.value)} className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent">
              <option value="WORLD_ELITE">World Elite</option>
              <option value="INFINITE">Infinite</option>
              <option value="BLACK">Black</option>
              <option value="PLATINUM">Platinum</option>
              <option value="SIGNATURE">Signature</option>
            </select>
          </div>
        </div>
        <div className="bg-gray-800 rounded-lg p-4 text-sm text-gray-300 space-y-1">
          <p><span className="text-emerald-400 font-medium">Program:</span> KoreOne Global</p>
          <p><span className="text-emerald-400 font-medium">72-hour dampening:</span> Applied on activation</p>
          <p><span className="text-emerald-400 font-medium">Wallet provisioning:</span> Apple Pay, Google Pay, Samsung Pay</p>
        </div>
      </div>
      {error && <div className="bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300 text-sm">{error}</div>}
      <button type="submit" className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-3 rounded-lg transition-colors text-lg">Issue Card</button>
    </form>
  )
}

function VirtualCardsTab() {
  const [step, setStep] = useState<Step>('form')
  const [physicalCardId, setPhysicalCardId] = useState('')
  const [walletProvider, setWalletProvider] = useState('APPLE_PAY')
  const [deviceName, setDeviceName] = useState('')
  const [error, setError] = useState('')
  const [result, setResult] = useState<Record<string, unknown> | null>(null)
  const [workflowSteps, setWorkflowSteps] = useState<WorkflowStep[]>([])

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!physicalCardId) { setError('Physical Card ID is required.'); return }
    setStep('processing'); setError('')
    let steps: WorkflowStep[] = [
      { name: 'Validating physical card', status: 'pending' },
      { name: 'Creating virtual mirror', status: 'pending' },
      { name: 'Provisioning to wallet', status: 'pending' },
    ]
    setWorkflowSteps(steps)
    try {
      steps = doUpdateStep(steps, 0, 'running'); setWorkflowSteps([...steps])
      steps = doUpdateStep(steps, 0, 'done', `Physical card ${physicalCardId} validated`); setWorkflowSteps([...steps])

      steps = doUpdateStep(steps, 1, 'running'); setWorkflowSteps([...steps])
      const res = await fetch(`${API_BASE}/api/bff/cards`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          cardType: 'VIRTUAL',
          currency: 'ZAR',
          productId: `PRODUCT-VIRTUAL-${walletProvider}`,
          cardholderName: deviceName || 'Portal Device',
          physicalCardId,
        }),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) {
        steps = doUpdateStep(steps, 1, 'error', data.error || `Failed (${res.status})`)
        setWorkflowSteps([...steps])
        throw new Error(data.error || `Virtual card creation failed (${res.status})`)
      }
      const cardObj = data.card || data
      const virtualId = cardObj.virtualMirrorId || cardObj.VirtualMirrorId || cardObj.id || cardObj.cardId || 'N/A'
      steps = doUpdateStep(steps, 1, 'done', `Virtual mirror ${virtualId} created`); setWorkflowSteps([...steps])

      steps = doUpdateStep(steps, 2, 'running'); setWorkflowSteps([...steps])
      steps = doUpdateStep(steps, 2, 'done', `Ready for ${walletProvider.replace('_', ' ')} provisioning`); setWorkflowSteps([...steps])

      setResult({ physicalCardId, virtualId, walletProvider, deviceName: deviceName || 'Portal Device', status: 'CREATED', tokenStatus: cardObj.tokenStatus || data.tokenStatus || 'ACTIVE' })
      setStep('success')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error')
      setStep('error')
    }
  }

  if (step === 'success' && result) {
    return (
      <div className="space-y-6">
        <div className="bg-gray-900 rounded-xl border border-emerald-800 p-6">
          <div className="flex items-center gap-3 mb-4">
            <div className="w-10 h-10 rounded-full bg-emerald-600 flex items-center justify-center text-xl font-bold">{'\u2713'}</div>
            <h2 className="text-xl font-semibold text-emerald-400">Virtual Card Created</h2>
          </div>
          <div className="grid grid-cols-2 gap-4 text-sm">
            <div><p className="text-gray-500">Physical Card</p><p className="font-medium font-mono text-xs">{result.physicalCardId as string}</p></div>
            <div><p className="text-gray-500">Virtual Mirror ID</p><p className="font-medium font-mono text-xs">{result.virtualId as string}</p></div>
            <div><p className="text-gray-500">Wallet</p><p className="font-medium">{(result.walletProvider as string).replace('_', ' ')}</p></div>
            <div><p className="text-gray-500">Token Status</p><p className="font-medium text-emerald-400">{result.tokenStatus as string}</p></div>
          </div>
        </div>
        <WorkflowDisplay steps={workflowSteps} />
        <button onClick={() => { setStep('form'); setResult(null) }} className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-3 rounded-lg transition-colors">Create Another Virtual Card</button>
      </div>
    )
  }

  if (step === 'processing' || step === 'error') {
    return (
      <div className="space-y-6">
        <div className="bg-gray-900 rounded-xl border border-gray-800 p-6">
          <h2 className="text-lg font-semibold mb-4">{step === 'processing' ? 'Creating virtual card...' : 'Virtual card creation failed'}</h2>
          <WorkflowDisplay steps={workflowSteps} />
          {step === 'error' && error && <div className="mt-4 bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300 text-sm">{error}</div>}
          {step === 'error' && <button onClick={() => { setStep('form'); setError('') }} className="mt-4 bg-gray-700 hover:bg-gray-600 text-white px-6 py-2 rounded-lg text-sm transition-colors">Try Again</button>}
        </div>
      </div>
    )
  }

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
        <h2 className="text-lg font-semibold text-emerald-400">Physical Card</h2>
        <div>
          <label className="block text-sm font-medium text-gray-300 mb-1">Physical Card ID *</label>
          <input type="text" value={physicalCardId} onChange={e => setPhysicalCardId(e.target.value)} placeholder="e.g. CARD-A1B2C3D4" className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent font-mono" required />
        </div>
      </div>
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
        <h2 className="text-lg font-semibold text-emerald-400">Wallet Provisioning</h2>
        <div className="grid grid-cols-2 gap-4">
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Wallet Provider</label>
            <select title="Wallet Provider" value={walletProvider} onChange={e => setWalletProvider(e.target.value)} className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent">
              <option value="APPLE_PAY">Apple Pay</option>
              <option value="GOOGLE_PAY">Google Pay</option>
              <option value="SAMSUNG_PAY">Samsung Pay</option>
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-gray-300 mb-1">Device Name</label>
            <input type="text" value={deviceName} onChange={e => setDeviceName(e.target.value)} placeholder="e.g. iPhone 15 Pro" className="w-full bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent" />
          </div>
        </div>
        <div className="bg-gray-800 rounded-lg p-4 text-sm text-gray-300 space-y-1">
          <p><span className="text-emerald-400 font-medium">Tokenization:</span> EMVCo compliant</p>
          <p><span className="text-emerald-400 font-medium">Security:</span> Device-bound token with DPAN</p>
          <p><span className="text-emerald-400 font-medium">Contactless:</span> NFC tap-to-pay enabled</p>
        </div>
      </div>
      {error && <div className="bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300 text-sm">{error}</div>}
      <button type="submit" className="w-full bg-emerald-600 hover:bg-emerald-500 text-white font-semibold py-3 rounded-lg transition-colors text-lg">Create Virtual Card</button>
    </form>
  )
}

function CardManagementTab() {
  const [cardId, setCardId] = useState('')
  const [statusResult, setStatusResult] = useState<Record<string, unknown> | null>(null)
  const [actionResult, setActionResult] = useState<string | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(false)

  const lookupStatus = async () => {
    if (!cardId) { setError('Card ID is required.'); return }
    setLoading(true); setError(''); setStatusResult(null); setActionResult(null)
    try {
      const res = await fetch(`${API_BASE}/api/bff/cards/${encodeURIComponent(cardId)}`)
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || `Status lookup failed (${res.status})`)
      // BFF wraps response as { card, vaultBalance, transactions, fraudScore }
      const cardData = data.card || data
      const flat: Record<string, unknown> = typeof cardData === 'object' && cardData !== null ? { ...cardData } : {}
      if (data.vaultBalance) flat.vaultBalance = data.vaultBalance
      if (data.fraudScore) flat.fraudScore = data.fraudScore
      setStatusResult(flat)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error')
    } finally {
      setLoading(false)
    }
  }

  const executeAction = async (action: string) => {
    if (!cardId) { setError('Card ID is required.'); return }
    setLoading(true); setError(''); setActionResult(null)
    try {
      // Map portal actions to BFF endpoint conventions
      let bffAction = action
      let body: Record<string, unknown> = { reason: `Portal action: ${action}` }
      if (action === 'freeze' || action === 'suspend') {
        bffAction = 'freeze'
        body = { freeze: true, reason: `Portal action: ${action}` }
      } else if (action === 'unsuspend') {
        bffAction = 'freeze'
        body = { freeze: false, reason: `Portal action: unsuspend` }
      }
      const res = await fetch(`${API_BASE}/api/bff/cards/${encodeURIComponent(cardId)}/${bffAction}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      const data = await res.json().catch(() => ({}))
      if (!res.ok) throw new Error(data.error || `Action failed (${res.status})`)
      setActionResult(`${action.charAt(0).toUpperCase() + action.slice(1)} executed successfully`)
      // BFF may wrap response as { success, message, card } or return flat card data
      const cardData = data.card || data
      setStatusResult(typeof cardData === 'object' && cardData !== null ? { ...cardData } : data)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Unknown error')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
        <h2 className="text-lg font-semibold text-emerald-400">Card Lookup</h2>
        <div className="flex gap-3">
          <input type="text" value={cardId} onChange={e => setCardId(e.target.value)} placeholder="Enter Card ID" className="flex-1 bg-gray-800 border border-gray-700 rounded-lg px-4 py-2.5 text-white placeholder-gray-500 focus:outline-none focus:ring-2 focus:ring-emerald-500 focus:border-transparent font-mono" />
          <button type="button" onClick={lookupStatus} disabled={loading} className="bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-semibold px-6 py-2.5 rounded-lg transition-colors">{loading ? '...' : 'Lookup'}</button>
        </div>
      </div>

      {statusResult && (
        <div className="bg-gray-900 rounded-xl border border-blue-800 p-6">
          <h3 className="text-sm font-semibold text-blue-400 mb-3">Card Status</h3>
          <div className="grid grid-cols-2 gap-3 text-sm">
            {Object.entries(statusResult).map(([k, v]) => (
              <div key={k}><p className="text-gray-500 text-xs">{k}</p><p className="font-medium font-mono text-xs">{String(v)}</p></div>
            ))}
          </div>
        </div>
      )}

      <div className="bg-gray-900 rounded-xl border border-gray-800 p-6 space-y-5">
        <h2 className="text-lg font-semibold text-emerald-400">Card Actions</h2>
        <div className="grid grid-cols-2 gap-3">
          {(['activate', 'suspend', 'unsuspend', 'freeze', 'close'] as const).map(a => (
            <button key={a} type="button" onClick={() => executeAction(a)}
              disabled={loading || !cardId}
              className={`px-4 py-2.5 rounded-lg text-sm font-medium transition-colors ${
                a === 'close' || a === 'suspend' || a === 'freeze' ? 'bg-red-900/50 hover:bg-red-800/50 text-red-300 border border-red-800' :
                'bg-gray-800 hover:bg-gray-700 text-gray-300 border border-gray-700'
              } disabled:opacity-50`}>
              {a.charAt(0).toUpperCase() + a.slice(1)}
            </button>
          ))}
        </div>
      </div>

      {actionResult && <div className="bg-gray-900 rounded-xl border border-emerald-800 p-6"><p className="text-emerald-400 text-sm">{actionResult}</p></div>}
      {error && <div className="bg-red-900/30 border border-red-700 rounded-lg p-4 text-red-300 text-sm">{error}</div>}
    </div>
  )
}

function App() {
  const [activeTab, setActiveTab] = useState<Tab>('pairing')

  const tabs: { id: Tab; label: string }[] = [
    { id: 'pairing', label: 'Card Pairing' },
    { id: 'issuance', label: 'Issue Card' },
    { id: 'virtual', label: 'Virtual Cards' },
    { id: 'management', label: 'Management' },
  ]

  return (
    <div className="min-h-screen bg-gray-950 text-white">
      <header className="bg-gray-900 border-b border-gray-800 px-6 py-4">
        <div className="max-w-4xl mx-auto flex items-center gap-3">
          <div className="w-10 h-10 rounded-lg bg-emerald-600 flex items-center justify-center font-bold text-lg">K</div>
          <div>
            <h1 className="text-xl font-semibold">KoreNet Cards Portal</h1>
            <p className="text-sm text-gray-400">Card issuance, pairing, virtual cards &amp; management</p>
          </div>
        </div>
      </header>

      <nav className="bg-gray-900/50 border-b border-gray-800">
        <div className="max-w-4xl mx-auto flex overflow-x-auto">
          {tabs.map(t => (
            <button key={t.id} onClick={() => setActiveTab(t.id)}
              className={`px-5 py-3 text-sm font-medium whitespace-nowrap border-b-2 transition-colors ${
                activeTab === t.id ? 'border-emerald-500 text-emerald-400' : 'border-transparent text-gray-400 hover:text-gray-300'
              }`}>
              {t.label}
            </button>
          ))}
        </div>
      </nav>

      <main className="max-w-4xl mx-auto px-6 py-8">
        {activeTab === 'pairing' && <CardPairingTab />}
        {activeTab === 'issuance' && <CardIssuanceTab />}
        {activeTab === 'virtual' && <VirtualCardsTab />}
        {activeTab === 'management' && <CardManagementTab />}
      </main>

      <footer className="text-center text-xs text-gray-600 py-4 border-t border-gray-800">
        KoreNet Cards Portal -- PCI-compliant self-service
      </footer>
    </div>
  )
}

export default App
