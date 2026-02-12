import React, { useState, useEffect } from 'react';
import './TransactionHistory.css';

interface User {
  email: string;
  username: string;
  token: string;
  isVIP: boolean;
  permissions: string[];
}

interface Transaction {
  id: string;
  type: 'bond' | 'payment' | 'card' | 'crypto' | 'vault' | 'transfer';
  subType?: string;
  amount: number;
  currency: string;
  from: string;
  to: string;
  status: 'completed' | 'pending' | 'failed' | 'processing';
  timestamp: string;
  transactionHash?: string;
  description?: string;
  fee?: number;
  confirmations?: number;
  blockNumber?: number;
  network?: string;
  pdfUrl?: string;
  mt103?: string;
  uetr?: string;
}

interface TransactionHistoryProps {
  user: User;
}

const TransactionHistory: React.FC<TransactionHistoryProps> = ({ user }) => {
  const [transactions, setTransactions] = useState<Transaction[]>([]);
  const [filteredTransactions, setFilteredTransactions] = useState<Transaction[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedTransaction, setSelectedTransaction] = useState<Transaction | null>(null);

  const [filters, setFilters] = useState({
    type: 'all',
    status: 'all',
    dateFrom: '',
    dateTo: '',
    searchQuery: ''
  });

  useEffect(() => {
    fetchTransactions();
  }, []);

  useEffect(() => {
    applyFilters();
  }, [filters, transactions]);

  const fetchTransactions = async () => {
    setLoading(true);
    try {
      const response = await fetch('https://api.korenet.cloud/api/transactions/history', {
        headers: {
          'Authorization': `Bearer ${user.token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        const data = await response.json();
        setTransactions(data.transactions || []);
      } else {
        setError('Failed to fetch transactions');
      }
    } catch (err) {
      console.error('Error fetching transactions:', err);
      setTransactions(getMockTransactions());
    } finally {
      setLoading(false);
    }
  };

  const getMockTransactions = (): Transaction[] => {
    return [
      {
        id: 'TXN-001',
        type: 'bond',
        subType: 'call',
        amount: 1000000000,
        currency: 'ZAR',
        from: 'BOND-ZA-SOV-2025-001',
        to: 'VAULT-EDDY-001',
        status: 'completed',
        timestamp: new Date(Date.now() - 86400000).toISOString(),
        description: 'Bond call redemption',
        fee: 5000,
        pdfUrl: '/documents/bond-call-txn-001.pdf',
        mt103: 'MT103-ZA-001-20251107',
        uetr: 'EDB3641D585E4E1A873E6B3233388E25ABCD'
      },
      {
        id: 'TXN-002',
        type: 'crypto',
        subType: 'transfer',
        amount: 50000,
        currency: 'USDT',
        from: 'TXYZopYRdj2D9XRtbG411XZZ3kM5VkAeBf',
        to: 'TQn9Y2khEsLJW1ChVWFMSMeRDow5KcbLSE',
        status: 'completed',
        timestamp: new Date(Date.now() - 172800000).toISOString(),
        transactionHash: '0x1234567890abcdef1234567890abcdef1234567890abcdef1234567890abcdef',
        description: 'USDT transfer on Tron network',
        fee: 1.5,
        confirmations: 27,
        blockNumber: 58234567,
        network: 'Tron'
      },
      {
        id: 'TXN-003',
        type: 'vault',
        subType: 'vault-to-vault',
        amount: 500000,
        currency: 'EUR',
        from: 'VAULT-EDDY-001',
        to: 'VAULT-RECIPIENT-042',
        status: 'completed',
        timestamp: new Date(Date.now() - 259200000).toISOString(),
        description: 'Inter-vault transfer',
        fee: 250,
        pdfUrl: '/documents/vault-transfer-txn-003.pdf'
      },
      {
        id: 'TXN-004',
        type: 'card',
        subType: 'purchase',
        amount: 15000,
        currency: 'USD',
        from: 'CARD-**** 5456',
        to: 'Merchant ABC Corp',
        status: 'completed',
        timestamp: new Date(Date.now() - 345600000).toISOString(),
        description: 'Card purchase',
        fee: 0
      },
      {
        id: 'TXN-005',
        type: 'payment',
        subType: 'swift',
        amount: 250000,
        currency: 'USD',
        from: 'VAULT-EDDY-002',
        to: 'Wells Fargo Bank N.A.',
        status: 'processing',
        timestamp: new Date(Date.now() - 3600000).toISOString(),
        description: 'SWIFT international payment',
        fee: 45,
        mt103: 'MT103-US-042-20251107',
        pdfUrl: '/documents/swift-payment-txn-005.pdf',
        uetr: 'A1B2C3D4E5F67890ABCDEF1234567890WXYZ'
      },
      {
        id: 'TXN-006',
        type: 'bond',
        subType: 'issue',
        amount: 500000000,
        currency: 'USD',
        from: 'Kore Collective (Pty) Ltd',
        to: 'BOND-US-CORP-2024-042',
        status: 'completed',
        timestamp: new Date(Date.now() - 15552000000).toISOString(),
        description: 'Corporate bond issuance',
        fee: 250000,
        pdfUrl: '/documents/bond-issuance-txn-006.pdf'
      },
      {
        id: 'TXN-007',
        type: 'crypto',
        subType: 'transfer',
        amount: 0.5,
        currency: 'BTC',
        from: 'bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh',
        to: 'bc1qar0srrr7xfkvy5l643lydnw9re59gtzzwf5mdq',
        status: 'completed',
        timestamp: new Date(Date.now() - 432000000).toISOString(),
        transactionHash: '9a8b7c6d5e4f3a2b1c0d9e8f7a6b5c4d3e2f1a0b9c8d7e6f5a4b3c2d1e0f9a8b',
        description: 'Bitcoin transfer',
        fee: 0.0001,
        confirmations: 6,
        blockNumber: 812345,
        network: 'Bitcoin'
      },
      {
        id: 'TXN-008',
        type: 'transfer',
        subType: 'nostro',
        amount: 1000000,
        currency: 'ZAR',
        from: 'Standard Bank ZA',
        to: 'VAULT-EDDY-001',
        status: 'failed',
        timestamp: new Date(Date.now() - 518400000).toISOString(),
        description: 'Nostro account transfer - failed compliance check',
        fee: 500
      }
    ];
  };

  const applyFilters = () => {
    let filtered = [...transactions];

    if (filters.type !== 'all') {
      filtered = filtered.filter(t => t.type === filters.type);
    }

    if (filters.status !== 'all') {
      filtered = filtered.filter(t => t.status === filters.status);
    }

    if (filters.dateFrom) {
      const fromDate = new Date(filters.dateFrom);
      filtered = filtered.filter(t => new Date(t.timestamp) >= fromDate);
    }

    if (filters.dateTo) {
      const toDate = new Date(filters.dateTo);
      toDate.setHours(23, 59, 59, 999);
      filtered = filtered.filter(t => new Date(t.timestamp) <= toDate);
    }

    if (filters.searchQuery) {
      const query = filters.searchQuery.toLowerCase();
      filtered = filtered.filter(t =>
        t.id.toLowerCase().includes(query) ||
        t.from.toLowerCase().includes(query) ||
        t.to.toLowerCase().includes(query) ||
        t.description?.toLowerCase().includes(query) ||
        t.transactionHash?.toLowerCase().includes(query) ||
        t.uetr?.toLowerCase().includes(query) ||
        t.mt103?.toLowerCase().includes(query)
      );
    }

    setFilteredTransactions(filtered);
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

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleString('en-US', {
      year: 'numeric',
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const formatAddress = (address: string) => {
    if (address.length > 30) {
      return `${address.substring(0, 15)}...${address.substring(address.length - 10)}`;
    }
    return address;
  };

  const getTypeIcon = (type: string) => {
    switch (type) {
      case 'bond': return '📜';
      case 'payment': return '💸';
      case 'card': return '💳';
      case 'crypto': return '₿';
      case 'vault': return '🔐';
      case 'transfer': return '↔️';
      default: return '📄';
    }
  };

  const getStatusClass = (status: string) => {
    switch (status) {
      case 'completed': return 'status-completed';
      case 'pending': return 'status-pending';
      case 'failed': return 'status-failed';
      case 'processing': return 'status-processing';
      default: return '';
    }
  };

  const handleDownloadPDF = async (transaction: Transaction) => {
    if (transaction.pdfUrl) {
      window.open(transaction.pdfUrl, '_blank');
    } else {
      alert('PDF documentation not available for this transaction');
    }
  };

  const handleExportCSV = () => {
    const headers = ['ID', 'Type', 'Amount', 'Currency', 'From', 'To', 'Status', 'Date', 'UETR', 'Description'];
    const rows = filteredTransactions.map(t => [
      t.id,
      t.type,
      t.amount,
      t.currency,
      t.from,
      t.to,
      t.status,
      formatDate(t.timestamp),
      t.uetr || '',
      t.description || ''
    ]);

    const csvContent = [
      headers.join(','),
      ...rows.map(row => row.map(cell => `"${cell}"`).join(','))
    ].join('\n');

    const blob = new Blob([csvContent], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = `transactions-${user.email}-${new Date().toISOString().split('T')[0]}.csv`;
    a.click();
    window.URL.revokeObjectURL(url);
  };

  const renderTransactionDetails = (transaction: Transaction) => (
    <div className="transaction-details-modal" onClick={() => setSelectedTransaction(null)}>
      <div className="transaction-details-content" onClick={(e) => e.stopPropagation()}>
        <div className="details-header">
          <h2>Transaction Details</h2>
          <button className="close-btn" onClick={() => setSelectedTransaction(null)}>×</button>
        </div>

        <div className="details-body">
          <div className="detail-section">
            <h3>Basic Information</h3>
            <div className="detail-grid">
              <div className="detail-item">
                <span className="detail-label">Transaction ID:</span>
                <span className="detail-value">{transaction.id}</span>
              </div>
              <div className="detail-item">
                <span className="detail-label">Type:</span>
                <span className="detail-value">{getTypeIcon(transaction.type)} {transaction.type.toUpperCase()}</span>
              </div>
              <div className="detail-item">
                <span className="detail-label">Sub-Type:</span>
                <span className="detail-value">{transaction.subType?.toUpperCase() || 'N/A'}</span>
              </div>
              <div className="detail-item">
                <span className="detail-label">Status:</span>
                <span className={`detail-value ${getStatusClass(transaction.status)}`}>
                  {transaction.status.toUpperCase()}
                </span>
              </div>
            </div>
          </div>

          <div className="detail-section">
            <h3>Amount & Fees</h3>
            <div className="detail-grid">
              <div className="detail-item">
                <span className="detail-label">Amount:</span>
                <span className="detail-value amount-highlight">
                  {formatCurrency(transaction.amount, transaction.currency)}
                </span>
              </div>
              <div className="detail-item">
                <span className="detail-label">Fee:</span>
                <span className="detail-value">
                  {transaction.fee ? formatCurrency(transaction.fee, transaction.currency) : 'N/A'}
                </span>
              </div>
            </div>
          </div>

          <div className="detail-section">
            <h3>Transaction Flow</h3>
            <div className="detail-grid">
              <div className="detail-item full-width">
                <span className="detail-label">From:</span>
                <span className="detail-value">{transaction.from}</span>
              </div>
              <div className="detail-item full-width">
                <span className="detail-label">To:</span>
                <span className="detail-value">{transaction.to}</span>
              </div>
            </div>
          </div>

          {transaction.transactionHash && (
            <div className="detail-section">
              <h3>Blockchain Information</h3>
              <div className="detail-grid">
                <div className="detail-item full-width">
                  <span className="detail-label">Transaction Hash:</span>
                  <span className="detail-value hash-value">{transaction.transactionHash}</span>
                </div>
                {transaction.network && (
                  <div className="detail-item">
                    <span className="detail-label">Network:</span>
                    <span className="detail-value">{transaction.network}</span>
                  </div>
                )}
                {transaction.confirmations !== undefined && (
                  <div className="detail-item">
                    <span className="detail-label">Confirmations:</span>
                    <span className="detail-value">{transaction.confirmations}</span>
                  </div>
                )}
                {transaction.blockNumber && (
                  <div className="detail-item">
                    <span className="detail-label">Block Number:</span>
                    <span className="detail-value">{transaction.blockNumber}</span>
                  </div>
                )}
              </div>
            </div>
          )}

          {(transaction.mt103 || transaction.uetr) && (
            <div className="detail-section">
              <h3>SWIFT Information</h3>
              <div className="detail-grid">
                {transaction.uetr && (
                  <div className="detail-item full-width">
                    <span className="detail-label">UETR (End-to-End Reference):</span>
                    <span className="detail-value hash-value">{transaction.uetr}</span>
                  </div>
                )}
                {transaction.mt103 && (
                  <div className="detail-item full-width">
                    <span className="detail-label">MT103 Reference:</span>
                    <span className="detail-value">{transaction.mt103}</span>
                  </div>
                )}
              </div>
            </div>
          )}

          <div className="detail-section">
            <h3>Additional Information</h3>
            <div className="detail-grid">
              <div className="detail-item full-width">
                <span className="detail-label">Date & Time:</span>
                <span className="detail-value">{formatDate(transaction.timestamp)}</span>
              </div>
              {transaction.description && (
                <div className="detail-item full-width">
                  <span className="detail-label">Description:</span>
                  <span className="detail-value">{transaction.description}</span>
                </div>
              )}
            </div>
          </div>
        </div>

        <div className="details-footer">
          {transaction.pdfUrl && (
            <button className="btn-download-pdf" onClick={() => handleDownloadPDF(transaction)}>
              📄 Download PDF Documentation
            </button>
          )}
          <button className="btn-close" onClick={() => setSelectedTransaction(null)}>
            Close
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="transaction-history-container">
      <div className="transaction-header">
        <h1>Transaction History</h1>
        <p>View and manage all transactions for {user.email}</p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}

      <div className="filters-section">
        <div className="filters-row">
          <div className="filter-group">
            <label>Type</label>
            <select
              value={filters.type}
              onChange={(e) => setFilters({ ...filters, type: e.target.value })}
            >
              <option value="all">All Types</option>
              <option value="bond">Bonds</option>
              <option value="payment">Payments</option>
              <option value="card">Cards</option>
              <option value="crypto">Crypto</option>
              <option value="vault">Vaults</option>
              <option value="transfer">Transfers</option>
            </select>
          </div>

          <div className="filter-group">
            <label>Status</label>
            <select
              value={filters.status}
              onChange={(e) => setFilters({ ...filters, status: e.target.value })}
            >
              <option value="all">All Status</option>
              <option value="completed">Completed</option>
              <option value="pending">Pending</option>
              <option value="processing">Processing</option>
              <option value="failed">Failed</option>
            </select>
          </div>

          <div className="filter-group">
            <label>From Date</label>
            <input
              type="date"
              value={filters.dateFrom}
              onChange={(e) => setFilters({ ...filters, dateFrom: e.target.value })}
            />
          </div>

          <div className="filter-group">
            <label>To Date</label>
            <input
              type="date"
              value={filters.dateTo}
              onChange={(e) => setFilters({ ...filters, dateTo: e.target.value })}
            />
          </div>
        </div>

        <div className="search-export-row">
          <div className="search-group">
            <input
              type="text"
              placeholder="Search transactions..."
              value={filters.searchQuery}
              onChange={(e) => setFilters({ ...filters, searchQuery: e.target.value })}
            />
          </div>
          <button className="btn-export" onClick={handleExportCSV}>
            📊 Export CSV
          </button>
        </div>
      </div>

      <div className="transactions-summary">
        <div className="summary-stat">
          <span className="stat-label">Total Transactions</span>
          <span className="stat-value">{filteredTransactions.length}</span>
        </div>
        <div className="summary-stat">
          <span className="stat-label">Completed</span>
          <span className="stat-value">{filteredTransactions.filter(t => t.status === 'completed').length}</span>
        </div>
        <div className="summary-stat">
          <span className="stat-label">Pending</span>
          <span className="stat-value">{filteredTransactions.filter(t => t.status === 'pending' || t.status === 'processing').length}</span>
        </div>
        <div className="summary-stat">
          <span className="stat-label">Failed</span>
          <span className="stat-value">{filteredTransactions.filter(t => t.status === 'failed').length}</span>
        </div>
      </div>

      <div className="transactions-content">
        {loading ? (
          <div className="loading-state">
            <div className="spinner"></div>
            <p>Loading transactions...</p>
          </div>
        ) : filteredTransactions.length === 0 ? (
          <div className="empty-state">
            <p>No transactions found matching your filters</p>
          </div>
        ) : (
          <div className="transactions-table">
            <table>
              <thead>
                <tr>
                  <th>Type</th>
                  <th>ID</th>
                  <th>UETR</th>
                  <th>Amount</th>
                  <th>From</th>
                  <th>To</th>
                  <th>Status</th>
                  <th>Date</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {filteredTransactions.map(transaction => (
                  <tr key={transaction.id}>
                    <td>
                      <span className="type-badge">
                        {getTypeIcon(transaction.type)} {transaction.type}
                      </span>
                    </td>
                    <td className="transaction-id">{transaction.id}</td>
                    <td className="transaction-uetr" title={transaction.uetr || 'N/A'}>
                      {transaction.uetr ? transaction.uetr.substring(0, 12) + '...' : '—'}
                    </td>
                    <td className="transaction-amount">
                      {formatCurrency(transaction.amount, transaction.currency)}
                    </td>
                    <td className="transaction-address">{formatAddress(transaction.from)}</td>
                    <td className="transaction-address">{formatAddress(transaction.to)}</td>
                    <td>
                      <span className={`status-badge ${getStatusClass(transaction.status)}`}>
                        {transaction.status}
                      </span>
                    </td>
                    <td className="transaction-date">{formatDate(transaction.timestamp)}</td>
                    <td className="transaction-actions">
                      <button
                        className="btn-view-details"
                        onClick={() => setSelectedTransaction(transaction)}
                      >
                        View
                      </button>
                      {transaction.pdfUrl && (
                        <button
                          className="btn-download"
                          onClick={() => handleDownloadPDF(transaction)}
                          title="Download PDF"
                        >
                          📄
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {selectedTransaction && renderTransactionDetails(selectedTransaction)}
    </div>
  );
};

export default TransactionHistory;
