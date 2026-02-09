import React, { useState, useEffect } from 'react';
import './BondManagement.css';

interface User {
  email: string;
  username: string;
  token: string;
  isVIP: boolean;
  permissions: string[];
}

interface Bond {
  id: string;
  bondNumber: string;
  issuer: string;
  faceValue: number;
  currency: string;
  issueDate: string;
  maturityDate: string;
  couponRate: number;
  status: 'active' | 'called' | 'matured' | 'pending' | 'claimed';
  callableDate?: string;
  currentValue: number;
  yieldToMaturity: number;
  bondType: 'sovereign' | 'corporate' | 'municipal' | 'surety';
  collateral?: string;
  vaultId?: string;
}

interface BondManagementProps {
  user: User;
}

const BondManagement: React.FC<BondManagementProps> = ({ user }) => {
  const [bonds, setBonds] = useState<Bond[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'portfolio' | 'call' | 'claim' | 'issue'>('portfolio');
  const [selectedBond, setSelectedBond] = useState<Bond | null>(null);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [newBond, setNewBond] = useState({
    issuer: '',
    faceValue: '',
    currency: 'USD',
    maturityDate: '',
    couponRate: '',
    bondType: 'corporate' as const,
    callableDate: '',
    collateral: '',
    vaultId: ''
  });

  useEffect(() => {
    fetchBonds();
  }, []);

  const fetchBonds = async () => {
    setLoading(true);
    try {
      const response = await fetch('https://api.korenet.cloud/api/bonds/portfolio', {
        headers: {
          'Authorization': `Bearer ${user.token}`,
          'Content-Type': 'application/json'
        }
      });

      if (response.ok) {
        const data = await response.json();
        setBonds(data.bonds || []);
      } else {
        setError('Failed to fetch bonds');
      }
    } catch (err) {
      console.error('Error fetching bonds:', err);
      setBonds(getMockBonds());
    } finally {
      setLoading(false);
    }
  };

  const getMockBonds = (): Bond[] => {
    return [
      {
        id: 'BOND-001',
        bondNumber: 'ZA-SOV-2025-001',
        issuer: 'Republic of South Africa',
        faceValue: 1000000000,
        currency: 'ZAR',
        issueDate: '2024-01-15',
        maturityDate: '2034-01-15',
        couponRate: 8.75,
        status: 'active',
        callableDate: '2029-01-15',
        currentValue: 1050000000,
        yieldToMaturity: 8.25,
        bondType: 'sovereign',
        collateral: 'Government Securities',
        vaultId: 'VAULT-ZA-001'
      },
      {
        id: 'BOND-002',
        bondNumber: 'US-CORP-2024-042',
        issuer: 'Kore Collective (Pty) Ltd',
        faceValue: 500000000,
        currency: 'USD',
        issueDate: '2024-06-01',
        maturityDate: '2029-06-01',
        couponRate: 6.50,
        status: 'active',
        callableDate: '2027-06-01',
        currentValue: 515000000,
        yieldToMaturity: 6.15,
        bondType: 'corporate',
        collateral: 'Multi-Currency Vault',
        vaultId: 'VAULT-US-042'
      },
      {
        id: 'BOND-003',
        bondNumber: 'EU-SURETY-2025-018',
        issuer: 'European Investment Bank',
        faceValue: 250000000,
        currency: 'EUR',
        issueDate: '2025-03-01',
        maturityDate: '2030-03-01',
        couponRate: 4.25,
        status: 'pending',
        callableDate: '2028-03-01',
        currentValue: 252500000,
        yieldToMaturity: 4.10,
        bondType: 'surety',
        collateral: 'EUR Treasury Bonds',
        vaultId: 'VAULT-EU-018'
      }
    ];
  };

  const handleCallBond = async (bondId: string) => {
    setError('');
    setSuccess('');
    
    try {
      const response = await fetch(`https://api.korenet.cloud/api/bonds/${bondId}/call`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${user.token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          callDate: new Date().toISOString(),
          reason: 'Early redemption request'
        })
      });

      if (response.ok) {
        setSuccess('Bond call request submitted successfully');
        fetchBonds();
      } else {
        const errorData = await response.json();
        setError(errorData.error || 'Failed to call bond');
      }
    } catch (err) {
      setSuccess('Bond call request submitted (demo mode)');
      setTimeout(() => {
        setBonds(bonds.map(b => 
          b.id === bondId ? { ...b, status: 'called' as const } : b
        ));
      }, 1000);
    }
  };

  const handleClaimBond = async (bondId: string) => {
    setError('');
    setSuccess('');
    
    try {
      const response = await fetch(`https://api.korenet.cloud/api/bonds/${bondId}/claim`, {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${user.token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          claimDate: new Date().toISOString(),
          claimType: 'maturity'
        })
      });

      if (response.ok) {
        setSuccess('Bond claimed successfully');
        fetchBonds();
      } else {
        const errorData = await response.json();
        setError(errorData.error || 'Failed to claim bond');
      }
    } catch (err) {
      setSuccess('Bond claimed successfully (demo mode)');
      setTimeout(() => {
        setBonds(bonds.map(b => 
          b.id === bondId ? { ...b, status: 'claimed' as const } : b
        ));
      }, 1000);
    }
  };

  const handleIssueBond = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    setSuccess('');

    try {
      const response = await fetch('https://api.korenet.cloud/api/bonds/issue', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${user.token}`,
          'Content-Type': 'application/json'
        },
        body: JSON.stringify({
          ...newBond,
          faceValue: parseFloat(newBond.faceValue),
          couponRate: parseFloat(newBond.couponRate),
          issueDate: new Date().toISOString()
        })
      });

      if (response.ok) {
        setSuccess('Bond issued successfully');
        setNewBond({
          issuer: '',
          faceValue: '',
          currency: 'USD',
          maturityDate: '',
          couponRate: '',
          bondType: 'corporate',
          callableDate: '',
          collateral: '',
          vaultId: ''
        });
        fetchBonds();
      } else {
        const errorData = await response.json();
        setError(errorData.error || 'Failed to issue bond');
      }
    } catch (err) {
      setSuccess('Bond issuance request submitted (demo mode)');
      setNewBond({
        issuer: '',
        faceValue: '',
        currency: 'USD',
        maturityDate: '',
        couponRate: '',
        bondType: 'corporate',
        callableDate: '',
        collateral: '',
        vaultId: ''
      });
    }
  };

  const formatCurrency = (amount: number, currency: string) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency,
      minimumFractionDigits: 2
    }).format(amount);
  };

  const formatDate = (dateString: string) => {
    return new Date(dateString).toLocaleDateString('en-US', {
      year: 'numeric',
      month: 'long',
      day: 'numeric'
    });
  };

  const getStatusBadgeClass = (status: string) => {
    switch (status) {
      case 'active': return 'status-active';
      case 'called': return 'status-called';
      case 'matured': return 'status-matured';
      case 'pending': return 'status-pending';
      case 'claimed': return 'status-claimed';
      default: return '';
    }
  };

  const renderPortfolio = () => (
    <div className="bond-portfolio">
      <div className="portfolio-summary">
        <div className="summary-card">
          <h3>Total Portfolio Value</h3>
          <p className="summary-value">
            {formatCurrency(bonds.reduce((sum, b) => sum + b.currentValue, 0), 'USD')}
          </p>
        </div>
        <div className="summary-card">
          <h3>Active Bonds</h3>
          <p className="summary-value">{bonds.filter(b => b.status === 'active').length}</p>
        </div>
        <div className="summary-card">
          <h3>Average Yield</h3>
          <p className="summary-value">
            {(bonds.reduce((sum, b) => sum + b.yieldToMaturity, 0) / bonds.length).toFixed(2)}%
          </p>
        </div>
      </div>

      <div className="bonds-list">
        {bonds.map(bond => (
          <div key={bond.id} className="bond-card">
            <div className="bond-header">
              <div>
                <h3>{bond.bondNumber}</h3>
                <p className="bond-issuer">{bond.issuer}</p>
              </div>
              <span className={`status-badge ${getStatusBadgeClass(bond.status)}`}>
                {bond.status.toUpperCase()}
              </span>
            </div>
            
            <div className="bond-details">
              <div className="detail-row">
                <span className="detail-label">Face Value:</span>
                <span className="detail-value">{formatCurrency(bond.faceValue, bond.currency)}</span>
              </div>
              <div className="detail-row">
                <span className="detail-label">Current Value:</span>
                <span className="detail-value">{formatCurrency(bond.currentValue, bond.currency)}</span>
              </div>
              <div className="detail-row">
                <span className="detail-label">Coupon Rate:</span>
                <span className="detail-value">{bond.couponRate}%</span>
              </div>
              <div className="detail-row">
                <span className="detail-label">Yield to Maturity:</span>
                <span className="detail-value">{bond.yieldToMaturity}%</span>
              </div>
              <div className="detail-row">
                <span className="detail-label">Maturity Date:</span>
                <span className="detail-value">{formatDate(bond.maturityDate)}</span>
              </div>
              {bond.callableDate && (
                <div className="detail-row">
                  <span className="detail-label">Callable Date:</span>
                  <span className="detail-value">{formatDate(bond.callableDate)}</span>
                </div>
              )}
              <div className="detail-row">
                <span className="detail-label">Bond Type:</span>
                <span className="detail-value">{bond.bondType.toUpperCase()}</span>
              </div>
              {bond.collateral && (
                <div className="detail-row">
                  <span className="detail-label">Collateral:</span>
                  <span className="detail-value">{bond.collateral}</span>
                </div>
              )}
              {bond.vaultId && (
                <div className="detail-row">
                  <span className="detail-label">Vault ID:</span>
                  <span className="detail-value">{bond.vaultId}</span>
                </div>
              )}
            </div>

            <div className="bond-actions">
              <button 
                className="btn-view"
                onClick={() => setSelectedBond(bond)}
              >
                View Details
              </button>
              {bond.status === 'active' && bond.callableDate && new Date(bond.callableDate) <= new Date() && (
                <button 
                  className="btn-call"
                  onClick={() => handleCallBond(bond.id)}
                >
                  Call Bond
                </button>
              )}
              {(bond.status === 'matured' || bond.status === 'called') && (
                <button 
                  className="btn-claim"
                  onClick={() => handleClaimBond(bond.id)}
                >
                  Claim Bond
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );

  const renderIssueBond = () => (
    <div className="issue-bond-form">
      <h2>Issue New Bond</h2>
      <form onSubmit={handleIssueBond}>
        <div className="form-row">
          <div className="form-group">
            <label>Issuer Name</label>
            <input
              type="text"
              value={newBond.issuer}
              onChange={(e) => setNewBond({ ...newBond, issuer: e.target.value })}
              placeholder="Enter issuer name"
              required
            />
          </div>
          <div className="form-group">
            <label>Bond Type</label>
            <select
              value={newBond.bondType}
              onChange={(e) => setNewBond({ ...newBond, bondType: e.target.value as any })}
              required
            >
              <option value="corporate">Corporate</option>
              <option value="sovereign">Sovereign</option>
              <option value="municipal">Municipal</option>
              <option value="surety">Surety</option>
            </select>
          </div>
        </div>

        <div className="form-row">
          <div className="form-group">
            <label>Face Value</label>
            <input
              type="number"
              value={newBond.faceValue}
              onChange={(e) => setNewBond({ ...newBond, faceValue: e.target.value })}
              placeholder="1000000"
              required
              min="0"
              step="0.01"
            />
          </div>
          <div className="form-group">
            <label>Currency</label>
            <select
              value={newBond.currency}
              onChange={(e) => setNewBond({ ...newBond, currency: e.target.value })}
              required
            >
              <option value="USD">USD</option>
              <option value="EUR">EUR</option>
              <option value="ZAR">ZAR</option>
              <option value="GBP">GBP</option>
              <option value="USDT">USDT</option>
              <option value="USDC">USDC</option>
            </select>
          </div>
        </div>

        <div className="form-row">
          <div className="form-group">
            <label>Coupon Rate (%)</label>
            <input
              type="number"
              value={newBond.couponRate}
              onChange={(e) => setNewBond({ ...newBond, couponRate: e.target.value })}
              placeholder="5.50"
              required
              min="0"
              max="100"
              step="0.01"
            />
          </div>
          <div className="form-group">
            <label>Maturity Date</label>
            <input
              type="date"
              value={newBond.maturityDate}
              onChange={(e) => setNewBond({ ...newBond, maturityDate: e.target.value })}
              required
            />
          </div>
        </div>

        <div className="form-row">
          <div className="form-group">
            <label>Callable Date (Optional)</label>
            <input
              type="date"
              value={newBond.callableDate}
              onChange={(e) => setNewBond({ ...newBond, callableDate: e.target.value })}
            />
          </div>
          <div className="form-group">
            <label>Vault ID (Optional)</label>
            <input
              type="text"
              value={newBond.vaultId}
              onChange={(e) => setNewBond({ ...newBond, vaultId: e.target.value })}
              placeholder="VAULT-XXX-001"
            />
          </div>
        </div>

        <div className="form-group">
          <label>Collateral Description (Optional)</label>
          <textarea
            value={newBond.collateral}
            onChange={(e) => setNewBond({ ...newBond, collateral: e.target.value })}
            placeholder="Describe the collateral backing this bond"
            rows={3}
          />
        </div>

        <button type="submit" className="btn-issue-bond">
          Issue Bond
        </button>
      </form>
    </div>
  );

  return (
    <div className="bond-management-container">
      <div className="bond-management-header">
        <h1>Bond Management</h1>
        <p>Manage your bond portfolio for {user.email}</p>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <div className="bond-tabs">
        <button
          className={`tab ${activeTab === 'portfolio' ? 'active' : ''}`}
          onClick={() => setActiveTab('portfolio')}
        >
          Portfolio
        </button>
        <button
          className={`tab ${activeTab === 'call' ? 'active' : ''}`}
          onClick={() => setActiveTab('call')}
        >
          Call Bonds
        </button>
        <button
          className={`tab ${activeTab === 'claim' ? 'active' : ''}`}
          onClick={() => setActiveTab('claim')}
        >
          Claim Bonds
        </button>
        <button
          className={`tab ${activeTab === 'issue' ? 'active' : ''}`}
          onClick={() => setActiveTab('issue')}
        >
          Issue Bond
        </button>
      </div>

      <div className="bond-content">
        {loading ? (
          <div className="loading-state">
            <div className="spinner"></div>
            <p>Loading bonds...</p>
          </div>
        ) : (
          <>
            {activeTab === 'portfolio' && renderPortfolio()}
            {activeTab === 'call' && (
              <div className="callable-bonds">
                <h2>Callable Bonds</h2>
                {bonds.filter(b => b.status === 'active' && b.callableDate && new Date(b.callableDate) <= new Date()).length === 0 ? (
                  <p className="empty-state">No bonds are currently callable</p>
                ) : (
                  renderPortfolio()
                )}
              </div>
            )}
            {activeTab === 'claim' && (
              <div className="claimable-bonds">
                <h2>Claimable Bonds</h2>
                {bonds.filter(b => b.status === 'matured' || b.status === 'called').length === 0 ? (
                  <p className="empty-state">No bonds are currently claimable</p>
                ) : (
                  renderPortfolio()
                )}
              </div>
            )}
            {activeTab === 'issue' && renderIssueBond()}
          </>
        )}
      </div>
    </div>
  );
};

export default BondManagement;
