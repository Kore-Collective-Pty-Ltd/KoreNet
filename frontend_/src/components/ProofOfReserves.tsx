import React, { useState, useEffect } from 'react';
import './ProofOfReserves.css';

interface Vault {
  vault_id: string;
  kore_id: string;
  name: string;
  amount: number;
  currency: string;
  status: string;
  type: string;
  jurisdiction?: string;
  custodians?: string[];
  blockchain_anchor?: string;
}

interface BunkerAndCryptoSummary {
  total_bunker_vaults: number;
  total_btc: number;
  total_eth: number;
  total_usdt: number;
  total_crypto_usd_equivalent: number;
  bunker_security_level?: string;
  multi_sig_enabled?: boolean;
}

interface ProofOfReservesData {
  statement_type: string;
  generated_at: string;
  generated_by: string;
  version: string;
  sync_cycle: string;
  mode: string;
  total_vaults: number;
  vaults: Vault[];
  currency_totals: { [key: string]: number };
  grand_total_usd_equivalent: number;
  bunker_and_crypto_summary?: BunkerAndCryptoSummary;
  certification: {
    certified_by: string;
    digital_signatures: string[];
    blockchain_anchored: boolean;
    compliance_verified: boolean;
  };
}

const ProofOfReserves: React.FC = () => {
  const [data, setData] = useState<ProofOfReservesData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedVault, setSelectedVault] = useState<Vault | null>(null);
  const [filterType, setFilterType] = useState<string>('all');
  const [searchTerm, setSearchTerm] = useState('');

  useEffect(() => {
    loadProofOfReserves();
  }, []);

  const loadProofOfReserves = async () => {
    try {
      setLoading(true);
      const response = await fetch('/api/vault/proof-of-reserves');
      
      if (response.ok) {
        const reservesData = await response.json();
        setData(reservesData);
      } else {
        const localResponse = await fetch('/comprehensive_vault_proof_of_reserves.json');
        const reservesData = await localResponse.json();
        setData(reservesData);
      }
    } catch (error) {
      setError('Failed to load proof of reserves');
      console.error('Error loading proof of reserves:', error);
    } finally {
      setLoading(false);
    }
  };

  const formatCurrency = (amount: number, currency: string) => {
    if (amount >= 1e15) {
      return `${(amount / 1e15).toFixed(2)} Quadrillion ${currency}`;
    } else if (amount >= 1e12) {
      return `${(amount / 1e12).toFixed(2)} Trillion ${currency}`;
    } else if (amount >= 1e9) {
      return `${(amount / 1e9).toFixed(2)} Billion ${currency}`;
    } else if (amount >= 1e6) {
      return `${(amount / 1e6).toFixed(2)} Million ${currency}`;
    }
    
    const fiatCurrencies = ['USD', 'EUR', 'GBP', 'ZAR', 'AED', 'PHP', 'OMR', 'CNY', 'JPY', 'CHF'];
    if (fiatCurrencies.includes(currency)) {
      return new Intl.NumberFormat('en-US', {
        style: 'currency',
        currency: currency,
        minimumFractionDigits: 0,
        maximumFractionDigits: 0
      }).format(amount);
    }
    
    return `${amount.toLocaleString('en-US', { minimumFractionDigits: 0, maximumFractionDigits: 2 })} ${currency}`;
  };

  const getFilteredVaults = () => {
    if (!data) return [];
    
    let filtered = data.vaults;
    
    if (filterType !== 'all') {
      filtered = filtered.filter(v => v.type === filterType);
    }
    
    if (searchTerm) {
      filtered = filtered.filter(v => 
        v.name.toLowerCase().includes(searchTerm.toLowerCase()) ||
        v.vault_id.toLowerCase().includes(searchTerm.toLowerCase()) ||
        v.kore_id.toLowerCase().includes(searchTerm.toLowerCase())
      );
    }
    
    return filtered;
  };

  const getBunkerVaults = () => {
    if (!data) return [];
    return data.vaults.filter(v => 
      v.type === 'bunker_reserve' || 
      v.type === 'master_crypto_wallet' ||
      v.type === 'institutional_crypto' ||
      v.type === 'stablecoin_reserve' ||
      v.type === 'sovereign_crypto_reserve'
    );
  };

  const getVaultTypes = () => {
    if (!data) return [];
    return Array.from(new Set(data.vaults.map(v => v.type)));
  };

  const generateTransactionLink = (vaultId: string) => {
    return `/verify/vault/${vaultId}`;
  };

  const generateBlockchainLink = (anchor: string) => {
    return `https://blockchain.korenet.cloud/anchor/${anchor}`;
  };

  if (loading) {
    return (
      <div className="loading-container">
        <div className="loading-spinner"></div>
        <p>Loading Proof of Reserves...</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="error-container">
        <h2>Error Loading Proof of Reserves</h2>
        <p>{error}</p>
        <button onClick={loadProofOfReserves} className="retry-btn">
          Retry
        </button>
      </div>
    );
  }

  return (
    <div className="proof-of-reserves-container">
      <header className="por-header">
        <div className="header-content">
          <h1>KoreVault Quantum vX — Official Proof of Reserves</h1>
          <div className="header-meta">
            <div className="meta-item">
              <span className="label">Statement Date:</span>
              <span className="value">{new Date(data.generated_at).toLocaleString()}</span>
            </div>
            <div className="meta-item">
              <span className="label">Sync Cycle:</span>
              <span className="value">{data.sync_cycle}</span>
            </div>
            <div className="meta-item">
              <span className="label">Mode:</span>
              <span className="value status-operational">{data.mode}</span>
            </div>
          </div>
        </div>
      </header>

      <section className="summary-section">
        <div className="summary-card grand-total">
          <h2>Total Portfolio Value (Live)</h2>
          <div className="total-amount">
            ${data.grand_total_usd_equivalent.toLocaleString('en-US', { 
              minimumFractionDigits: 0, 
              maximumFractionDigits: 0 
            })}
          </div>
          <div className="total-vaults">
            {data.total_vaults} Vaults Across All Regions
          </div>
        </div>

        <div className="currency-breakdown">
          <h3>Holdings by Currency</h3>
          <div className="currency-grid">
            {Object.entries(data.currency_totals)
              .filter(([currency]) => {
                const fiatCurrencies = ['USD', 'EUR', 'GBP', 'ZAR', 'AED', 'PHP', 'OMR', 'CNY', 'JPY', 'CHF'];
                return fiatCurrencies.includes(currency);
              })
              .sort(([, a], [, b]) => b - a)
              .map(([currency, amount]) => (
                <div key={currency} className="currency-card">
                  <div className="currency-code">{currency}</div>
                  <div className="currency-amount">
                    {formatCurrency(amount, currency)}
                  </div>
                </div>
              ))}
          </div>
        </div>
      </section>

      <section className="mahkkotta-highlight">
        <h2>🏛️ Mahkkotta Sovereign Vault</h2>
        {data.vaults
          .filter(v => v.vault_id === 'MAHKOTA-VAULT-20251018225553')
          .map(vault => (
            <div key={vault.vault_id} className="mahkkotta-card">
              <div className="vault-info">
                <h3>{vault.name}</h3>
                <div className="vault-details">
                  <div className="detail-row">
                    <span className="label">Balance:</span>
                    <span className="value highlight">
                      {formatCurrency(vault.amount, vault.currency)}
                    </span>
                  </div>
                  <div className="detail-row">
                    <span className="label">Jurisdiction:</span>
                    <span className="value">{vault.jurisdiction}</span>
                  </div>
                  <div className="detail-row">
                    <span className="label">Status:</span>
                    <span className="value status-badge">{vault.status}</span>
                  </div>
                  <div className="detail-row">
                    <span className="label">Custodians:</span>
                    <span className="value">{vault.custodians?.join(', ')}</span>
                  </div>
                  {vault.blockchain_anchor && (
                    <div className="detail-row">
                      <span className="label">Blockchain Anchor:</span>
                      <a 
                        href={generateBlockchainLink(vault.blockchain_anchor)}
                        className="blockchain-link"
                        target="_blank"
                        rel="noopener noreferrer"
                      >
                        {vault.blockchain_anchor.substring(0, 16)}...
                      </a>
                    </div>
                  )}
                </div>
              </div>
              <div className="vault-actions">
                <a 
                  href={generateTransactionLink(vault.vault_id)}
                  className="verify-btn"
                >
                  Verify Transactions
                </a>
              </div>
            </div>
          ))}
      </section>

      <section className="bunker-crypto-highlight">
        <h2>🔐 Bunker Vaults & Cryptocurrency Holdings</h2>
        <div className="crypto-summary">
          {data.bunker_and_crypto_summary && (
            <div className="crypto-stats">
              <div className="crypto-stat-card">
                <div className="stat-label">Total Bunker Vaults</div>
                <div className="stat-value">{data.bunker_and_crypto_summary.total_bunker_vaults}</div>
              </div>
              <div className="crypto-stat-card">
                <div className="stat-label">Total Bitcoin (BTC)</div>
                <div className="stat-value">{data.bunker_and_crypto_summary.total_btc.toLocaleString()} BTC</div>
              </div>
              <div className="crypto-stat-card">
                <div className="stat-label">Total Ethereum (ETH)</div>
                <div className="stat-value">{data.bunker_and_crypto_summary.total_eth.toLocaleString()} ETH</div>
              </div>
              <div className="crypto-stat-card">
                <div className="stat-label">Total USDT</div>
                <div className="stat-value">{formatCurrency(data.bunker_and_crypto_summary.total_usdt, 'USD')}</div>
              </div>
              <div className="crypto-stat-card grand">
                <div className="stat-label">Total Crypto USD Value</div>
                <div className="stat-value">{formatCurrency(data.bunker_and_crypto_summary.total_crypto_usd_equivalent, 'USD')}</div>
              </div>
            </div>
          )}
        </div>
        
        <div className="bunker-vaults-grid">
          {getBunkerVaults().map(vault => (
            <div key={vault.vault_id} className="bunker-vault-card">
              <div className="vault-header">
                <h3>{vault.name}</h3>
                <span className={`vault-type-badge ${vault.type}`}>{vault.type}</span>
              </div>
              <div className="vault-body">
                <div className="vault-balance-large">
                  {formatCurrency(vault.amount, vault.currency)}
                </div>
                <div className="vault-meta">
                  <div className="meta-row">
                    <span className="label">Status:</span>
                    <span className={`status-badge ${vault.status.toLowerCase()}`}>{vault.status}</span>
                  </div>
                  {vault.jurisdiction && (
                    <div className="meta-row">
                      <span className="label">Jurisdiction:</span>
                      <span>{vault.jurisdiction}</span>
                    </div>
                  )}
                  {vault.blockchain_anchor && (
                    <div className="meta-row">
                      <span className="label">Blockchain:</span>
                      <span>{vault.blockchain_anchor}</span>
                    </div>
                  )}
                  {vault.custodians && vault.custodians.length > 0 && (
                    <div className="meta-row">
                      <span className="label">Custodians:</span>
                      <span>{vault.custodians.slice(0, 2).join(', ')}</span>
                    </div>
                  )}
                </div>
              </div>
              <div className="vault-footer">
                <a 
                  href={generateTransactionLink(vault.vault_id)}
                  className="verify-btn-small"
                >
                  Verify Transactions
                </a>
                <button 
                  onClick={() => setSelectedVault(vault)}
                  className="details-btn-small"
                >
                  View Details
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="vaults-section">
        <div className="section-header">
          <h2>All Vaults</h2>
          <div className="filters">
            <input
              type="text"
              placeholder="Search vaults..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="search-input"
            />
            <select
              value={filterType}
              onChange={(e) => setFilterType(e.target.value)}
              className="filter-select"
            >
              <option value="all">All Types</option>
              {getVaultTypes().map(type => (
                <option key={type} value={type}>{type}</option>
              ))}
            </select>
          </div>
        </div>

        <div className="vaults-table-container">
          <table className="vaults-table">
            <thead>
              <tr>
                <th>Vault Name</th>
                <th>Type</th>
                <th>Balance</th>
                <th>Currency</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              {getFilteredVaults().map((vault) => (
                <tr key={vault.vault_id} onClick={() => setSelectedVault(vault)}>
                  <td className="vault-name">{vault.name}</td>
                  <td className="vault-type">{vault.type}</td>
                  <td className="vault-balance">
                    {formatCurrency(vault.amount, vault.currency)}
                  </td>
                  <td className="vault-currency">{vault.currency}</td>
                  <td className="vault-status">
                    <span className={`status-badge ${vault.status.toLowerCase()}`}>
                      {vault.status}
                    </span>
                  </td>
                  <td className="vault-actions">
                    <a 
                      href={generateTransactionLink(vault.vault_id)}
                      className="verify-link"
                      onClick={(e) => e.stopPropagation()}
                    >
                      Verify
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      <section className="certification-section">
        <h2>Certification & Compliance</h2>
        <div className="certification-card">
          <div className="cert-item">
            <span className="label">Certified by:</span>
            <span className="value">{data.certification.certified_by}</span>
          </div>
          <div className="cert-item">
            <span className="label">Digital Signatures:</span>
            <div className="signatures">
              {data.certification.digital_signatures.map((sig, idx) => (
                <span key={idx} className="signature-badge">{sig}</span>
              ))}
            </div>
          </div>
          <div className="cert-item">
            <span className="label">Blockchain Anchored:</span>
            <span className={`value ${data.certification.blockchain_anchored ? 'verified' : ''}`}>
              {data.certification.blockchain_anchored ? '✓ Yes' : '✗ No'}
            </span>
          </div>
          <div className="cert-item">
            <span className="label">Compliance Verified:</span>
            <span className={`value ${data.certification.compliance_verified ? 'verified' : ''}`}>
              {data.certification.compliance_verified ? '✓ Yes' : '✗ No'}
            </span>
          </div>
        </div>
      </section>

      <footer className="por-footer">
        <p>End of Statement</p>
        <p className="disclaimer">
          This statement is automatically generated and certified by the KoreVault Quantum vX 
          Automated Custodian System. All values are live and updated every {data.sync_cycle}.
        </p>
      </footer>

      {selectedVault && (
        <VaultDetailModal 
          vault={selectedVault}
          onClose={() => setSelectedVault(null)}
        />
      )}
    </div>
  );
};

const VaultDetailModal: React.FC<{
  vault: Vault;
  onClose: () => void;
}> = ({ vault, onClose }) => {
  const formatCurrency = (amount: number, currency: string) => {
    if (amount >= 1e15) {
      return `${(amount / 1e15).toFixed(2)} Quadrillion ${currency}`;
    } else if (amount >= 1e12) {
      return `${(amount / 1e12).toFixed(2)} Trillion ${currency}`;
    } else if (amount >= 1e9) {
      return `${(amount / 1e9).toFixed(2)} Billion ${currency}`;
    }
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: currency,
      minimumFractionDigits: 0,
      maximumFractionDigits: 0
    }).format(amount);
  };

  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content vault-detail-modal" onClick={(e) => e.stopPropagation()}>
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
                <span>{vault.vault_id}</span>
              </div>
              <div className="detail-item">
                <span>KoreID:</span>
                <span>{vault.kore_id}</span>
              </div>
              <div className="detail-item">
                <span>Name:</span>
                <span>{vault.name}</span>
              </div>
              <div className="detail-item">
                <span>Type:</span>
                <span>{vault.type}</span>
              </div>
              <div className="detail-item">
                <span>Balance:</span>
                <span className="highlight">{formatCurrency(vault.amount, vault.currency)}</span>
              </div>
              <div className="detail-item">
                <span>Status:</span>
                <span className={`status-badge ${vault.status.toLowerCase()}`}>
                  {vault.status}
                </span>
              </div>
              {vault.jurisdiction && (
                <div className="detail-item">
                  <span>Jurisdiction:</span>
                  <span>{vault.jurisdiction}</span>
                </div>
              )}
              {vault.custodians && vault.custodians.length > 0 && (
                <div className="detail-item">
                  <span>Custodians:</span>
                  <span>{vault.custodians.join(', ')}</span>
                </div>
              )}
              {vault.blockchain_anchor && (
                <div className="detail-item">
                  <span>Blockchain Anchor:</span>
                  <a 
                    href={`https://blockchain.korenet.cloud/anchor/${vault.blockchain_anchor}`}
                    className="blockchain-link"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    View on Blockchain
                  </a>
                </div>
              )}
            </div>
          </div>

          <div className="vault-actions">
            <a 
              href={`/verify/vault/${vault.vault_id}`}
              className="action-btn verify-btn"
            >
              Verify Transactions
            </a>
            <a 
              href={`/api/vault/${vault.vault_id}/certificate`}
              className="action-btn download-btn"
              target="_blank"
              rel="noopener noreferrer"
            >
              Download Certificate
            </a>
          </div>
        </div>
      </div>
    </div>
  );
};

export default ProofOfReserves;
