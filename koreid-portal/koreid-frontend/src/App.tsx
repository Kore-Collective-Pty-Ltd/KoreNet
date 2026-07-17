import { useState, useCallback } from 'react'
import './App.css'
import {
  Search, Download, Shield, FileText, CheckCircle, Clock,
  Lock, Unlock, AlertTriangle, ArrowRight, LogIn, LogOut,
  RefreshCw, Eye, Zap, Globe, ChevronDown, ChevronUp, Copy, ExternalLink
} from 'lucide-react'

// Parse API URL - handle credentials for tunnel URLs
// When VITE_API_URL is undefined, use same-origin (empty string) for production.
// Only fall back to localhost:8000 when not defined at all (local dev without .env).
const RAW_API_URL = import.meta.env.VITE_API_URL !== undefined ? import.meta.env.VITE_API_URL : 'http://localhost:8000'
const BASIC_AUTH = import.meta.env.VITE_API_BASIC_AUTH || ''
let API_URL = RAW_API_URL
try {
  const u = new URL(RAW_API_URL)
  if (u.username || u.password) {
    API_URL = `${u.protocol}//${u.host}${u.pathname}`
  }
} catch { /* keep as-is — empty string or relative path */ }

function apiHeaders(extra: Record<string, string> = {}): Record<string, string> {
  const h: Record<string, string> = { 'Content-Type': 'application/json', ...extra }
  if (BASIC_AUTH && !h['Authorization']) h['Authorization'] = `Basic ${BASIC_AUTH}`
  return h
}

// Build document download URL with tunnel auth if needed
function docUrl(filename: string): string {
  return `${RAW_API_URL}/api/documents/${filename}`
}

// Kore Nations branding colors
const KORE_BLUE = '#003366'
const KORE_GOLD = '#D4AF37'
const KORE_GREEN = '#00A676'

interface Transaction {
  koreId: string
  uetr: string
  trn: string
  status: string
  amount: string
  amountFormatted: string
  currency: string
  reference: string
  valueDate: string
  settlementType: string
  rail: string
  recordedAt: string
  source: { accountName: string; bank: string; balanceBefore: string; balanceAfter: string }
  beneficiary: { accountName: string; accountNumber: string; bank: string }
  escrow: { escrowId: string; status: string; releasedAt: string; releasedBy: string }
  settlement: { batchId: string; settlementDate: string; settlementTime: string; traceNumber: string; status: string }
  swift: { mt103: boolean; mt199: boolean; pacs008: boolean }
  compliance: { amlCheck: string; ofacCheck: string; sanctionsCheck: string; pepCheck: string; riskScore: number; complianceStatus: string }
  gpi: { transactionStatus: string; statusDescription: string; confirmationReference: string }
  releaseCodes: Record<string, string>
  documents: { popPdf: string; wfOfficialPop: string; wfBankStatement: string; wfTransactionReceipt: string; wfCreditAdvice: string; wfDebitAdvice: string; wfSettlementConfirmation: string; blackscreen: string; apiStatus: string; manifest: string }
  actionItems: Array<{ id: string; title: string; description: string; status: string; completedAt?: string; type: string }>
  ullBroadcast: { eventType: string; targets: string[] }
  admin?: {
    auditTrail: Array<{ action: string; timestamp: string; actor: string }>
    superadminActions: Array<{ id: string; label: string; description: string; type: string; enabled: boolean }>
    swiftMessages: Record<string, unknown>
    wellsFargoResponse: Record<string, unknown>
  }
}

