import React, { useMemo, useState } from 'react';
import { API_BASE_URL } from '../services/api';
import './UnifiedAccountsManagement.css';
import SovereignBinderButton from './SovereignBinderButton';

interface User {
  email: string;
  username: string;
  token: string;
  isVIP: boolean;
  permissions: string[];
}

interface UnifiedAccount {
  vaultId: string;
  koreId: string;
  accountName: string;
  role: string;
  currency: string;
  koreNetAvailableBalance: number;
  koreNetPendingBalance: number;
  bankAvailableBalance: number;
  bankPendingBalance: number;
  treasuryReserveBalance: number;
  totalAvailableBalance: number;
  totalBalance: number;
  bankName?: string;
  bankAccountNumber?: string;
  bankSwiftCode?: string;
  bankAccountLinked: boolean;
  isReconciled: boolean;
  lastReconciliationId?: string;
  asOf: string;
  badges?: string[];
  validation?: {
    status?: string;
    checks?: string[];
  };
}

interface UnifiedSummary {
  koreId: string;
  accounts: UnifiedAccount[];
  totalKoreNetBalance: number;
  totalBankBalance: number;
  totalTreasuryReserve: number;
  grandTotal: number;
  currency: string;
  asOf: string;
  badges?: string[];
  validation?: {
    status?: string;
    checks?: string[];
  };
}

interface UnifiedAccountsManagementProps {
  user: User;
}

interface ExistingAccountCreditLineResponse {
  success: boolean;
  operationId: string;
  operationKoreId: string;
  bankName: string;
  accountNumber: string;
  holderName: string;
  creditLineId: string;
  amount: number;
  currency: string;
  status: string;
  message: string;
  bankAccountPairingId: string;
  vaultId: string;
  universalLickAuthenticated: boolean;
  sovereignLickAuthenticated: boolean;
  activationPayload?: unknown;
  initiatedAt: string;
}

interface CardActivationResponse {
  success: boolean;
  cardId: string;
  message?: string;
  status: string;
  activatedAt: string;
}

interface CardFundingResponse {
  success: boolean;
  cardId: string;
  transactionId: string;
  amount: number;
  currency: string;
  status: string;
  fundedAt: string;
}

const ecosystemBadges = [
  'LIVE',
  'UNIFIED_ACCOUNTS',
  'ORCHESTRATED',
  'CROSS_INTEGRATED',
  'VALIDATED',
  'MONITORED',
  'AUTOMATED',
  'GLOBAL_AUDIT',
  'WORLD_EXPERT',
  'GRANDMASTER',
  'QUANTUM',
  'SOVEREIGN',
  'SYMBOLIC',
  'PASSPORT',
  'CELESTIAL'
];

const formatMoney = (amount: number, currency: string) =>
  new Intl.NumberFormat('en-US', {
    style: 'currency',
    currency: currency || 'USD',
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  }).format(amount || 0);

