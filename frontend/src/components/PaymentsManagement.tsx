import React, { useState, useEffect } from 'react';
import './PaymentsManagement.css';
import RazorpayCheckout from './RazorpayCheckout';
import SovereignBinderButton from './SovereignBinderButton';
import {
  RUNBOOK_RECEIPT_BOUNDARY,
  RunbookAuditReceipt,
  createRunbookAuditReceipt,
  downloadRunbookAuditReceipt,
  serializeRunbookAuditReceipt
} from '../utils/runbookAuditReceipt';

interface User {
  email: string;
  username: string;
  token: string;
  isVIP: boolean;
  permissions: string[];
}

interface CryptoWallet {
  id: string;
  network: 'bitcoin' | 'ethereum' | 'tron' | 'polygon' | 'bsc';
  address: string;
  balance: number;
  currency: string;
  status: 'active' | 'inactive';
}

interface Payment {
  id: string;
  type: 'crypto' | 'bank' | 'vault' | 'payshap' | 'swift';
  amount: number;
  currency: string;
  recipient: string;
  status: 'pending' | 'completed' | 'failed';
  timestamp: string;
  transactionHash?: string;
  uetr?: string;
  rail?: string;
  badges?: string[];
}

interface PaymentsManagementProps {
  user: User;
}

const PaymentsManagement: React.FC<PaymentsManagementProps> = ({ user }) => {
  const [activeTab, setActiveTab] = useState<'overview' | 'crypto' | 'send' | 'razorpay' | 'emergencyPayroll'>('overview');
  const [wallets, setWallets] = useState<CryptoWallet[]>([]);
  const [recentPayments, setRecentPayments] = useState<Payment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  interface ExecutionLogEntry {
    ts: string;
    kind: 'error' | 'success';
    rail: string;
    message: string;
  }

  type EmergencyPayrollFlow = 'new-run-t0' | 'override-existing-batch';

  interface EmergencyPayrollIntent {
    flow: EmergencyPayrollFlow;
    intentId: string;
    signedArmingResolutionRef: string;
    payPackReference: string;
    evidenceHash: string;
    overrideBatchId: string;
    humanOpsAuthority: boolean;
    cfoApproval: boolean;
    ceoApproval: boolean;
    evidenceFrameworkIntact: boolean;
    armingBound: boolean;
  }

  const [executionLog, setExecutionLog] = useState<ExecutionLogEntry[]>([]);
  const [logExpanded, setLogExpanded] = useState(true);
  const [emergencyPayrollIntent, setEmergencyPayrollIntent] = useState<EmergencyPayrollIntent>({
    flow: 'new-run-t0',
    intentId: '',
    signedArmingResolutionRef: '',
    payPackReference: '',
    evidenceHash: '',
    overrideBatchId: '',
    humanOpsAuthority: false,
    cfoApproval: false,
    ceoApproval: false,
    evidenceFrameworkIntact: false,
    armingBound: false
  });
  const [runbookReceiptForm, setRunbookReceiptForm] = useState({
    runbookReference: '',
    evidenceReference: '',
    humanCompletedRunbook: false,
    evidenceCaptured: false
  });
  const [runbookAuditReceipt, setRunbookAuditReceipt] = useState<RunbookAuditReceipt | null>(null);

  const emergencyPayrollArmingReady = Boolean(
    emergencyPayrollIntent.intentId.trim() &&
    emergencyPayrollIntent.signedArmingResolutionRef.trim() &&
    emergencyPayrollIntent.payPackReference.trim() &&
    emergencyPayrollIntent.evidenceHash.trim() &&
    emergencyPayrollIntent.humanOpsAuthority &&
    emergencyPayrollIntent.cfoApproval &&
    emergencyPayrollIntent.ceoApproval &&
    emergencyPayrollIntent.evidenceFrameworkIntact &&
    (emergencyPayrollIntent.flow === 'new-run-t0' || emergencyPayrollIntent.overrideBatchId.trim())
  );
  const emergencyPayrollArmingState = emergencyPayrollIntent.armingBound && emergencyPayrollArmingReady
    ? 'ARMED – NON-EXECUTING'
    : 'READINESS - FAIL CLOSED';

  const appendLog = (kind: 'error' | 'success', message: string, rail = '') => {
    const ts = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit', second: '2-digit' });
    setExecutionLog(prev => [...prev, { ts, kind, message, rail }]);
  };

  const updateEmergencyPayrollIntent = (updates: Partial<EmergencyPayrollIntent>) => {
    setEmergencyPayrollIntent(prev => ({ ...prev, ...updates, armingBound: false }));
  };

  const bindEmergencyPayrollIntent = () => {
    setError('');
    setSuccess('');
    if (!emergencyPayrollArmingReady) {
      const msg = 'Emergency Payroll remains in READINESS. Missing approval, evidence, arming resolution, or human authority.';
      setError(msg);
      appendLog('error', msg, 'PAYROLL_ARMING');
      return;
    }
    setEmergencyPayrollIntent(prev => ({ ...prev, armingBound: true }));
    const msg = 'Emergency Payroll intent bound: ARMED – NON-EXECUTING. No execution job or payment instruction was created.';
    setSuccess(msg);
    appendLog('success', msg, 'PAYROLL_ARMING');
  };

  const updateRunbookReceiptForm = (updates: Partial<typeof runbookReceiptForm>) => {
    setRunbookReceiptForm(prev => ({ ...prev, ...updates }));
    setRunbookAuditReceipt(null);
  };

  const runbookReceiptReady = Boolean(
    runbookReceiptForm.runbookReference.trim() &&
    runbookReceiptForm.evidenceReference.trim() &&
    runbookReceiptForm.humanCompletedRunbook &&
    runbookReceiptForm.evidenceCaptured
  );

  const generateRunbookAuditReceipt = () => {
    setError('');
    setSuccess('');
    if (!runbookReceiptReady) {
      const msg = 'Audit receipt remains fail-closed. Runbook reference, evidence reference, and both human attestations are required.';
      setError(msg);
      appendLog('error', msg, 'RUNBOOK_AUDIT');
      return;
    }

    const receipt = createRunbookAuditReceipt({
      runbookReference: runbookReceiptForm.runbookReference,
      evidenceReference: runbookReceiptForm.evidenceReference,
      generatedBy: user.email
    });
    setRunbookAuditReceipt(receipt);
    const msg = `Audit receipt ${receipt.receiptId} generated for review. No operational workflow was invoked.`;
    setSuccess(msg);
    appendLog('success', msg, 'RUNBOOK_AUDIT');
  };

  const downloadAuditReceipt = () => {
    if (!runbookAuditReceipt) return;
    downloadRunbookAuditReceipt(runbookAuditReceipt);
    appendLog('success', `Audit receipt ${runbookAuditReceipt.receiptId} downloaded.`, 'RUNBOOK_AUDIT');
  };

  const [paymentForm, setPaymentForm] = useState<{
    type: 'crypto' | 'vault' | 'payshap' | 'swift';
    amount: string;
    currency: string;
    recipient: string;
    sourceId: string;
    description: string;
    payshapProxyType: 'MOBILE' | 'ID' | 'EMAIL';
    payshapProxyValue: string;
    recipientBic: string;
    beneficiaryAccount: string;
    beneficiaryName: string;
  }>({
    type: 'crypto',
    amount: '',
    currency: 'USD',
    recipient: '',
    sourceId: '',
    description: '',
    payshapProxyType: 'MOBILE',
    payshapProxyValue: '',
    recipientBic: '',
    beneficiaryAccount: '',
    beneficiaryName: ''
  });

  useEffect(() => {
    fetchPaymentData();
  }, []);

  const fetchPaymentData = async () => {
    setLoading(true);
    setError('');
    try {
      const [walletsRes, paymentsRes] = await Promise.all([
        fetch('https://api.korenet.cloud/api/crypto/wallets', {
          headers: { 'Authorization': `Bearer ${user.token}` }
        }),
        fetch('https://api.korenet.cloud/api/payments/recent', {
          headers: { 'Authorization': `Bearer ${user.token}` }
        })
      ]);

      if (walletsRes.ok) {
        const walletsData = await walletsRes.json();
        setWallets(walletsData.wallets || []);
      }

      if (paymentsRes.ok) {
        const paymentsData = await paymentsRes.json();
        setRecentPayments(paymentsData.payments || []);
      }

      if (!walletsRes.ok && !paymentsRes.ok) {
        setWallets([]);
        setRecentPayments([]);
        const msg = 'Live payment services are unavailable. No demo data is shown.';
        setError(msg);
        appendLog('error', msg, 'DATA_FETCH');
      }
    } catch (err) {
      console.error('Error fetching payment data:', err);
      setWallets([]);
      setRecentPayments([]);
      const msg = 'Unable to load live payment data. No demo data is shown.';
      setError(msg);
      appendLog('error', msg, 'DATA_FETCH');
    } finally {
      setLoading(false);
    }
  };

  const resetPaymentForm = (type: 'crypto' | 'vault' | 'payshap' | 'swift' = 'crypto') => {
    setPaymentForm({
      type,
      amount: '',
      currency: type === 'payshap' ? 'ZAR' : 'USD',
      recipient: '',
      sourceId: '',
      description: '',
      payshapProxyType: 'MOBILE',
      payshapProxyValue: '',
      recipientBic: '',
      beneficiaryAccount: '',
      beneficiaryName: ''
    });
  };

  const getPaymentRequest = () => {
    const amount = parseFloat(paymentForm.amount);

    switch (paymentForm.type) {
      case 'payshap':
        return {
          endpoint: 'https://api.korenet.cloud/api/v1/payments/payshap/payment',
          body: {
            senderBic: paymentForm.sourceId,
            senderAccount: user.email,
            senderProxy: user.username,
            receiverBic: paymentForm.recipientBic,
            receiverAccount: paymentForm.beneficiaryAccount,
            receiverProxy: paymentForm.payshapProxyValue,
            amount,
            reference: paymentForm.description || paymentForm.recipient
          }
        };
      case 'swift':
        return {
          endpoint: 'https://api.korenet.cloud/api/transfer/swift-correspondent-transfer',
          body: {
            beneficiaryBic: paymentForm.recipientBic,
            beneficiaryAccount: paymentForm.beneficiaryAccount || null,
            beneficiaryName: paymentForm.beneficiaryName || paymentForm.recipient,
            amount,
            currency: paymentForm.currency,
            remittanceInfo: paymentForm.description || `SWIFT transfer to ${paymentForm.recipientBic}`,
            settlementType: 'T0'
          }
        };
      case 'vault':
        return {
          endpoint: 'https://api.korenet.cloud/api/transfer/vault-to-vault',
          body: {
            amount,
            currency: paymentForm.currency,
            recipient: paymentForm.recipient,
            sourceId: paymentForm.sourceId,
            description: paymentForm.description
          }
        };
      default:
        return {
          endpoint: 'https://api.korenet.cloud/api/transfer/crypto',
          body: {
            amount,
            currency: paymentForm.currency,
            recipient: paymentForm.recipient,
            sourceId: paymentForm.sourceId,
            description: paymentForm.description
          }
        };
    }
  };

  const getSuccessDetail = (data: any) => {
    const reference = data.transactionId || data.txnId || data.koreId || data.uetr;
    const badges = Array.isArray(data.badges) ? data.badges.join(', ') : '';
    if (!reference) {
      return 'Payment sent successfully.';
    }

    return `Payment sent successfully. Reference: ${reference}${badges ? ` | Badges: ${badges}` : ''}`;
  };

  const handleSendPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    try {
      const { endpoint, body } = getPaymentRequest();

      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${user.token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify(body)
      });

      const data = await response.json().catch(() => ({}));

      const rail = paymentForm.type.toUpperCase();
      if (response.ok) {
        const msg = getSuccessDetail(data);
        setSuccess(msg);
        appendLog('success', msg, rail);
        resetPaymentForm(paymentForm.type);
        fetchPaymentData();
      } else {
        const msg = data.error || 'Payment failed';
        setError(msg);
        appendLog('error', msg, rail);
      }
    } catch (err) {
      const msg = 'Live payment execution failed. No demo success was generated.';
      setError(msg);
      appendLog('error', msg, paymentForm.type.toUpperCase());
    }
  };

  const formatCurrency = (amount: number, currency: string) => {
    if (currency === 'BTC' || currency === 'ETH') {
      return `${amount.toFixed(8)} ${currency}`;
    }
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency === 'USDT' || currency === 'USDC' ? 'USD' : currency,
      minimumFractionDigits: 2
    }).format(amount);
  };

  const formatAddress = (address: string) => {
    if (address.length > 20) {
      return `${address.substring(0, 10)}...${address.substring(address.length - 8)}`;
    }
    return address;
  };

  const getNetworkIcon= (network: string) => {
    switch (network) {
      case 'bitcoin': return '₿';
      case 'ethereum': return 'Ξ';
      case 'tron': return '⚡';
      case 'polygon': return '🔷';
      case 'bsc': return '🟡';
      default: return '🔗';
    }
  };

  const renderOverview = () => (
    <div className="payments-overview">
      <div className="overview-summary">
        <div className="summary-card">
          <h3>Crypto Wallets</h3>
          <p className="summary-value">{wallets.filter(w => w.status === 'active').length}</p>
        </div>
        <div className="summary-card">
          <h3>Recent Payments</h3>
          <p className="summary-value">{recentPayments.length}</p>
        </div>
      </div>

      <div className="recent-activity">
        <h2>Recent Payments</h2>
        <div className="payments-list">
          {recentPayments.map(payment => (
            <div key={payment.id} className="payment-item">
              <div className="payment-info">
                <div className="payment-type-badge">{payment.type.toUpperCase()}</div>
                <div className="payment-details">
                  <p className="payment-recipient">{payment.recipient}</p>
                  {payment.badges && payment.badges.length > 0 && (
                    <div className="payment-badges">
                      {payment.badges.map((badge) => (
                        <span key={`${payment.id}-${badge}`} className="ecosystem-badge">{badge}</span>
                      ))}
                    </div>
                  )}
                  {payment.uetr && (
                    <p className="payment-uetr" title={payment.uetr}>UETR: {payment.uetr}</p>
                  )}
                  <p className="payment-time">{new Date(payment.timestamp).toLocaleString()}</p>
                </div>
              </div>
              <div className="payment-amount-status">
                <p className="payment-amount">{formatCurrency(payment.amount, payment.currency)}</p>
                <span className={`payment-status status-${payment.status}`}>
                  {payment.status.toUpperCase()}
                </span>
                <SovereignBinderButton
                  binderType="transaction"
                  title={`${payment.type.toUpperCase()} transaction binder`}
                  primaryId={payment.id}
                  subtitle={`Transaction binder for ${payment.recipient}`}
                  badges={payment.badges || ['LIVE', 'PAYMENTS']}
                  data={payment}
                  className="payment-binder-btn"
                  label="Binder"
                />
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );

  const renderCrypto= () => (
    <div className="crypto-section">
      <div className="section-header">
        <h2>Crypto Wallets</h2>
        <button className="btn-add">+ Add Wallet</button>
      </div>
      <div className="wallets-grid">
        {wallets.map(wallet => (
          <div key={wallet.id} className={`wallet-item wallet-${wallet.network}`}>
            <div className="wallet-header">
              <span className="wallet-icon">{getNetworkIcon(wallet.network)}</span>
              <div>
                <h3>{wallet.network.toUpperCase()}</h3>
                <p className="wallet-currency">{wallet.currency}</p>
              </div>
              <span className={`wallet-status status-${wallet.status}`}>
                {wallet.status.toUpperCase()}
              </span>
            </div>
            <div className="wallet-address">
              <p className="wallet-label">Address</p>
              <p className="wallet-address-value" title={wallet.address}>
                {formatAddress(wallet.address)}
              </p>
            </div>
            <div className="wallet-balance">
              <p className="wallet-label">Balance</p>
              <p className="wallet-balance-value">
                {formatCurrency(wallet.balance, wallet.currency)}
              </p>
            </div>
            <div className="wallet-actions">
              <button className="btn-wallet-action">Send</button>
              <button className="btn-wallet-action">Receive</button>
              <button className="btn-wallet-action">Swap</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );

  const renderSendPayment = () => (
    <div className="send-payment-section">
      <h2>Send Payment</h2>
      <form onSubmit={handleSendPayment} className="payment-form">
        <div className="form-group">
          <label>Payment Type</label>
          <select
            value={paymentForm.type}
            onChange={(e) => resetPaymentForm(e.target.value as 'crypto' | 'vault' | 'payshap' | 'swift')}
            aria-label="Payment type"
            title="Payment type"
            required
          >
            <option value="crypto">Crypto Transfer</option>
            <option value="vault">Vault Transfer</option>
            <option value="payshap">PayShap Instant</option>
            <option value="swift">SWIFT MT103</option>
          </select>
        </div>

        <div className="form-row">
          <div className="form-group">
            <label>Amount</label>
            <input
              type="number"
              value={paymentForm.amount}
              onChange={(e) => setPaymentForm({ ...paymentForm, amount: e.target.value })}
              placeholder="0.00"
              required
              min="0"
              step="0.01"
            />
          </div>
          <div className="form-group">
            <label>Currency</label>
            <select
              value={paymentForm.currency}
              onChange={(e) => setPaymentForm({ ...paymentForm, currency: e.target.value })}
              aria-label="Payment currency"
              title="Payment currency"
              required
            >
              {paymentForm.type === 'payshap' ? (
                <option value="ZAR">ZAR</option>
              ) : (
                <>
                  <option value="USD">USD</option>
                  <option value="EUR">EUR</option>
                  <option value="ZAR">ZAR</option>
                  <option value="GBP">GBP</option>
                  <option value="BTC">BTC</option>
                  <option value="ETH">ETH</option>
                  <option value="USDT">USDT</option>
                  <option value="USDC">USDC</option>
                </>
              )}
            </select>
          </div>
        </div>

        <div className="form-group">
          <label>
            {paymentForm.type === 'crypto'
              ? 'Select Wallet'
              : paymentForm.type === 'vault'
                ? 'Select Vault'
                : 'Sender Rail / Bank'}
          </label>
          <select
            value={paymentForm.sourceId}
            onChange={(e) => setPaymentForm({ ...paymentForm, sourceId: e.target.value })}
            aria-label="Payment source"
            title="Payment source"
            required={paymentForm.type !== 'swift'}
          >
            <option value="">Select source...</option>
            {paymentForm.type === 'crypto' && wallets.map(wallet => (
              <option key={wallet.id} value={wallet.id}>
                {wallet.network.toUpperCase()} - {formatCurrency(wallet.balance, wallet.currency)}
              </option>
            ))}
            {paymentForm.type === 'vault' && (
              <>
                <option value="INVESTEC-NOSTRO-MARJORIE-20B">Investec Nostro — ZAR 20B</option>
                <option value="ABSA-NOSTRO-SOVEREIGN-20251203">Absa Nostro — ZAR</option>
                <option value="STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203">Standard Bank Vostro — ZAR</option>
                <option value="FNB-ZAR-VAULT-TREASURY-627921">FNB Vostro — ZAR 500B</option>
                <option value="NEDBANK-SOVEREIGN-PERPETUAL-20251203">Nedbank Vostro — ZAR</option>
                <option value="CAPITEC-SOVEREIGN-PERPETUAL-20251203">Capitec Vostro — ZAR</option>
                <option value="CITIBANK-SOVEREIGN-PERPETUAL-20251203">Citibank Vostro — USD</option>
                <option value="JPMORGAN-SOVEREIGN-PERPETUAL-20251203">JPMorgan Vostro — USD</option>
                <option value="BOA-SOVEREIGN-PERPETUAL-20251203">Bank of America Vostro — USD</option>
                <option value="HSBC-UK-SOVEREIGN-PERPETUAL-20251203">HSBC Vostro — GBP/USD</option>
                <option value="LLOYDS-SOVEREIGN-PERPETUAL-20251203">Lloyds Vostro — GBP</option>
                <option value="DEUTSCHE-SOVEREIGN-PERPETUAL-20251203">Deutsche Bank Vostro — EUR</option>
                <option value="ABN-AMRO-SOVEREIGN-PERPETUAL-20251203">ABN AMRO Vostro — EUR</option>
                <option value="UBS-SOVEREIGN-PERPETUAL-20251203">UBS Vostro — CHF</option>
                <option value="MACQUARIE-SOVEREIGN-PERPETUAL-20251203">Macquarie Vostro — AUD</option>
                <option value="BOCHK-SOVEREIGN-PERPETUAL-20251203">BOCHK Vostro — HKD/CNY</option>
              </>
            )}
            {paymentForm.type === 'payshap' && (
              <>
                <option value="IVESZAJJXXX">Investec Bank (50023258486)</option>
                <option value="SBZAZAJJ">Standard Bank (05100727463)</option>
                <option value="ABSAZAJJ">Absa Bank (6320050036972)</option>
                <option value="FIRNZAJJ">FNB (62792142095)</option>
                <option value="NEDSZAJJ">Nedbank (19870727451)</option>
                <option value="CABLZAJJ">Capitec Bank (1560706447)</option>
                <option value="AFRCZAJJ">African Bank (43000727501)</option>
                <option value="BIDBZAJJ">Bidvest Bank (46200751291)</option>
                <option value="ITHLZAJJ">Ithala SOC (9500000762490666)</option>
              </>
            )}
          </select>
        </div>

        {paymentForm.type === 'payshap' && (
          <div className="form-row">
            <div className="form-group">
              <label>PayShap Proxy Type</label>
              <select
                value={paymentForm.payshapProxyType}
                onChange={(e) => setPaymentForm({ ...paymentForm, payshapProxyType: e.target.value as 'MOBILE' | 'ID' | 'EMAIL' })}
                aria-label="PayShap proxy type"
                title="PayShap proxy type"
                required
              >
                <option value="MOBILE">Mobile</option>
                <option value="ID">ID</option>
                <option value="EMAIL">Email</option>
              </select>
            </div>
            <div className="form-group">
              <label>PayShap ID</label>
              <input
                type="text"
                value={paymentForm.payshapProxyValue}
                onChange={(e) => setPaymentForm({ ...paymentForm, payshapProxyValue: e.target.value })}
                placeholder="Cellphone, ID number, or email"
                required
              />
            </div>
          </div>
        )}

        {(paymentForm.type === 'payshap' || paymentForm.type === 'swift') && (
          <div className="form-row">
            <div className="form-group">
              <label>Recipient BIC</label>
              <input
                type="text"
                value={paymentForm.recipientBic}
                onChange={(e) => setPaymentForm({ ...paymentForm, recipientBic: e.target.value.toUpperCase() })}
                placeholder="e.g. SBZAZAJJ"
                required
              />
            </div>
            <div className="form-group">
              <label>{paymentForm.type === 'swift' ? 'Beneficiary Account (Optional)' : 'Resolved Account (Optional)'}</label>
              <input
                type="text"
                value={paymentForm.beneficiaryAccount}
                onChange={(e) => setPaymentForm({ ...paymentForm, beneficiaryAccount: e.target.value })}
                placeholder={paymentForm.type === 'swift' ? 'Leave blank for BIC-only MT103' : 'Optional account override'}
              />
            </div>
          </div>
        )}

        {(paymentForm.type === 'payshap' || paymentForm.type === 'swift') && (
          <div className="form-group">
            <label>Beneficiary Name</label>
            <input
              type="text"
              value={paymentForm.beneficiaryName}
              onChange={(e) => setPaymentForm({ ...paymentForm, beneficiaryName: e.target.value })}
              placeholder="Legal beneficiary name"
              required={paymentForm.type === 'swift'}
            />
          </div>
        )}

        <div className="form-group">
          <label>
            {paymentForm.type === 'crypto'
              ? 'Recipient Address'
              : paymentForm.type === 'vault'
                ? 'Recipient'
                : paymentForm.type === 'swift'
                  ? 'Recipient Descriptor'
                  : 'Recipient Reference'}
          </label>
          <input
            type="text"
            value={paymentForm.recipient}
            onChange={(e) => setPaymentForm({ ...paymentForm, recipient: e.target.value })}
            placeholder={
              paymentForm.type === 'crypto'
                ? '0x... or bc1... or T...'
                : paymentForm.type === 'swift'
                  ? 'Counterparty or transfer reference'
                  : 'Recipient name or ID'
            }
            required
          />
        </div>

        {(paymentForm.type === 'payshap' || paymentForm.type === 'swift') && (
          <div className="integration-badges-row">
            <span className="ecosystem-badge">LIVE</span>
            <span className="ecosystem-badge">ORCHESTRATED</span>
            <span className="ecosystem-badge">VALIDATED</span>
            <span className="ecosystem-badge">MONITORED</span>
            {paymentForm.type === 'payshap' && <span className="ecosystem-badge">PAYSHAP</span>}
            {paymentForm.type === 'swift' && <span className="ecosystem-badge">MT103</span>}
          </div>
        )}

        <div className="form-group">
          <label>Description (Optional)</label>
          <textarea
            value={paymentForm.description}
            onChange={(e) => setPaymentForm({ ...paymentForm, description: e.target.value })}
            placeholder="Payment description or notes"
            rows={3}
          />
        </div>

        <button type="submit" className="btn-send-payment">
          Send Payment
        </button>
      </form>
    </div>
  );

  const renderEmergencyPayroll = () => (
    <div className="emergency-payroll-section">
      <div className="emergency-payroll-header">
        <div>
          <h2>Emergency Payroll Arming</h2>
          <p>READINESS to ARMING only. This screen binds intent and cannot submit execution jobs.</p>
        </div>
        <span className={`emergency-payroll-state ${emergencyPayrollIntent.armingBound ? 'armed' : 'readiness'}`}>
          {emergencyPayrollArmingState}
        </span>
      </div>

      <div className="emergency-payroll-grid">
        <div className="emergency-payroll-card">
          <h3>Intent Flow</h3>
          <div className="form-group">
            <label>Capability</label>
            <select
              value={emergencyPayrollIntent.flow}
              onChange={(e) => updateEmergencyPayrollIntent({ flow: e.target.value as EmergencyPayrollFlow })}
              aria-label="Emergency payroll arming flow"
              title="Emergency payroll arming flow"
            >
              <option value="new-run-t0">Emergency Payroll - New Run (T+0)</option>
              <option value="override-existing-batch">Emergency Payroll - Override Existing Batch</option>
            </select>
          </div>
          <div className="form-group">
            <label>Intent ID</label>
            <input
              type="text"
              value={emergencyPayrollIntent.intentId}
              onChange={(e) => updateEmergencyPayrollIntent({ intentId: e.target.value })}
              placeholder="EP-ARMING-INTENT-..."
            />
          </div>
          {emergencyPayrollIntent.flow === 'override-existing-batch' && (
            <div className="form-group">
              <label>Existing Batch ID</label>
              <input
                type="text"
                value={emergencyPayrollIntent.overrideBatchId}
                onChange={(e) => updateEmergencyPayrollIntent({ overrideBatchId: e.target.value })}
                placeholder="Batch identifier to override"
              />
            </div>
          )}
          <div className="form-group">
            <label>Signed Arming Resolution Reference</label>
            <input
              type="text"
              value={emergencyPayrollIntent.signedArmingResolutionRef}
              onChange={(e) => updateEmergencyPayrollIntent({ signedArmingResolutionRef: e.target.value })}
              placeholder="Signed resolution reference"
            />
          </div>
        </div>

        <div className="emergency-payroll-card">
          <h3>Pay Pack v7.7.7 Evidence</h3>
          <div className="form-group">
            <label>Pay Pack Reference</label>
            <input
              type="text"
              value={emergencyPayrollIntent.payPackReference}
              onChange={(e) => updateEmergencyPayrollIntent({ payPackReference: e.target.value })}
              placeholder="Pay Pack v7.7.7 reference or hash"
            />
          </div>
          <div className="form-group">
            <label>Evidence Hash</label>
            <input
              type="text"
              value={emergencyPayrollIntent.evidenceHash}
              onChange={(e) => updateEmergencyPayrollIntent({ evidenceHash: e.target.value })}
              placeholder="SHA-256 evidence hash"
            />
          </div>
          <label className="emergency-payroll-check">
            <input
              type="checkbox"
              checked={emergencyPayrollIntent.evidenceFrameworkIntact}
              onChange={(e) => updateEmergencyPayrollIntent({ evidenceFrameworkIntact: e.target.checked })}
            />
            Evidence framework intact and complete
          </label>
        </div>

        <div className="emergency-payroll-card">
          <h3>Non-Delegable Human Gate</h3>
          <label className="emergency-payroll-check">
            <input
              type="checkbox"
              checked={emergencyPayrollIntent.humanOpsAuthority}
              onChange={(e) => updateEmergencyPayrollIntent({ humanOpsAuthority: e.target.checked })}
            />
            Human Ops authority present
          </label>
          <label className="emergency-payroll-check">
            <input
              type="checkbox"
              checked={emergencyPayrollIntent.cfoApproval}
              onChange={(e) => updateEmergencyPayrollIntent({ cfoApproval: e.target.checked })}
            />
            CFO approval present
          </label>
          <label className="emergency-payroll-check">
            <input
              type="checkbox"
              checked={emergencyPayrollIntent.ceoApproval}
              onChange={(e) => updateEmergencyPayrollIntent({ ceoApproval: e.target.checked })}
            />
            CEO approval present
          </label>
        </div>
      </div>

      <div className="emergency-payroll-safety">
        <div>Runbooks are registered, execution-disabled, and eligible only after arming.</div>
        <div>No payroll schedule, payment rail, bank instruction, retry, cron, or fund movement is created.</div>
        <button
          type="button"
          className="btn-bind-intent"
          disabled={!emergencyPayrollArmingReady}
          onClick={bindEmergencyPayrollIntent}
        >
          Bind Intent Only
        </button>
      </div>

      <section className="runbook-receipt-card" aria-labelledby="runbook-receipt-title">
        <div className="runbook-receipt-header">
          <div>
            <h3 id="runbook-receipt-title">Human Runbook Audit Receipt</h3>
            <p>Existing approved workflow remains separate.</p>
          </div>
          <span className={`runbook-receipt-state ${runbookAuditReceipt ? 'ready' : 'pending'}`}>
            <span className="runbook-receipt-light" aria-hidden="true" />
            {runbookAuditReceipt ? 'RECEIPT READY FOR REVIEW' : 'EVIDENCE REQUIRED'}
          </span>
        </div>

        <div className="runbook-receipt-form">
          <div className="form-group">
            <label htmlFor="completed-runbook-reference">Human-completed runbook reference</label>
            <input
              id="completed-runbook-reference"
              type="text"
              value={runbookReceiptForm.runbookReference}
              onChange={(event) => updateRunbookReceiptForm({ runbookReference: event.target.value })}
              placeholder="RB-..."
            />
          </div>
          <div className="form-group">
            <label htmlFor="captured-evidence-reference">Captured evidence reference</label>
            <input
              id="captured-evidence-reference"
              type="text"
              value={runbookReceiptForm.evidenceReference}
              onChange={(event) => updateRunbookReceiptForm({ evidenceReference: event.target.value })}
              placeholder="File, receipt, log, or system-of-record reference"
            />
          </div>
          <label className="emergency-payroll-check">
            <input
              type="checkbox"
              checked={runbookReceiptForm.humanCompletedRunbook}
              onChange={(event) => updateRunbookReceiptForm({ humanCompletedRunbook: event.target.checked })}
            />
            Human completed runbook
          </label>
          <label className="emergency-payroll-check">
            <input
              type="checkbox"
              checked={runbookReceiptForm.evidenceCaptured}
              onChange={(event) => updateRunbookReceiptForm({ evidenceCaptured: event.target.checked })}
            />
            Evidence captured
          </label>
        </div>

        <div className="runbook-receipt-boundary">{RUNBOOK_RECEIPT_BOUNDARY}</div>
        <div className="runbook-receipt-actions">
          <button
            type="button"
            className="btn-generate-receipt"
            disabled={!runbookReceiptReady}
            onClick={generateRunbookAuditReceipt}
          >
            Generate audit receipt
          </button>
          <button
            type="button"
            className="btn-download-receipt"
            disabled={!runbookAuditReceipt}
            onClick={downloadAuditReceipt}
          >
            Download receipt JSON
          </button>
        </div>

        {runbookAuditReceipt && (
          <div className="runbook-receipt-output">
            <div className="runbook-receipt-correlation">
              <span>Correlation ID</span>
              <code>{runbookAuditReceipt.correlationId}</code>
            </div>
            <pre aria-label="Audit receipt JSON">{serializeRunbookAuditReceipt(runbookAuditReceipt)}</pre>
          </div>
        )}
      </section>
    </div>
  );

  return (
    <div className="payments-management-container">
      <div className="payments-header">
        <h1>Payments & Crypto</h1>
        <p>Manage your payments and crypto wallets for {user.email}</p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      {executionLog.length > 0 && (
        <div className="execution-log-block">
          <div className="execution-log-header">
            <span className="execution-log-title">
              Execution Log
              <span className={`execution-log-badge ${executionLog.some(e => e.kind === 'error') ? 'has-errors' : 'all-ok'}`}>
                {executionLog.filter(e => e.kind === 'error').length} error{executionLog.filter(e => e.kind === 'error').length !== 1 ? 's' : ''}
                {executionLog.filter(e => e.kind === 'success').length > 0 &&
                  ` · ${executionLog.filter(e => e.kind === 'success').length} ok`}
              </span>
            </span>
            <div className="execution-log-actions">
              <button
                className="execution-log-toggle"
                onClick={() => setLogExpanded(x => !x)}
                title={logExpanded ? 'Collapse' : 'Expand'}
              >
                {logExpanded ? '▲' : '▼'}
              </button>
              <button
                className="execution-log-clear"
                onClick={() => { setExecutionLog([]); }}
                title="Clear log"
              >
                Clear
              </button>
            </div>
          </div>
          {logExpanded && (
            <div className="execution-log-entries">
              {executionLog.map((entry, i) => (
                <div key={i} className={`execution-log-entry log-${entry.kind}`}>
                  <span className="log-ts">{entry.ts}</span>
                  {entry.rail && <span className="log-rail">{entry.rail}</span>}
                  <span className="log-msg">{entry.message}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="payments-tabs">
        <button
          className={`tab ${activeTab === 'overview' ? 'active' : ''}`}
          onClick={() => setActiveTab('overview')}
        >
          Overview
        </button>
        <button
          className={`tab ${activeTab === 'crypto' ? 'active' : ''}`}
          onClick={() => setActiveTab('crypto')}
        >
          Crypto
        </button>
        <button
          className={`tab ${activeTab === 'send' ? 'active' : ''}`}
          onClick={() => setActiveTab('send')}
        >
          Send Payment
        </button>
        <button
          className={`tab ${activeTab === 'razorpay' ? 'active' : ''}`}
          onClick={() => setActiveTab('razorpay')}
        >
          Razorpay
        </button>
        <button
          className={`tab ${activeTab === 'emergencyPayroll' ? 'active' : ''}`}
          onClick={() => setActiveTab('emergencyPayroll')}
        >
          Emergency Payroll
        </button>
      </div>

      <div className="payments-content">
        {loading ? (
          <div className="loading-state">
            <div className="spinner"></div>
            <p>Loading payment data...</p>
          </div>
        ) : (
          <>
            {activeTab === 'overview' && renderOverview()}
            {activeTab === 'crypto' && renderCrypto()}
            {activeTab === 'send' && renderSendPayment()}
            {activeTab === 'emergencyPayroll' && renderEmergencyPayroll()}
            {activeTab === 'razorpay' && (
              <RazorpayCheckout
                token={user.token}
                onPaymentSuccess={(result) => {
                  setSuccess(`Razorpay payment successful: ${result.paymentId}`);
                }}
                onPaymentError={(err) => {
                  setError(`Razorpay payment error: ${err}`);
                }}
              />
            )}
          </>
        )}
      </div>
    </div>
  );
};

export default PaymentsManagement;