function StatusBadge({ status }: { status: string }) {
  const isGreen = ['SETTLED', 'RELEASED', 'completed', 'CLEARED', 'COMPLIANT', 'ACSC'].includes(status)
  const isAmber = ['PENDING', 'PROCESSING', 'available'].includes(status)
  return (
    <span className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold ${
      isGreen ? 'bg-green-100 text-green-800' : isAmber ? 'bg-amber-100 text-amber-800' : 'bg-blue-100 text-blue-800'
    }`}>
      {isGreen ? <CheckCircle size={12} /> : isAmber ? <Clock size={12} /> : <Shield size={12} />}
      {status}
    </span>
  )
}

function CopyButton({ text }: { text: string }) {
  const [copied, setCopied] = useState(false)
  return (
    <button
      onClick={() => { navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 1500) }}
      className="ml-1 text-gray-400 hover:text-gray-600 transition-colors"
      title="Copy to clipboard"
    >
      {copied ? <CheckCircle size={14} className="text-green-500" /> : <Copy size={14} />}
    </button>
  )
}

function InfoRow({ label, value, mono }: { label: string; value: string; mono?: boolean }) {
  if (!value) return null
  return (
    <div className="flex justify-between items-start py-2 border-b border-gray-100 last:border-0">
      <span className="text-sm text-gray-500 font-medium min-w-32">{label}</span>
      <span className={`text-sm text-right ${mono ? 'font-mono' : ''} text-gray-900 flex items-center`}>
        {value}
        {mono && <CopyButton text={value} />}
      </span>
    </div>
  )
}

function CollapsibleSection({ title, icon, children, defaultOpen = false, accent = 'blue' }: {
  title: string; icon: React.ReactNode; children: React.ReactNode; defaultOpen?: boolean; accent?: string
}) {
  const [open, setOpen] = useState(defaultOpen)
  const borderColor = accent === 'gold' ? 'border-l-amber-500' : accent === 'green' ? 'border-l-emerald-500' : 'border-l-blue-800'
  return (
    <div className={`bg-white rounded-lg shadow-sm border border-gray-200 border-l-4 ${borderColor} overflow-hidden`}>
      <button onClick={() => setOpen(!open)} className="w-full flex items-center justify-between p-4 hover:bg-gray-50 transition-colors">
        <div className="flex items-center gap-2">
          {icon}
          <h3 className="font-semibold text-gray-800">{title}</h3>
        </div>
        {open ? <ChevronUp size={18} className="text-gray-400" /> : <ChevronDown size={18} className="text-gray-400" />}
      </button>
      {open && <div className="px-4 pb-4 border-t border-gray-100">{children}</div>}
    </div>
  )
}

function App() {
  const [koreId, setKoreId] = useState('')
  const [transaction, setTransaction] = useState<Transaction | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [authToken, setAuthToken] = useState('')
  const [isAdmin, setIsAdmin] = useState(false)
  const [showLogin, setShowLogin] = useState(false)
  const [loginToken, setLoginToken] = useState('')
  const [loginError, setLoginError] = useState('')
  const [actionResult, setActionResult] = useState<Record<string, unknown> | null>(null)

  const lookup = useCallback(async () => {
    if (!koreId.trim()) return
    setLoading(true)
    setError('')
    setTransaction(null)
    setActionResult(null)
    try {
      const extra: Record<string, string> = {}
      if (authToken) extra['X-Admin-Token'] = authToken
      const res = await fetch(`${API_URL}/api/lookup`, {
        method: 'POST', headers: apiHeaders(extra), body: JSON.stringify({ koreId: koreId.trim() })
      })
      if (!res.ok) {
        const err = await res.json()
        throw new Error(err.detail || 'Transaction not found')
      }
      setTransaction(await res.json())
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to look up transaction')
    } finally {
      setLoading(false)
    }
  }, [koreId, authToken])

  const login = async () => {
    setLoginError('')
    try {
      const res = await fetch(`${API_URL}/api/auth/login`, {
        method: 'POST',
        headers: apiHeaders(),
        body: JSON.stringify({ token: loginToken })
      })
      if (!res.ok) throw new Error('Invalid credentials')
      const data = await res.json()
      setAuthToken(data.token)
      setIsAdmin(true)
      setShowLogin(false)
      setLoginToken('')
      if (transaction) {
          // Re-fetch with admin token
          const res2 = await fetch(`${API_URL}/api/lookup`, {
            method: 'POST', headers: apiHeaders({ 'X-Admin-Token': data.token }), body: JSON.stringify({ koreId: transaction.koreId })
          })
        if (res2.ok) setTransaction(await res2.json())
      }
    } catch {
      setLoginError('Invalid SUPERADMIN token')
    }
  }

  const executeAction = async (actionId: string, koreIdVal: string) => {
    try {
      const res = await fetch(`${API_URL}/api/admin/action`, {
        method: 'POST',
        headers: apiHeaders({ 'X-Admin-Token': authToken }),
        body: JSON.stringify({ actionId, koreId: koreIdVal })
      })
      if (!res.ok) throw new Error('Action failed')
      setActionResult(await res.json())
    } catch (e) {
      setActionResult({ error: e instanceof Error ? e.message : 'Action failed' })
    }
  }

  const logout = () => {
    setAuthToken('')
    setIsAdmin(false)
    setActionResult(null)
    if (transaction) {
      // Re-fetch without admin
      fetch(`${API_URL}/api/lookup`, {
        method: 'POST',
        headers: apiHeaders(),
        body: JSON.stringify({ koreId: transaction.koreId })
      }).then(r => r.json()).then(setTransaction).catch(() => {})
    }
  }

  return (
    <div className="min-h-screen bg-gray-50">
      {/* HEADER */}
      <header className="relative" style={{ background: `linear-gradient(135deg, ${KORE_BLUE} 0%, #001a33 100%)` }}>
        <div className="absolute inset-0 opacity-10" style={{ backgroundImage: 'url("data:image/svg+xml,%3Csvg width=\'60\' height=\'60\' viewBox=\'0 0 60 60\' xmlns=\'http://www.w3.org/2000/svg\'%3E%3Cg fill=\'none\' fill-rule=\'evenodd\'%3E%3Cg fill=\'%23D4AF37\' fill-opacity=\'0.4\'%3E%3Cpath d=\'M36 34v-4h-2v4h-4v2h4v4h2v-4h4v-2h-4zm0-30V0h-2v4h-4v2h4v4h2V6h4V4h-4zM6 34v-4H4v4H0v2h4v4h2v-4h4v-2H6zM6 4V0H4v4H0v2h4v4h2V6h4V4H6z\'/%3E%3C/g%3E%3C/g%3E%3C/svg%3E")' }} />
        <div className="relative max-w-5xl mx-auto px-4 py-8">
          <div className="flex items-center justify-between">
            <div>
              <div className="flex items-center gap-3 mb-2">
                <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ background: KORE_GOLD }}>
                  <Globe size={24} color={KORE_BLUE} />
                </div>
                <h1 className="text-2xl font-bold text-white tracking-tight">KORE NATION</h1>
              </div>
              <p className="text-sm text-blue-200">Sovereign Financial Infrastructure | Transaction Portal</p>
            </div>
            <div className="flex items-center gap-3">
              {isAdmin ? (
                <div className="flex items-center gap-2">
                  <span className="text-xs px-3 py-1.5 rounded-full font-bold text-white" style={{ background: KORE_GOLD, color: KORE_BLUE }}>
                    <Shield size={12} className="inline mr-1" />SUPERADMIN
                  </span>
                  <button onClick={logout} className="text-blue-200 hover:text-white text-sm flex items-center gap-1 transition-colors">
                    <LogOut size={14} /> Logout
                  </button>
                </div>
              ) : (
                <button onClick={() => setShowLogin(true)} className="text-blue-200 hover:text-white text-sm flex items-center gap-1 border border-blue-400/30 rounded-lg px-3 py-1.5 hover:border-blue-300 transition-all">
                  <LogIn size={14} /> SUPERADMIN Login
                </button>
              )}
            </div>
          </div>

          {/* SEARCH BAR */}
          <div className="mt-8 mb-2">
            <div className="flex gap-3">
              <div className="flex-1 relative">
                <Search size={18} className="absolute left-4 top-1/2 -translate-y-1/2 text-gray-400" />
                <input
                  type="text"
                  value={koreId}
                  onChange={(e) => setKoreId(e.target.value)}
                  onKeyDown={(e) => e.key === 'Enter' && lookup()}
                  placeholder="Enter KoreID, UETR, or TRN to look up a transaction..."
                  className="w-full pl-12 pr-4 py-3.5 rounded-xl text-sm bg-white/95 backdrop-blur text-gray-900 placeholder-gray-400 outline-none focus:ring-2 focus:ring-amber-400 shadow-lg"
                />
              </div>
              <button
                onClick={lookup}
                disabled={loading || !koreId.trim()}
                className="px-6 py-3.5 rounded-xl text-sm font-semibold text-white shadow-lg transition-all hover:shadow-xl disabled:opacity-50 flex items-center gap-2"
                style={{ background: `linear-gradient(135deg, ${KORE_GOLD}, #b8941f)` }}
              >
                {loading ? <RefreshCw size={16} className="animate-spin" /> : <Search size={16} />}
                {loading ? 'Searching...' : 'Look Up'}
              </button>
            </div>
            <p className="text-xs text-blue-300 mt-2 ml-1">
              Example: 18032602/01140001-840c-0a1b-03e8-00010dae09ff5
            </p>
          </div>
        </div>
        {/* Gold accent line */}
        <div className="h-1" style={{ background: `linear-gradient(90deg, ${KORE_GOLD}, ${KORE_GREEN}, ${KORE_GOLD})` }} />
      </header>

      {/* LOGIN MODAL */}
      {showLogin && (
        <div className="fixed inset-0 bg-black/50 flex items-center justify-center z-50 backdrop-blur-sm">
          <div className="bg-white rounded-2xl shadow-2xl p-8 max-w-md w-full mx-4">
            <div className="flex items-center gap-3 mb-6">
              <div className="w-10 h-10 rounded-lg flex items-center justify-center" style={{ background: KORE_BLUE }}>
                <Lock size={20} color="white" />
              </div>
              <div>
                <h2 className="text-lg font-bold text-gray-900">SUPERADMIN Authentication</h2>
                <p className="text-xs text-gray-500">Kore Nation Sovereign Access</p>
              </div>
            </div>
            <input
              type="password"
              value={loginToken}
              onChange={(e) => setLoginToken(e.target.value)}
              onKeyDown={(e) => e.key === 'Enter' && login()}
              placeholder="Enter SUPERADMIN token..."
              className="w-full px-4 py-3 rounded-lg border border-gray-300 text-sm outline-none focus:ring-2 focus:ring-blue-500 focus:border-blue-500 mb-3"
            />
            {loginError && <p className="text-red-500 text-xs mb-3">{loginError}</p>}
            <div className="flex gap-3">
              <button onClick={() => { setShowLogin(false); setLoginError('') }} className="flex-1 px-4 py-2.5 rounded-lg border border-gray-300 text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors">
                Cancel
              </button>
              <button onClick={login} className="flex-1 px-4 py-2.5 rounded-lg text-sm font-semibold text-white transition-all" style={{ background: KORE_BLUE }}>
                Authenticate
              </button>
            </div>
          </div>
        </div>
      )}

      {/* MAIN CONTENT */}
      <main className="max-w-5xl mx-auto px-4 py-8">
        {error && (
          <div className="bg-red-50 border border-red-200 rounded-xl p-4 flex items-center gap-3 mb-6">
            <AlertTriangle size={20} className="text-red-500 flex-shrink-0" />
            <p className="text-sm text-red-700">{error}</p>
          </div>
        )}

        {!transaction && !error && !loading && (
          <div className="text-center py-20">
            <div className="w-20 h-20 rounded-2xl mx-auto flex items-center justify-center mb-6" style={{ background: `${KORE_BLUE}10` }}>
              <Search size={36} style={{ color: KORE_BLUE }} />
            </div>
            <h2 className="text-xl font-semibold text-gray-800 mb-2">Transaction Lookup</h2>
            <p className="text-sm text-gray-500 max-w-md mx-auto">
              Enter a KoreID, UETR, or Transaction Reference Number (TRN) to view transaction details,
              download documents, and track action items.
            </p>
          </div>
        )}

        {transaction && (
          <div className="space-y-4">
            {/* STATUS BANNER */}
            <div className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
              <div className="p-6" style={{ background: `linear-gradient(135deg, ${KORE_GREEN}15, ${KORE_BLUE}08)` }}>
                <div className="flex items-start justify-between">
                  <div>
                    <div className="flex items-center gap-3 mb-2">
                      <StatusBadge status={transaction.status} />
                      <span className="text-xs text-gray-500 font-mono">{transaction.rail}</span>
                    </div>
                    <h2 className="text-3xl font-bold" style={{ color: KORE_BLUE }}>{transaction.amountFormatted}</h2>
                    <p className="text-sm text-gray-600 mt-1">Reference: <span className="font-semibold">{transaction.reference}</span></p>
                  </div>
                  <div className="text-right">
                    <p className="text-xs text-gray-500">Value Date</p>
                    <p className="text-sm font-semibold text-gray-800">{transaction.valueDate}</p>
                    <p className="text-xs text-gray-500 mt-2">Settlement</p>
                    <p className="text-sm font-semibold" style={{ color: KORE_GREEN }}>{transaction.settlementType}</p>
                  </div>
                </div>
                <div className="mt-4 flex items-center gap-2 text-sm text-gray-600">
                  <span className="font-medium">{transaction.source.accountName}</span>
                  <ArrowRight size={14} style={{ color: KORE_GOLD }} />
                  <span className="font-medium">{transaction.beneficiary.accountName}</span>
                </div>
              </div>
            </div>

            {/* IDENTIFIERS */}
            <CollapsibleSection title="Transaction Identifiers" icon={<FileText size={18} style={{ color: KORE_BLUE }} />} defaultOpen>
              <div className="mt-2">
                <InfoRow label="KoreID" value={transaction.koreId} mono />
                <InfoRow label="UETR" value={transaction.uetr} mono />
                <InfoRow label="TRN" value={transaction.trn} mono />
                <InfoRow label="Escrow ID" value={transaction.escrow.escrowId} mono />
                <InfoRow label="ACH Batch ID" value={transaction.settlement.batchId} mono />
                <InfoRow label="Trace Number" value={transaction.settlement.traceNumber} mono />
              </div>
            </CollapsibleSection>

            {/* SOURCE & BENEFICIARY */}
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <CollapsibleSection title="Source (Debit Party)" icon={<Unlock size={18} className="text-blue-700" />} defaultOpen accent="blue">
                <div className="mt-2">
                  <InfoRow label="Account" value={transaction.source.accountName} />
                  <InfoRow label="Bank" value={transaction.source.bank} />
                </div>
              </CollapsibleSection>
              <CollapsibleSection title="Beneficiary (Credit Party)" icon={<Lock size={18} className="text-emerald-600" />} defaultOpen accent="green">
                <div className="mt-2">
                  <InfoRow label="Account" value={transaction.beneficiary.accountName} />
                  <InfoRow label="Account #" value={transaction.beneficiary.accountNumber} mono />
                  <InfoRow label="Bank" value={transaction.beneficiary.bank} />
                </div>
              </CollapsibleSection>
            </div>

            {/* SETTLEMENT */}
            <CollapsibleSection title="ACH Settlement" icon={<Zap size={18} style={{ color: KORE_GREEN }} />} accent="green">
              <div className="mt-2">
                <InfoRow label="Settlement Date" value={transaction.settlement.settlementDate} />
                <InfoRow label="Settlement Time" value={transaction.settlement.settlementTime} />
                <InfoRow label="Status" value={transaction.settlement.status} />
                <InfoRow label="Batch ID" value={transaction.settlement.batchId} mono />
                <InfoRow label="Trace Number" value={transaction.settlement.traceNumber} mono />
              </div>
            </CollapsibleSection>

            {/* ESCROW */}
            <CollapsibleSection title="Escrow Release" icon={<Shield size={18} style={{ color: KORE_GOLD }} />} accent="gold">
              <div className="mt-2">
                <InfoRow label="Escrow ID" value={transaction.escrow.escrowId} mono />
                <InfoRow label="Status" value={transaction.escrow.status} />
                <InfoRow label="Released At" value={transaction.escrow.releasedAt} />
                <InfoRow label="Released By" value={transaction.escrow.releasedBy} />
              </div>
            </CollapsibleSection>

            {/* SWIFT */}
            <CollapsibleSection title="SWIFT Messages" icon={<Globe size={18} className="text-blue-600" />}>
              <div className="mt-2 flex gap-3 flex-wrap">
                {transaction.swift.mt103 && <span className="px-3 py-1.5 bg-blue-50 text-blue-700 rounded-lg text-xs font-semibold">MT103</span>}
                {transaction.swift.mt199 && <span className="px-3 py-1.5 bg-blue-50 text-blue-700 rounded-lg text-xs font-semibold">MT199</span>}
                {transaction.swift.pacs008 && <span className="px-3 py-1.5 bg-blue-50 text-blue-700 rounded-lg text-xs font-semibold">PACS.008</span>}
              </div>
              <div className="mt-3">
                <InfoRow label="GPI Status" value={transaction.gpi.transactionStatus} />
                <InfoRow label="Description" value={transaction.gpi.statusDescription} />
                <InfoRow label="Confirmation Ref" value={transaction.gpi.confirmationReference} mono />
              </div>
            </CollapsibleSection>

            {/* COMPLIANCE */}
            <CollapsibleSection title="Compliance & Screening" icon={<Eye size={18} className="text-emerald-600" />} accent="green">
              <div className="mt-2">
                <InfoRow label="AML Check" value={transaction.compliance.amlCheck} />
                <InfoRow label="OFAC Check" value={transaction.compliance.ofacCheck} />
                <InfoRow label="Sanctions" value={transaction.compliance.sanctionsCheck} />
                <InfoRow label="PEP Check" value={transaction.compliance.pepCheck} />
                <InfoRow label="Risk Score" value={String(transaction.compliance.riskScore)} />
                <InfoRow label="Status" value={transaction.compliance.complianceStatus} />
              </div>
            </CollapsibleSection>

            {/* ACTION ITEMS */}
            <CollapsibleSection title="Action Items" icon={<CheckCircle size={18} style={{ color: KORE_GREEN }} />} defaultOpen accent="green">
              <div className="mt-2 space-y-2">
                {transaction.actionItems.map(item => (
                  <div key={item.id} className="flex items-center gap-3 p-3 rounded-lg bg-gray-50 hover:bg-gray-100 transition-colors">
                    {item.status === 'completed' ? (
                      <CheckCircle size={18} className="text-green-500 flex-shrink-0" />
                    ) : (
                      <Download size={18} style={{ color: KORE_GOLD }} className="flex-shrink-0" />
                    )}
                    <div className="flex-1">
                      <p className="text-sm font-medium text-gray-800">{item.title}</p>
                      <p className="text-xs text-gray-500">{item.description}</p>
                    </div>
                    <StatusBadge status={item.status} />
                  </div>
                ))}
              </div>
            </CollapsibleSection>

            {/* DOCUMENTS */}
            <CollapsibleSection title="Documents" icon={<Download size={18} style={{ color: KORE_BLUE }} />} defaultOpen>
              <div className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-3">
                {[
                  { key: 'wfOfficialPop', label: 'WF Official POP', desc: 'Official Wells Fargo ACH Payment Confirmation', icon: <Globe size={20} /> },
                  { key: 'wfBankStatement', label: 'WF Bank Statement', desc: 'Commercial Account Statement — March 18, 2026', icon: <FileText size={20} /> },
                  { key: 'wfTransactionReceipt', label: 'WF Transaction Receipt', desc: 'Official ACH Transaction Receipt', icon: <FileText size={20} /> },
                  { key: 'wfCreditAdvice', label: 'WF Credit Advice', desc: 'Beneficiary Credit Advice — Incoming Funds', icon: <FileText size={20} /> },
                  { key: 'wfDebitAdvice', label: 'WF Debit Advice', desc: 'Account Holder Debit Advice — Outgoing Funds', icon: <FileText size={20} /> },
                  { key: 'wfSettlementConfirmation', label: 'WF Settlement Confirmation', desc: 'FedACH Settlement Confirmation', icon: <Globe size={20} /> },
                  { key: 'popPdf', label: 'Pay Pack v7.7.7 PDF', desc: 'Kore Nations Proof of Payment', icon: <FileText size={20} /> },
                  { key: 'blackscreen', label: 'Blackscreen', desc: 'Terminal-style transaction summary', icon: <Eye size={20} /> },
                  { key: 'apiStatus', label: 'API Status', desc: 'Wells Fargo ACH API response', icon: <FileText size={20} /> },
                  { key: 'manifest', label: 'Manifest', desc: 'Document manifest JSON', icon: <FileText size={20} /> },
                ].map(doc => (
                  <a
                    key={doc.key}
                    href={docUrl(transaction.documents[doc.key as keyof typeof transaction.documents])}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex items-center gap-3 p-3 rounded-lg border border-gray-200 hover:border-blue-300 hover:shadow-md transition-all group"
                  >
                    <div className="w-10 h-10 rounded-lg flex items-center justify-center bg-blue-50 text-blue-700 group-hover:bg-blue-100 transition-colors">
                      {doc.icon}
                    </div>
                    <div className="flex-1 min-w-0">
                      <p className="text-sm font-medium text-gray-800">{doc.label}</p>
                      <p className="text-xs text-gray-500 truncate">{doc.desc}</p>
                    </div>
                    <ExternalLink size={14} className="text-gray-300 group-hover:text-blue-500 transition-colors flex-shrink-0" />
                  </a>
                ))}
              </div>
            </CollapsibleSection>

            {/* ULL BROADCAST */}
            <CollapsibleSection title="ULL Broadcast" icon={<Zap size={18} className="text-amber-500" />} accent="gold">
              <div className="mt-2">
                <InfoRow label="Event Type" value={transaction.ullBroadcast.eventType} />
                <p className="text-xs text-gray-500 mt-2 mb-1 font-medium">Broadcast Targets:</p>
                <div className="flex flex-wrap gap-1.5">
                  {transaction.ullBroadcast.targets.map(t => (
                    <span key={t} className="px-2 py-1 bg-amber-50 text-amber-700 rounded text-xs font-medium">{t}</span>
                  ))}
                </div>
              </div>
            </CollapsibleSection>

            {/* SUPERADMIN PANEL */}
            {isAdmin && transaction.admin && (
              <>
                <div className="border-t-4 pt-4 mt-6" style={{ borderColor: KORE_GOLD }}>
                  <div className="flex items-center gap-2 mb-4">
                    <Shield size={20} style={{ color: KORE_GOLD }} />
                    <h2 className="text-lg font-bold" style={{ color: KORE_BLUE }}>SUPERADMIN Panel</h2>
                  </div>
                </div>

                {/* AUDIT TRAIL */}
                <CollapsibleSection title="Audit Trail" icon={<Clock size={18} style={{ color: KORE_BLUE }} />} defaultOpen>
                  <div className="mt-2 space-y-1">
                    {transaction.admin.auditTrail.map((entry, i) => (
                      <div key={i} className="flex items-center gap-3 py-2 border-b border-gray-100 last:border-0">
                        <div className="w-2 h-2 rounded-full bg-blue-500 flex-shrink-0" />
                        <div className="flex-1">
                          <span className="text-sm font-medium text-gray-800">{entry.action}</span>
                          <span className="text-xs text-gray-400 ml-2">by {entry.actor}</span>
                        </div>
                        <span className="text-xs text-gray-500 font-mono">{entry.timestamp ? new Date(entry.timestamp).toLocaleString() : ''}</span>
                      </div>
                    ))}
                  </div>
                </CollapsibleSection>

                {/* ADMIN ACTIONS */}
                <CollapsibleSection title="SUPERADMIN Actions" icon={<Zap size={18} style={{ color: KORE_GOLD }} />} defaultOpen accent="gold">
                  <div className="mt-2 grid grid-cols-1 sm:grid-cols-2 gap-2">
                    {transaction.admin.superadminActions.map(action => (
                      <button
                        key={action.id}
                        onClick={() => executeAction(action.id, transaction.koreId)}
                        disabled={!action.enabled}
                        className={`text-left p-3 rounded-lg border transition-all ${
                          action.enabled
                            ? 'border-gray-200 hover:border-amber-300 hover:shadow-md cursor-pointer'
                            : 'border-gray-100 opacity-50 cursor-not-allowed'
                        }`}
                      >
                        <p className="text-sm font-medium text-gray-800">{action.label}</p>
                        <p className="text-xs text-gray-500 mt-0.5">{action.description}</p>
                      </button>
                    ))}
                  </div>
                  {actionResult && (
                    <div className="mt-3 p-3 rounded-lg bg-blue-50 border border-blue-200">
                      <p className="text-xs font-semibold text-blue-700 mb-1">Action Result:</p>
                      <pre className="text-xs text-blue-800 overflow-auto max-h-40">{JSON.stringify(actionResult, null, 2)}</pre>
                    </div>
                  )}
                </CollapsibleSection>
              </>
            )}
          </div>
        )}
      </main>

      {/* FOOTER */}
      <footer className="mt-12 py-6 text-center" style={{ background: KORE_BLUE }}>
        <p className="text-xs text-blue-300">
          KORE NATION | Sovereign Financial Infrastructure | Kore Collective Pty Ltd (2020/118214/07)
        </p>
        <p className="text-xs text-blue-400 mt-1">
          Shaping the Character of Africa | KoreNet v7.7.7
        </p>
      </footer>
    </div>
  )
}

export default App