const UnifiedAccountsManagement: React.FC<UnifiedAccountsManagementProps> = ({ user }) => {
  const [koreId, setKoreId] = useState(user.username || '');
  const [vaultId, setVaultId] = useState('');
  const [currency, setCurrency] = useState('USD');
  const [summary, setSummary] = useState<UnifiedSummary | null>(null);
  const [balance, setBalance] = useState<UnifiedAccount | null>(null);
  const [loadingSummary, setLoadingSummary] = useState(false);
  const [loadingBalance, setLoadingBalance] = useState(false);
  const [linking, setLinking] = useState(false);
  const [paying, setPaying] = useState(false);
  const [activatingCreditLine, setActivatingCreditLine] = useState(false);
  const [activatingCard, setActivatingCard] = useState(false);
  const [fundingCard, setFundingCard] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [creditLineActivation, setCreditLineActivation] = useState<ExistingAccountCreditLineResponse | null>(null);
  const [cardActivation, setCardActivation] = useState<CardActivationResponse | null>(null);
  const [cardFunding, setCardFunding] = useState<CardFundingResponse | null>(null);
  const [linkForm, setLinkForm] = useState({
    vaultId: '',
    koreId: user.username || '',
    role: 'Nostro',
    bankName: '',
    swiftCode: '',
    accountNumber: '',
    currency: 'USD',
    jurisdiction: ''
  });
  const [paymentForm, setPaymentForm] = useState({
    sourceVaultId: '',
    destinationVaultId: '',
    destinationBankAccountNumber: '',
    amount: '',
    currency: 'USD',
    description: '',
    koreId: user.username || ''
  });
  const [creditLineForm, setCreditLineForm] = useState({
    bankName: '',
    accountNumber: '',
    holderName: user.username || '',
    branchCode: '',
    swiftCode: '',
    amount: '',
    currency: 'ZAR',
    tenorYears: '5',
    interestRate: ''
  });
  const [cardActivationForm, setCardActivationForm] = useState({
    cardId: '',
    vaultId: '',
    cardholderName: user.username || ''
  });
  const [cardFundingForm, setCardFundingForm] = useState({
    cardId: '',
    vaultId: '',
    amount: '',
    currency: 'GBP'
  });

  const authHeaders = useMemo(() => ({
    Authorization: `Bearer ${user.token}`,
    'Content-Type': 'application/json'
  }), [user.token]);

  const clearMessages = () => {
    setError('');
    setSuccess('');
  };

  const fetchSummary = async () => {
    if (!koreId.trim()) {
      setError('Kore ID is required for unified account lookup.');
      return;
    }

    clearMessages();
    setLoadingSummary(true);
    try {
      const response = await fetch(`${API_BASE_URL}/UnifiedAccounts/summary/${encodeURIComponent(koreId.trim())}`, {
        headers: authHeaders
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || 'Failed to load unified account summary.');
      }
      setSummary(data as UnifiedSummary);
    } catch (err) {
      setSummary(null);
      setError(err instanceof Error ? err.message : 'Failed to load unified account summary.');
    } finally {
      setLoadingSummary(false);
    }
  };

  const fetchBalance = async () => {
    if (!vaultId.trim()) {
      setError('Vault ID is required for unified balance lookup.');
      return;
    }

    clearMessages();
    setLoadingBalance(true);
    try {
      const response = await fetch(`${API_BASE_URL}/UnifiedAccounts/${encodeURIComponent(vaultId.trim())}/balance?currency=${encodeURIComponent(currency)}`, {
        headers: authHeaders
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || 'Failed to load unified balance.');
      }
      setBalance(data as UnifiedAccount);
    } catch (err) {
      setBalance(null);
      setError(err instanceof Error ? err.message : 'Failed to load unified balance.');
    } finally {
      setLoadingBalance(false);
    }
  };

  const linkBankAccount = async (event: React.FormEvent) => {
    event.preventDefault();
    clearMessages();
    setLinking(true);
    try {
      const response = await fetch(`${API_BASE_URL}/UnifiedAccounts/link-bank`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify(linkForm)
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || 'Failed to link bank account.');
      }
      setSuccess(`Linked ${linkForm.bankName} account to vault ${data.vaultId || linkForm.vaultId}. Nostro account: ${data.nostroAccountId || 'created'}.`);
      fetchSummary();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to link bank account.');
    } finally {
      setLinking(false);
    }
  };

  const initiateUnifiedPayment = async (event: React.FormEvent) => {
    event.preventDefault();
    clearMessages();
    setPaying(true);
    try {
      const response = await fetch(`${API_BASE_URL}/UnifiedAccounts/pay`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify({
          ...paymentForm,
          amount: parseFloat(paymentForm.amount)
        })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || 'Failed to initiate unified payment.');
      }
      setSuccess(`Unified payment ${data.paymentId || 'created'} routed to ${data.routedTo || 'target rail'}.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to initiate unified payment.');
    } finally {
      setPaying(false);
    }
  };

  const activateExistingCreditLine = async (event: React.FormEvent) => {
    event.preventDefault();
    clearMessages();
    setActivatingCreditLine(true);
    try {
      const response = await fetch(`${API_BASE_URL}/credit-facilities/activate-existing`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify({
          bankName: creditLineForm.bankName,
          accountNumber: creditLineForm.accountNumber,
          holderName: creditLineForm.holderName,
          branchCode: creditLineForm.branchCode || undefined,
          swiftCode: creditLineForm.swiftCode || undefined,
          amount: parseFloat(creditLineForm.amount),
          currency: creditLineForm.currency,
          tenorYears: creditLineForm.tenorYears ? parseInt(creditLineForm.tenorYears, 10) : undefined,
          interestRate: creditLineForm.interestRate ? parseFloat(creditLineForm.interestRate) : undefined,
        })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || 'Failed to activate existing account credit line.');
      }
      setCreditLineActivation(data as ExistingAccountCreditLineResponse);
      setSuccess(`Credit line ${data.creditLineId || 'activation'} initiated for ${creditLineForm.bankName} account ${creditLineForm.accountNumber}.`);
    } catch (err) {
      setCreditLineActivation(null);
      setError(err instanceof Error ? err.message : 'Failed to activate existing account credit line.');
    } finally {
      setActivatingCreditLine(false);
    }
  };

  const activateCard = async (event: React.FormEvent) => {
    event.preventDefault();
    clearMessages();
    setActivatingCard(true);
    try {
      const response = await fetch(`${API_BASE_URL}/cards/orchestrate/activate`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify(cardActivationForm)
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || 'Failed to activate card.');
      }
      setCardActivation(data as CardActivationResponse);
      setSuccess(`Card ${data.cardId || cardActivationForm.cardId} activation submitted.`);
    } catch (err) {
      setCardActivation(null);
      setError(err instanceof Error ? err.message : 'Failed to activate card.');
    } finally {
      setActivatingCard(false);
    }
  };

  const fundCard = async (event: React.FormEvent) => {
    event.preventDefault();
    clearMessages();
    setFundingCard(true);
    try {
      const response = await fetch(`${API_BASE_URL}/cards/orchestrate/fund`, {
        method: 'POST',
        headers: authHeaders,
        body: JSON.stringify({
          ...cardFundingForm,
          amount: parseFloat(cardFundingForm.amount)
        })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.error || 'Failed to fund card.');
      }
      setCardFunding(data as CardFundingResponse);
      setSuccess(`Card ${data.cardId || cardFundingForm.cardId} funded with ${cardFundingForm.amount} ${cardFundingForm.currency}.`);
    } catch (err) {
      setCardFunding(null);
      setError(err instanceof Error ? err.message : 'Failed to fund card.');
    } finally {
      setFundingCard(false);
    }
  };

  return (
    <div className="unified-accounts-container">
      <div className="unified-accounts-header">
        <div>
          <h1>Unified Accounts</h1>
          <p>One surface for KoreNet, bank-linked, treasury, and settlement account activity.</p>
        </div>
        <div className="badge-row">
          {ecosystemBadges.map((badge) => (
            <span key={badge} className="ecosystem-badge">{badge}</span>
          ))}
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="unified-grid two-column">
        <section className="panel">
          <h2>Account Summary</h2>
          <div className="field-row">
            <label htmlFor="summary-kore-id">Kore ID</label>
            <input id="summary-kore-id" value={koreId} onChange={(e) => setKoreId(e.target.value)} placeholder="Enter Kore ID" />
          </div>
          <button onClick={fetchSummary} disabled={loadingSummary} className="primary-btn">
            {loadingSummary ? 'Loading Summary...' : 'Load Unified Summary'}
          </button>
          {summary && (
            <SovereignBinderButton
              binderType="report"
              title="Unified accounts summary binder"
              primaryId={summary.koreId}
              subtitle="Aggregated unified account report binder"
              badges={summary.badges || ecosystemBadges}
              data={summary}
              className="primary-btn"
            />
          )}

          {summary && (
            <>
              <div className="summary-cards">
                <div className="summary-card">
                  <span className="label">KoreNet</span>
                  <strong>{formatMoney(summary.totalKoreNetBalance, summary.currency)}</strong>
                </div>
                <div className="summary-card">
                  <span className="label">Bank</span>
                  <strong>{formatMoney(summary.totalBankBalance, summary.currency)}</strong>
                </div>
                <div className="summary-card">
                  <span className="label">Treasury</span>
                  <strong>{formatMoney(summary.totalTreasuryReserve, summary.currency)}</strong>
                </div>
                <div className="summary-card grand-total">
                  <span className="label">Grand Total</span>
                  <strong>{formatMoney(summary.grandTotal, summary.currency)}</strong>
                </div>
              </div>

              <div className="data-table-wrap">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Vault</th>
                      <th>Role</th>
                      <th>Linked Bank</th>
                      <th>Total Available</th>
                      <th>Reconciled</th>
                      <th>Binder</th>
                    </tr>
                  </thead>
                  <tbody>
                    {summary.accounts.map((account) => (
                      <tr key={`${account.vaultId}-${account.role}`}>
                        <td>
                          <div className="cell-strong">{account.accountName || account.vaultId}</div>
                          <div className="cell-subtle">{account.vaultId}</div>
                        </td>
                        <td>{account.role}</td>
                        <td>
                          <div>{account.bankName || 'Not linked'}</div>
                          <div className="cell-subtle">{account.bankSwiftCode || 'No SWIFT'}</div>
                        </td>
                        <td>{formatMoney(account.totalAvailableBalance, account.currency)}</td>
                        <td>{account.isReconciled ? 'Yes' : 'No'}</td>
                        <td>
                          <SovereignBinderButton
                            binderType="record"
                            title={`${account.accountName || account.vaultId} account binder`}
                            primaryId={account.vaultId}
                            subtitle={`Unified account binder for role ${account.role}`}
                            badges={summary.badges || ecosystemBadges}
                            data={account}
                            label="Binder"
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>

        <section className="panel">
          <h2>Vault Balance</h2>
          <div className="field-grid">
            <div className="field-row">
              <label htmlFor="balance-vault-id">Vault ID</label>
              <input id="balance-vault-id" value={vaultId} onChange={(e) => setVaultId(e.target.value)} placeholder="Enter vault ID" />
            </div>
            <div className="field-row">
              <label htmlFor="balance-currency">Currency</label>
              <select id="balance-currency" value={currency} onChange={(e) => setCurrency(e.target.value)} aria-label="Unified account currency" title="Unified account currency">
                <option value="USD">USD</option>
                <option value="EUR">EUR</option>
                <option value="ZAR">ZAR</option>
                <option value="GBP">GBP</option>
              </select>
            </div>
          </div>
          <button onClick={fetchBalance} disabled={loadingBalance} className="primary-btn">
            {loadingBalance ? 'Loading Balance...' : 'Load Unified Balance'}
          </button>
          {balance && (
            <SovereignBinderButton
              binderType="record"
              title={`${balance.accountName || balance.vaultId} balance binder`}
              primaryId={balance.vaultId}
              subtitle="Unified balance evidence binder"
              badges={balance.badges || ecosystemBadges}
              data={balance}
              className="primary-btn"
            />
          )}

          {balance && (
            <div className="detail-stack">
              <div className="detail-row"><span>Account</span><strong>{balance.accountName || balance.vaultId}</strong></div>
              <div className="detail-row"><span>KoreNet Available</span><strong>{formatMoney(balance.koreNetAvailableBalance, balance.currency)}</strong></div>
              <div className="detail-row"><span>Bank Available</span><strong>{formatMoney(balance.bankAvailableBalance, balance.currency)}</strong></div>
              <div className="detail-row"><span>Treasury Reserve</span><strong>{formatMoney(balance.treasuryReserveBalance, balance.currency)}</strong></div>
              <div className="detail-row"><span>Total Balance</span><strong>{formatMoney(balance.totalBalance, balance.currency)}</strong></div>
              <div className="detail-row"><span>Reconciliation</span><strong>{balance.lastReconciliationId || 'Pending'}</strong></div>
            </div>
          )}
        </section>
      </div>

      <div className="unified-grid two-column">
        <section className="panel">
          <h2>Link Bank Account</h2>
          <form onSubmit={linkBankAccount} className="form-stack">
            <div className="field-grid">
              <div className="field-row"><label htmlFor="link-vault-id">Vault ID</label><input id="link-vault-id" value={linkForm.vaultId} onChange={(e) => setLinkForm({ ...linkForm, vaultId: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="link-kore-id">Kore ID</label><input id="link-kore-id" value={linkForm.koreId} onChange={(e) => setLinkForm({ ...linkForm, koreId: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="link-role">Role</label><select id="link-role" value={linkForm.role} onChange={(e) => setLinkForm({ ...linkForm, role: e.target.value })} aria-label="Linked bank role" title="Linked bank role"><option value="Nostro">Nostro</option><option value="Treasury">Treasury</option><option value="TrustedBeneficiary">Trusted Beneficiary</option><option value="Settlement">Settlement</option></select></div>
              <div className="field-row"><label htmlFor="link-currency">Currency</label><input id="link-currency" value={linkForm.currency} onChange={(e) => setLinkForm({ ...linkForm, currency: e.target.value.toUpperCase() })} required /></div>
              <div className="field-row"><label htmlFor="link-bank-name">Bank Name</label><input id="link-bank-name" value={linkForm.bankName} onChange={(e) => setLinkForm({ ...linkForm, bankName: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="link-swift">SWIFT / BIC</label><input id="link-swift" value={linkForm.swiftCode} onChange={(e) => setLinkForm({ ...linkForm, swiftCode: e.target.value.toUpperCase() })} required /></div>
              <div className="field-row"><label htmlFor="link-account-number">Account Number</label><input id="link-account-number" value={linkForm.accountNumber} onChange={(e) => setLinkForm({ ...linkForm, accountNumber: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="link-jurisdiction">Jurisdiction</label><input id="link-jurisdiction" value={linkForm.jurisdiction} onChange={(e) => setLinkForm({ ...linkForm, jurisdiction: e.target.value })} /></div>
            </div>
            <button type="submit" disabled={linking} className="primary-btn">{linking ? 'Linking...' : 'Link Bank Account'}</button>
          </form>
        </section>

        <section className="panel">
          <h2>Initiate Unified Payment</h2>
          <form onSubmit={initiateUnifiedPayment} className="form-stack">
            <div className="field-grid">
              <div className="field-row"><label htmlFor="payment-source-vault">Source Vault</label><input id="payment-source-vault" value={paymentForm.sourceVaultId} onChange={(e) => setPaymentForm({ ...paymentForm, sourceVaultId: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="payment-destination-vault">Destination Vault</label><input id="payment-destination-vault" value={paymentForm.destinationVaultId} onChange={(e) => setPaymentForm({ ...paymentForm, destinationVaultId: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="payment-destination-bank">Destination Bank Account</label><input id="payment-destination-bank" value={paymentForm.destinationBankAccountNumber} onChange={(e) => setPaymentForm({ ...paymentForm, destinationBankAccountNumber: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="payment-kore-id">Kore ID</label><input id="payment-kore-id" value={paymentForm.koreId} onChange={(e) => setPaymentForm({ ...paymentForm, koreId: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="payment-amount">Amount</label><input id="payment-amount" type="number" min="0" step="0.01" value={paymentForm.amount} onChange={(e) => setPaymentForm({ ...paymentForm, amount: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="payment-currency">Currency</label><input id="payment-currency" value={paymentForm.currency} onChange={(e) => setPaymentForm({ ...paymentForm, currency: e.target.value.toUpperCase() })} required /></div>
            </div>
            <div className="field-row"><label htmlFor="payment-description">Description</label><textarea id="payment-description" value={paymentForm.description} onChange={(e) => setPaymentForm({ ...paymentForm, description: e.target.value })} rows={3} /></div>
            <button type="submit" disabled={paying} className="primary-btn">{paying ? 'Initiating...' : 'Initiate Unified Payment'}</button>
          </form>
        </section>
      </div>

      <div className="unified-grid two-column">
        <section className="panel">
          <h2>Existing Account Credit Line</h2>
          <p>Activate a live credit line or overdraft against an existing bank account.</p>
          <form onSubmit={activateExistingCreditLine} className="form-stack">
            <div className="field-grid">
              <div className="field-row"><label htmlFor="credit-bank-name">Bank Name</label><input id="credit-bank-name" value={creditLineForm.bankName} onChange={(e) => setCreditLineForm({ ...creditLineForm, bankName: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="credit-account-number">Account Number</label><input id="credit-account-number" value={creditLineForm.accountNumber} onChange={(e) => setCreditLineForm({ ...creditLineForm, accountNumber: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="credit-holder-name">Holder Name</label><input id="credit-holder-name" value={creditLineForm.holderName} onChange={(e) => setCreditLineForm({ ...creditLineForm, holderName: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="credit-branch-code">Branch Code</label><input id="credit-branch-code" value={creditLineForm.branchCode} onChange={(e) => setCreditLineForm({ ...creditLineForm, branchCode: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="credit-swift-code">SWIFT / BIC</label><input id="credit-swift-code" value={creditLineForm.swiftCode} onChange={(e) => setCreditLineForm({ ...creditLineForm, swiftCode: e.target.value.toUpperCase() })} /></div>
              <div className="field-row"><label htmlFor="credit-amount">Amount</label><input id="credit-amount" type="number" min="0" step="0.01" value={creditLineForm.amount} onChange={(e) => setCreditLineForm({ ...creditLineForm, amount: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="credit-currency">Currency</label><input id="credit-currency" value={creditLineForm.currency} onChange={(e) => setCreditLineForm({ ...creditLineForm, currency: e.target.value.toUpperCase() })} required /></div>
              <div className="field-row"><label htmlFor="credit-tenor-years">Tenor Years</label><input id="credit-tenor-years" type="number" min="1" step="1" value={creditLineForm.tenorYears} onChange={(e) => setCreditLineForm({ ...creditLineForm, tenorYears: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="credit-interest-rate">Interest Rate</label><input id="credit-interest-rate" type="number" min="0" step="0.01" value={creditLineForm.interestRate} onChange={(e) => setCreditLineForm({ ...creditLineForm, interestRate: e.target.value })} /></div>
            </div>
            <button type="submit" disabled={activatingCreditLine} className="primary-btn">{activatingCreditLine ? 'Activating...' : 'Activate Credit Line'}</button>
          </form>

          {creditLineActivation && (
            <>
              <SovereignBinderButton
                binderType="record"
                title={`${creditLineActivation.bankName} credit line binder`}
                primaryId={creditLineActivation.creditLineId}
                subtitle={`Existing-account credit line evidence for ${creditLineActivation.accountNumber}`}
                badges={ecosystemBadges}
                data={creditLineActivation}
                className="primary-btn"
              />
              <div className="detail-stack">
                <div className="detail-row"><span>Credit Line ID</span><strong>{creditLineActivation.creditLineId}</strong></div>
                <div className="detail-row"><span>Operation</span><strong>{creditLineActivation.operationId}</strong></div>
                <div className="detail-row"><span>Vault</span><strong>{creditLineActivation.vaultId}</strong></div>
                <div className="detail-row"><span>Bank Pairing</span><strong>{creditLineActivation.bankAccountPairingId}</strong></div>
                <div className="detail-row"><span>Status</span><strong>{creditLineActivation.status}</strong></div>
                <div className="detail-row"><span>Amount</span><strong>{formatMoney(creditLineActivation.amount, creditLineActivation.currency)}</strong></div>
              </div>
            </>
          )}
        </section>

        <section className="panel">
          <h2>Known Card Operations</h2>
          <p>Use only for known card IDs and vault IDs. Card list, transaction history, reload, and status endpoints are not exposed here because they still return placeholder-style responses.</p>

          <form onSubmit={activateCard} className="form-stack">
            <div className="field-grid">
              <div className="field-row"><label htmlFor="card-activate-id">Card ID</label><input id="card-activate-id" value={cardActivationForm.cardId} onChange={(e) => setCardActivationForm({ ...cardActivationForm, cardId: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="card-activate-vault">Vault ID</label><input id="card-activate-vault" value={cardActivationForm.vaultId} onChange={(e) => setCardActivationForm({ ...cardActivationForm, vaultId: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="cardholder-name">Cardholder Name</label><input id="cardholder-name" value={cardActivationForm.cardholderName} onChange={(e) => setCardActivationForm({ ...cardActivationForm, cardholderName: e.target.value })} required /></div>
            </div>
            <button type="submit" disabled={activatingCard} className="primary-btn">{activatingCard ? 'Activating Card...' : 'Activate Card'}</button>
          </form>

          {cardActivation && (
            <div className="detail-stack">
              <div className="detail-row"><span>Card</span><strong>{cardActivation.cardId}</strong></div>
              <div className="detail-row"><span>Status</span><strong>{cardActivation.status}</strong></div>
              <div className="detail-row"><span>Activated</span><strong>{new Date(cardActivation.activatedAt).toLocaleString()}</strong></div>
            </div>
          )}

          <form onSubmit={fundCard} className="form-stack">
            <div className="field-grid">
              <div className="field-row"><label htmlFor="card-fund-id">Card ID</label><input id="card-fund-id" value={cardFundingForm.cardId} onChange={(e) => setCardFundingForm({ ...cardFundingForm, cardId: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="card-fund-vault">Vault ID</label><input id="card-fund-vault" value={cardFundingForm.vaultId} onChange={(e) => setCardFundingForm({ ...cardFundingForm, vaultId: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="card-fund-amount">Amount</label><input id="card-fund-amount" type="number" min="0" step="0.01" value={cardFundingForm.amount} onChange={(e) => setCardFundingForm({ ...cardFundingForm, amount: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="card-fund-currency">Currency</label><input id="card-fund-currency" value={cardFundingForm.currency} onChange={(e) => setCardFundingForm({ ...cardFundingForm, currency: e.target.value.toUpperCase() })} required /></div>
            </div>
            <button type="submit" disabled={fundingCard} className="primary-btn">{fundingCard ? 'Funding Card...' : 'Fund Card'}</button>
          </form>

          {cardFunding && (
            <>
              <SovereignBinderButton
                binderType="record"
                title={`${cardFunding.cardId} funding binder`}
                primaryId={cardFunding.transactionId}
                subtitle="Card funding evidence binder"
                badges={ecosystemBadges}
                data={cardFunding}
                className="primary-btn"
              />
              <div className="detail-stack">
                <div className="detail-row"><span>Card</span><strong>{cardFunding.cardId}</strong></div>
                <div className="detail-row"><span>Transaction</span><strong>{cardFunding.transactionId}</strong></div>
                <div className="detail-row"><span>Status</span><strong>{cardFunding.status}</strong></div>
                <div className="detail-row"><span>Amount</span><strong>{formatMoney(cardFunding.amount, cardFunding.currency)}</strong></div>
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
};

export default UnifiedAccountsManagement;