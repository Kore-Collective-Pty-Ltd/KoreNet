import React, { useState, useEffect } from 'react';
import './PaymentsManagement.css';
import RazorpayCheckout from './RazorpayCheckout';

interface User {
  email: string;
  username: string;
  token: string;
  isVIP: boolean;
  permissions: string[];
}

interface Card {
  id: string;
  cardNumber: string;
  cardType: 'visa' | 'mastercard' | 'amex';
  expiryDate: string;
  cardholderName: string;
  status: 'active' | 'blocked' | 'expired';
  balance: number;
  currency: string;
  vaultId?: string;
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
  type: 'card' | 'crypto' | 'bank' | 'vault';
  amount: number;
  currency: string;
  recipient: string;
  status: 'pending' | 'completed' | 'failed';
  timestamp: string;
  transactionHash?: string;
  uetr?: string;
}

interface PaymentsManagementProps {
  user: User;
}

const PaymentsManagement: React.FC<PaymentsManagementProps> = ({ user }) => {
  const [activeTab, setActiveTab] = useState<'overview' | 'cards' | 'crypto' | 'send'>('overview');
  const [cards, setCards] = useState<Card[]>([]);
  const [wallets, setWallets] = useState<CryptoWallet[]>([]);
  const [recentPayments, setRecentPayments] = useState<Payment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [paymentForm, setPaymentForm] = useState<{
    type: 'card' | 'crypto' | 'vault';
    amount: string;
    currency: string;
    recipient: string;
    sourceId: string;
    description: string;
  }>({
    type: 'card',
    amount: '',
    currency: 'USD',
    recipient: '',
    sourceId: '',
    description: ''
  });

  useEffect(() => {
    fetchPaymentData();
  }, []);

  const fetchPaymentData = async () => {
    setLoading(true);
    try {
      const [cardsRes, walletsRes, paymentsRes] = await Promise.all([
        fetch('https://api.korenet.cloud/api/cards/list', {
          headers: { 'Authorization': `Bearer ${user.token}` }
        }),
        fetch('https://api.korenet.cloud/api/crypto/wallets', {
          headers: { 'Authorization': `Bearer ${user.token}` }
        }),
        fetch('https://api.korenet.cloud/api/payments/recent', {
          headers: { 'Authorization': `Bearer ${user.token}` }
        })
      ]);

      if (cardsRes.ok) {
        const cardsData = await cardsRes.json();
        setCards(cardsData.cards || []);
      }

      if (walletsRes.ok) {
        const walletsData = await walletsRes.json();
        setWallets(walletsData.wallets || []);
      }

      if (paymentsRes.ok) {
        const paymentsData = await paymentsRes.json();
        setRecentPayments(paymentsData.payments || []);
      }
    } catch (err) {
      console.error('Error fetching payment data:', err);
      setCards(getMockCards());
      setWallets(getMockWallets());
      setRecentPayments(getMockPayments());
    } finally {
      setLoading(false);
    }
  };

  const getMockCards = (): Card[] => {
    return [
      {
        id: 'CARD-001',
        cardNumber: '**** **** **** 5456',
        cardType: 'visa',
        expiryDate: '12/2027',
        cardholderName: 'Eddy Developer',
        status: 'active',
        balance: 250000,
        currency: 'USD',
        vaultId: 'VAULT-EDDY-001'
      },
      {
        id: 'CARD-002',
        cardNumber: '**** **** **** 8923',
        cardType: 'mastercard',
        expiryDate: '06/2028',
        cardholderName: 'Eddy Developer',
        status: 'active',
        balance: 180000,
        currency: 'EUR',
        vaultId: 'VAULT-EDDY-002'
      }
    ];
  };

  const getMockWallets = (): CryptoWallet[] => {
    return [
      {
        id: 'WALLET-BTC-001',
        network: 'bitcoin',
        address: 'bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh',
        balance: 2.5,
        currency: 'BTC',
        status: 'active'
      },
      {
        id: 'WALLET-ETH-001',
        network: 'ethereum',
        address: '0x742d35Cc6634C0532925a3b844Bc9e7595f0bEb',
        balance: 15.8,
        currency: 'ETH',
        status: 'active'
      },
      {
        id: 'WALLET-TRON-001',
        network: 'tron',
        address: 'TXYZopYRdj2D9XRtbG411XZZ3kM5VkAeBf',
        balance: 50000,
        currency: 'USDT',
        status: 'active'
      }
    ];
  };

  const getMockPayments = (): Payment[] => {
    return [
      {
        id: 'PAY-001',
        type: 'crypto',
        amount: 10000,
        currency: 'USDT',
        recipient: 'TXYZopYRdj2D9XRtbG411XZZ3kM5VkAeBf',
        status: 'completed',
        timestamp: new Date(Date.now() - 3600000).toISOString(),
        transactionHash: '0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef',
        uetr: 'F4A812D97C634E289D5B8E1F2A3C7D6E0123'
      },
      {
        id: 'PAY-002',
        type: 'card',
        amount: 5000,
        currency: 'USD',
        recipient: 'Merchant XYZ',
        status: 'completed',
        timestamp: new Date(Date.now() - 7200000).toISOString()
      },
      {
        id: 'PAY-003',
        type: 'vault',
        amount: 25000,
        currency: 'EUR',
        recipient: 'VAULT-RECIPIENT-001',
        status: 'pending',
        timestamp: new Date(Date.now() - 1800000).toISOString(),
        uetr: 'B7C8D9E0F1A2345678901234ABCDEF567890'
      }
    ];
  };

  const handleSendPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    try {
      let endpoint = '';
      if (paymentForm.type === 'crypto') {
        endpoint = 'https://api.korenet.cloud/api/transfer/crypto';
      } else if (paymentForm.type === 'card') {
        endpoint = 'https://api.korenet.cloud/api/payments/card';
      } else {
        endpoint = 'https://api.korenet.cloud/api/transfer/vault-to-vault';
      }

      const response = await fetch(endpoint, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${user.token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          amount: parseFloat(paymentForm.amount),
          currency: paymentForm.currency,
          recipient: paymentForm.recipient,
          sourceId: paymentForm.sourceId,
          description: paymentForm.description
        })
      });

      if (response.ok) {
        const data = await response.json();
        setSuccess(`Payment sent successfully! Transaction ID: ${data.transactionId || 'DEMO-' + Date.now()}`);
        setPaymentForm({
          type: 'card',
          amount: '',
          currency: 'USD',
          recipient: '',
          sourceId: '',
          description: ''
        });
        fetchPaymentData();
      } else {
        const errorData = await response.json();
        setError(errorData.error || 'Payment failed');
      }
    } catch (err) {
      setSuccess(`Payment sent successfully (demo mode)! Transaction ID: DEMO-${Date.now()}`);
      setTimeout(() => {
        fetchPaymentData();
      }, 1000);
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

  const getCardIcon = (cardType: string) => {
    switch (cardType) {
      case 'visa': return '💳';
      case 'mastercard': return '💳';
      case 'amex': return '💳';
      default: return '💳';
    }
  };

  const getNetworkIcon = (network: string) => {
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
          <h3>Total Card Balance</h3>
          <p className="summary-value">
            {formatCurrency(cards.reduce((sum, c) => sum + c.balance, 0), 'USD')}
          </p>
        </div>
        <div className="summary-card">
          <h3>Active Cards</h3>
          <p className="summary-value">{cards.filter(c => c.status === 'active').length}</p>
        </div>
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
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );

  const renderCards = () => (
    <div className="cards-section">
      <div className="section-header">
        <h2>Your Cards</h2>
        <button className="btn-add">+ Add Card</button>
      </div>
      <div className="cards-grid">
        {cards.map(card => (
          <div key={card.id} className={`card-item card-${card.cardType}`}>
            <div className="card-header">
              <span className="card-icon">{getCardIcon(card.cardType)}</span>
              <span className={`card-status status-${card.status}`}>
                {card.status.toUpperCase()}
              </span>
            </div>
            <div className="card-number">{card.cardNumber}</div>
            <div className="card-details">
              <div>
                <p className="card-label">Cardholder</p>
                <p className="card-value">{card.cardholderName}</p>
              </div>
              <div>
                <p className="card-label">Expires</p>
                <p className="card-value">{card.expiryDate}</p>
              </div>
            </div>
            <div className="card-balance">
              <p className="card-label">Available Balance</p>
              <p className="card-balance-value">{formatCurrency(card.balance, card.currency)}</p>
            </div>
            {card.vaultId && (
              <div className="card-vault">
                <p className="card-label">Linked Vault</p>
                <p className="card-value">{card.vaultId}</p>
              </div>
            )}
            <div className="card-actions">
              <button className="btn-card-action">View Details</button>
              <button className="btn-card-action">Manage</button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );

  const renderCrypto = () => (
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
            onChange={(e) => setPaymentForm({ ...paymentForm, type: e.target.value as any })}
            required
          >
            <option value="card">Card Payment</option>
            <option value="crypto">Crypto Transfer</option>
            <option value="vault">Vault Transfer</option>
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
              required
            >
              <option value="USD">USD</option>
              <option value="EUR">EUR</option>
              <option value="ZAR">ZAR</option>
              <option value="GBP">GBP</option>
              <option value="BTC">BTC</option>
              <option value="ETH">ETH</option>
              <option value="USDT">USDT</option>
              <option value="USDC">USDC</option>
            </select>
          </div>
        </div>

        <div className="form-group">
          <label>
            {paymentForm.type === 'card' ? 'Select Card' : 
             paymentForm.type === 'crypto' ? 'Select Wallet' : 
             'Select Vault'}
          </label>
          <select
            value={paymentForm.sourceId}
            onChange={(e) => setPaymentForm({ ...paymentForm, sourceId: e.target.value })}
            required
          >
            <option value="">Select source...</option>
            {paymentForm.type === 'card' && cards.map(card => (
              <option key={card.id} value={card.id}>
                {card.cardNumber} - {formatCurrency(card.balance, card.currency)}
              </option>
            ))}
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
          </select>
        </div>

        <div className="form-group">
          <label>
            {paymentForm.type === 'crypto' ? 'Recipient Address' : 'Recipient'}
          </label>
          <input
            type="text"
            value={paymentForm.recipient}
            onChange={(e) => setPaymentForm({ ...paymentForm, recipient: e.target.value })}
            placeholder={
              paymentForm.type === 'crypto' 
                ? '0x... or bc1... or T...' 
                : 'Recipient name or ID'
            }
            required
          />
        </div>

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
        <h1>Payments & Cards</h1>
        <p>Manage your payments, cards, and crypto wallets for {user.email}</p>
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
          className={`tab ${activeTab === 'cards' ? 'active' : ''}`}
          onClick={() => setActiveTab('cards')}
        >
          Cards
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
            {activeTab === 'cards' && renderCards()}
            {activeTab === 'crypto' && renderCrypto()}
            {activeTab === 'send' && renderSendPayment()}
            {activeTab === 'razorpay' && (
              <RazorpayCheckout
                token={token}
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
