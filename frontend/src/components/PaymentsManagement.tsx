import React, { useState, useEffect } from 'react';
import './PaymentsManagement.css';
import RazorpayCheckout from './RazorpayCheckout';
import SovereignBinderButton from './SovereignBinderButton';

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
  const [activeTab, setActiveTab] = useState<'overview' | 'crypto' | 'send' | 'razorpay'>('overview');
  const [wallets, setWallets] = useState<CryptoWallet[]>([]);
  const [recentPayments, setRecentPayments] = useState<Payment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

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
        setError('Live payment services are unavailable. No demo data is shown.');
      }
    } catch (err) {
      console.error('Error fetching payment data:', err);
      setWallets([]);
      setRecentPayments([]);
      setError('Unable to load live payment data. No demo data is shown.');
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

      if (response.ok) {
        setSuccess(getSuccessDetail(data));
        resetPaymentForm(paymentForm.type);
        fetchPaymentData();
      } else {
        setError(data.error || 'Payment failed');
      }
    } catch (err) {
      setError('Live payment execution failed. No demo success was generated.');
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
                <option value="VAULT-EDDY-001">VAULT-EDDY-001</option>
                <option value="VAULT-EDDY-002">VAULT-EDDY-002</option>
              </>
            )}
            {paymentForm.type === 'payshap' && (
              <>
                <option value="SBZAZAJJ">Standard Bank</option>
                <option value="ABSAZAJJ">Absa Bank</option>
                <option value="FIRNZAJJ">FNB</option>
                <option value="NEDSZAJJ">Nedbank</option>
                <option value="CABORAJJ">Capitec</option>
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

  return (
    <div className="payments-management-container">
      <div className="payments-header">
        <h1>Payments & Crypto</h1>
        <p>Manage your payments and crypto wallets for {user.email}</p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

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
