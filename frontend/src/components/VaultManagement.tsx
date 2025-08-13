import React, { useState, useEffect } from 'react';
import './VaultManagement.css';

interface Vault {
  vaultId: string;
  ownerId: string;
  vaultType: string;
  balance: number;
  currency: string;
  isCallable: boolean;
  insurancePolicy?: {
    policyId: string;
    coverageAmount: number;
    policyType: string;
  };
  suretyBond?: {
    bondId: string;
    bondAmount: number;
    bondType: string;
  };
  createdAt: string;
}

interface VaultManagementProps {
  user: {
    email: string;
    username: string;
    token: string;
    isVIP: boolean;
    permissions: string[];
  };
}

const VaultManagement: React.FC<VaultManagementProps> = ({ user }) => {
  const [vaults, setVaults] = useState<Vault[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedVault, setSelectedVault] = useState<Vault | null>(null);
  const [showCreateVault, setShowCreateVault] = useState(false);

  const predefinedVIPVaults = [
    { email: 'eddy@korenet.vip', amount: 5000000000, currency: 'EUR' },
    { email: 'thabiso@korenet.vip', amount: 160000000000, currency: 'EUR' },
    { email: 'jesse@korenet.vip', amount: 5000000000, currency: 'EUR' }
  ];

  useEffect(() => {
    loadVaults();
  }, [user.email]);

  const loadVaults = async () => {
    try {
      setLoading(true);
      
      const response = await fetch('/api/vault/get-vaults', {
        method: 'GET',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${user.token}`
        }
      });

      if (response.ok) {
        const vaultData = await response.json();
        if (vaultData.vaults && vaultData.vaults.length > 0) {
          setVaults(vaultData.vaults);
          return;
        }
      }

      if (user.isVIP) {
        const userVault = predefinedVIPVaults.find(v => v.email === user.email);
        if (userVault) {
          const mockVault: Vault = {
            vaultId: `vip-${user.username}-${Date.now()}`,
            ownerId: user.email,
            vaultType: 'callable_vip',
            balance: userVault.amount,
            currency: userVault.currency,
            isCallable: true,
            insurancePolicy: {
              policyId: `ins-${Date.now()}`,
              coverageAmount: userVault.amount * 2,
              policyType: 'sovereign_surety'
            },
            suretyBond: {
              bondId: `bond-${Date.now()}`,
              bondAmount: userVault.amount * 1.1,
              bondType: 'notarised_sovereign'
            },
            createdAt: new Date().toISOString()
          };
          setVaults([mockVault]);
        }
      }
    } catch (error) {
      setError('Failed to load vaults');
      console.error('Error loading vaults:', error);
    } finally {
      setLoading(false);
    }
  };

  const createCallableVault = async (vaultAmount: number, custodianId: string) => {
    try {
      const response = await fetch('/api/onboarding/create-callable-vault', {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          'Authorization': `Bearer ${user.token}`
        },
        body: JSON.stringify({
          custodianId,
          vaultAmount
        })
      });

      if (response.ok) {
        const result = await response.json();
        await loadVaults(); // Reload vaults
        setShowCreateVault(false);
        return result;
      } else {
        throw new Error('Failed to create vault');
      }
    } catch (error) {
      setError('Failed to create callable vault');
      console.error('Error creating vault:', error);
    }
  };

  const formatCurrency = (amount: number, currency: string) => {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency,
      minimumFractionDigits: 0,
      maximumFractionDigits: 0
    }).format(amount);
  };

  if (loading) {
    return (
      <div className="loading-container">
        <div className="loading-spinner"></div>
        <p>Loading vault management...</p>
      </div>
    );
  }

  return (
    <div className="vault-management-container">
      <div className="vault-header">
        <h2>VIP Vault Management</h2>
        <div className="vault-actions">
          <button 
            onClick={() => setShowCreateVault(true)}
            className="create-vault-btn"
          >
            Create Callable Vault
          </button>
          <button 
            onClick={loadVaults}
            className="refresh-btn"
          >
            Refresh
          </button>
        </div>
      </div>

      {error && (
        <div className="error-message">
          {error}
        </div>
      )}

      <div className="vaults-grid">
        {vaults.map((vault) => (
          <div 
            key={vault.vaultId} 
            className={`vault-card ${vault.isCallable ? 'callable' : 'standard'}`}
            onClick={() => setSelectedVault(vault)}
          >
            <div className="vault-header-info">
              <h3>{vault.vaultType.replace('_', ' ').toUpperCase()}</h3>
              <span className={`vault-status ${vault.isCallable ? 'callable' : 'standard'}`}>
                {vault.isCallable ? 'Callable' : 'Standard'}
              </span>
            </div>
            
            <div className="vault-balance">
              <span className="balance-label">Balance</span>
              <span className="balance-amount">
                {formatCurrency(vault.balance, vault.currency)}
              </span>
            </div>

            <div className="vault-details">
              <div className="detail-item">
                <span>Owner:</span>
                <span>{vault.ownerId}</span>
              </div>
              <div className="detail-item">
                <span>Vault ID:</span>
                <span>{vault.vaultId.substring(0, 8)}...</span>
              </div>
            </div>

            {vault.insurancePolicy && (
              <div className="insurance-info">
                <h4>Insurance Coverage</h4>
                <p>{formatCurrency(vault.insurancePolicy.coverageAmount, vault.currency)}</p>
                <span className="policy-type">{vault.insurancePolicy.policyType}</span>
              </div>
            )}

            {vault.suretyBond && (
              <div className="surety-bond-info">
                <h4>Surety Bond</h4>
                <p>{formatCurrency(vault.suretyBond.bondAmount, vault.currency)}</p>
                <span className="bond-type">{vault.suretyBond.bondType}</span>
              </div>
            )}
          </div>
        ))}
      </div>

      {vaults.length === 0 && !loading && (
        <div className="no-vaults">
          <h3>No Vaults Found</h3>
          <p>Create your first callable vault to get started with VIP vault management.</p>
          <button 
            onClick={() => setShowCreateVault(true)}
            className="create-first-vault-btn"
          >
            Create Your First Vault
          </button>
        </div>
      )}

      {showCreateVault && (
        <CreateVaultModal 
          onClose={() => setShowCreateVault(false)}
          onCreate={createCallableVault}
          user={user}
        />
      )}

      {selectedVault && (
        <VaultDetailModal 
          vault={selectedVault}
          onClose={() => setSelectedVault(null)}
          user={user}
        />
      )}
    </div>
  );
};

const CreateVaultModal: React.FC<{
  onClose: () => void;
  onCreate: (amount: number, custodian: string) => Promise<any>;
  user: any;
}> = ({ onClose, onCreate, user }) => {
  const [vaultAmount, setVaultAmount] = useState(10000000);
  const [custodianId, setCustodianId] = useState('barclays-institutional-custody');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoading(true);
    try {
      await onCreate(vaultAmount, custodianId);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="modal-overlay">
      <div className="modal-content">
        <div className="modal-header">
          <h3>Create Callable Vault</h3>
          <button onClick={onClose} className="close-btn">×</button>
        </div>
        
        <form onSubmit={handleSubmit} className="create-vault-form">
          <div className="form-group">
            <label>Vault Amount (EUR)</label>
            <input
              type="number"
              value={vaultAmount}
              onChange={(e) => setVaultAmount(Number(e.target.value))}
              min="1000000"
              step="1000000"
              required
            />
          </div>
          
          <div className="form-group">
            <label>Custodian</label>
            <select
              value={custodianId}
              onChange={(e) => setCustodianId(e.target.value)}
              required
            >
              <option value="barclays-institutional-custody">Barclays Institutional Custody</option>
              <option value="hsbc-private-banking">HSBC Private Banking</option>
              <option value="jp-morgan-custody">JP Morgan Custody</option>
            </select>
          </div>
          
          <div className="modal-actions">
            <button type="button" onClick={onClose} className="cancel-btn">
              Cancel
            </button>
            <button type="submit" disabled={loading} className="create-btn">
              {loading ? 'Creating...' : 'Create Vault'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
};

const VaultDetailModal: React.FC<{
  vault: Vault;
  onClose: () => void;
  user: any;
}> = ({ vault, onClose, user }) => {
  return (
    <div className="modal-overlay">
      <div className="modal-content vault-detail-modal">
        <div className="modal-header">
          <h3>Vault Details</h3>
          <button onClick={onClose} className="close-btn">×</button>
        </div>
        
        <div className="vault-detail-content">
          <div className="detail-section">
            <h4>Basic Information</h4>
            <div className="detail-grid">
              <div className="detail-item">
                <span>Vault ID:</span>
                <span>{vault.vaultId}</span>
              </div>
              <div className="detail-item">
                <span>Owner:</span>
                <span>{vault.ownerId}</span>
              </div>
              <div className="detail-item">
                <span>Type:</span>
                <span>{vault.vaultType}</span>
              </div>
              <div className="detail-item">
                <span>Balance:</span>
                <span>{vault.balance.toLocaleString()} {vault.currency}</span>
              </div>
            </div>
          </div>

          {vault.insurancePolicy && (
            <div className="detail-section">
              <h4>Insurance Policy</h4>
              <div className="detail-grid">
                <div className="detail-item">
                  <span>Policy ID:</span>
                  <span>{vault.insurancePolicy.policyId}</span>
                </div>
                <div className="detail-item">
                  <span>Coverage:</span>
                  <span>{vault.insurancePolicy.coverageAmount.toLocaleString()} {vault.currency}</span>
                </div>
                <div className="detail-item">
                  <span>Type:</span>
                  <span>{vault.insurancePolicy.policyType}</span>
                </div>
              </div>
            </div>
          )}

          {vault.suretyBond && (
            <div className="detail-section">
              <h4>Surety Bond</h4>
              <div className="detail-grid">
                <div className="detail-item">
                  <span>Bond ID:</span>
                  <span>{vault.suretyBond.bondId}</span>
                </div>
                <div className="detail-item">
                  <span>Amount:</span>
                  <span>{vault.suretyBond.bondAmount.toLocaleString()} {vault.currency}</span>
                </div>
                <div className="detail-item">
                  <span>Type:</span>
                  <span>{vault.suretyBond.bondType}</span>
                </div>
              </div>
            </div>
          )}

          <div className="vault-actions">
            <button className="action-btn deposit-btn">Deposit</button>
            <button className="action-btn withdraw-btn">Withdraw</button>
            <button className="action-btn transfer-btn">Transfer</button>
            <button className="action-btn manage-btn">Manage Insurance</button>
          </div>
        </div>
      </div>
    </div>
  );
};

export default VaultManagement;
