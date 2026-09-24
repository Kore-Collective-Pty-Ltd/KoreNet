import React, { useState, useEffect } from 'react';
import './BondManagement.css';
import SovereignBinderButton from './SovereignBinderButton';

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
  sourceBank?: string;
  custodialBank?: string;
  depositoryBank?: string;
  registrationVenue?: string;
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
    vaultId: '',
    sourceBank: '',
    custodialBank: '',
    depositoryBank: '',
    registrationVenue: ''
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
      setError('Failed to fetch live bond portfolio');
    } finally {
      setLoading(false);
    }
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
      setError('Failed to call bond');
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
      setError('Failed to claim bond');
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
          vaultId: '',
          sourceBank: '',
          custodialBank: '',
          depositoryBank: '',
          registrationVenue: ''
        });
        fetchBonds();
      } else {
        const errorData = await response.json();
        setError(errorData.error || 'Failed to issue bond');
      }
    } catch (err) {
      setNewBond({
        issuer: '',
        faceValue: '',
        currency: 'USD',
        maturityDate: '',
        couponRate: '',
        bondType: 'corporate',
        callableDate: '',
        collateral: '',
        vaultId: '',
        sourceBank: '',
        custodialBank: '',
        depositoryBank: '',
        registrationVenue: ''
      });
      setError('Failed to issue bond');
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
            {bonds.length === 0 ? '0.00%' : `${(bonds.reduce((sum, b) => sum + b.yieldToMaturity, 0) / bonds.length).toFixed(2)}%`}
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
              {bond.sourceBank && (
                <div className="detail-row">
                  <span className="detail-label">Source Bank:</span>
                  <span className="detail-value">{bond.sourceBank}</span>
                </div>
              )}
              {bond.custodialBank && (
                <div className="detail-row">
                  <span className="detail-label">Custodial Bank:</span>
                  <span className="detail-value">{bond.custodialBank}</span>
                </div>
              )}
              {bond.depositoryBank && (
                <div className="detail-row">
                  <span className="detail-label">Depository Bank:</span>
                  <span className="detail-value">{bond.depositoryBank}</span>
                </div>
              )}
              {bond.registrationVenue && (
                <div className="detail-row">
                  <span className="detail-label">Registration Venue:</span>
                  <span className="detail-value">{bond.registrationVenue}</span>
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
              <SovereignBinderButton
                binderType="instrument"
                title={`${bond.bondNumber} sovereign binder`}
                primaryId={bond.id}
                subtitle={`Instrument binder for ${bond.issuer}`}
                badges={['LIVE', 'BOND', bond.bondType.toUpperCase(), bond.status.toUpperCase()]}
                data={bond}
                className="btn-view"
                label="Binder"
              />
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
            <label htmlFor="bond-type">Bond Type</label>
            <select
              id="bond-type"
              title="Bond Type"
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
            <label htmlFor="bond-currency">Currency</label>
            <select
              id="bond-currency"
              title="Currency"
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
            <label htmlFor="maturity-date">Maturity Date</label>
            <input
              id="maturity-date"
              type="date"
              title="Maturity Date"
              value={newBond.maturityDate}
              onChange={(e) => setNewBond({ ...newBond, maturityDate: e.target.value })}
              required
            />
          </div>
        </div>

        <div className="form-row">
          <div className="form-group">
            <label htmlFor="callable-date">Callable Date (Optional)</label>
            <input
              id="callable-date"
              type="date"
              title="Callable Date"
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

        <div className="form-row">
          <div className="form-group">
            <label htmlFor="source-bank">Source Bank</label>
            <input
              id="source-bank"
              type="text"
              title="Source Bank"
              value={newBond.sourceBank}
              onChange={(e) => setNewBond({ ...newBond, sourceBank: e.target.value })}
              placeholder="Originating bank"
              required
            />
          </div>
          <div className="form-group">
            <label htmlFor="custodial-bank">Custodial Bank</label>
            <input
              id="custodial-bank"
              type="text"
              title="Custodial Bank"
              value={newBond.custodialBank}
              onChange={(e) => setNewBond({ ...newBond, custodialBank: e.target.value })}
              placeholder="Custodian bank"
              required
            />
          </div>
        </div>

        <div className="form-row">
          <div className="form-group">
            <label htmlFor="depository-bank">Depository Bank</label>
            <input
              id="depository-bank"
              type="text"
              title="Depository Bank"
              value={newBond.depositoryBank}
              onChange={(e) => setNewBond({ ...newBond, depositoryBank: e.target.value })}
              placeholder="Depository bank"
              required
            />
          </div>
          <div className="form-group">
            <label htmlFor="registration-venue">Registration Venue</label>
            <input
              id="registration-venue"
              type="text"
              title="Registration Venue"
              value={newBond.registrationVenue}
              onChange={(e) => setNewBond({ ...newBond, registrationVenue: e.target.value })}
              placeholder="Registry or venue"
              required
            />
          </div>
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
