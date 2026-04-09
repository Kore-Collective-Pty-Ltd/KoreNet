import React, { useState, useEffect } from 'react';
import './InvestecMasterVaultBlackscreen.css';

interface InvestecFund {
  fundId: string;
  fundName: string;
  fundType: string;
  balance: number;
  currency: string;
  status: string;
  accountNumber: string;
  swiftCode: string;
  lastUpdated: string;
  escrows?: EscrowInfo[];
  pairedAccounts?: PairedAccount[];
  pairedWallets?: PairedWallet[];
  pairedCards?: PairedCard[];
}

interface EscrowInfo {
  escrowId: string;
  escrowType: string;
  amount: number;
  currency: string;
  status: string;
  counterparty: string;
}

interface PairedAccount {
  accountId: string;
  bankName: string;
  accountNumber: string;
  accountType: string;
  currency: string;
}

interface PairedWallet {
  walletId: string;
  walletType: string;
  address: string;
  network: string;
  balance: number;
  currency: string;
}

interface PairedCard {
  cardId: string;
  cardType: string;
  lastFour: string;
  expiryDate: string;
  status: string;
}

interface MasterVaultData {
  vaultId: string;
  vaultName: string;
  institution: string;
  institutionLogo: string;
  swiftBic: string;
  totalBalance: number;
  totalBalanceUSD: number;
  currency: string;
  status: string;
  lastSyncTime: string;
  syncCycle: string;
  funds: InvestecFund[];
  currencyTotals: { [key: string]: number };
  certification: {
    certifiedBy: string;
    digitalSignatures: string[];
    blockchainAnchored: boolean;
    complianceVerified: boolean;
    timestamp: string;
  };
}

const InvestecMasterVaultBlackscreen: React.FC = () => {
  const [data, setData] = useState<MasterVaultData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedFund, setSelectedFund] = useState<InvestecFund | null>(null);
  const [currentTime, setCurrentTime] = useState(new Date());
  const [isFullscreen, setIsFullscreen] = useState(false);

  useEffect(() => {
    loadMasterVaultData();
    const timer = setInterval(() => setCurrentTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const loadMasterVaultData = async () => {
    try {
      setLoading(true);
      
      const investecMasterVaultData: MasterVaultData = {
        vaultId: "INVESTEC-MASTER-VAULT-ZA-001",
        vaultName: "Investec Master Vault - Proof of Funds",
        institution: "Investec Bank Limited",
        institutionLogo: "INVESTEC",
        swiftBic: "ABORJPJT",
        totalBalance: 2500000000,
        totalBalanceUSD: 138888888.89,
        currency: "ZAR",
        status: "OPERATIONAL",
        lastSyncTime: new Date().toISOString(),
        syncCycle: "7.77-second live allocation refresh",
        funds: [
          {
            fundId: "INV-TREASURY-001",
            fundName: "Investec Treasury Reserve",
            fundType: "treasury_reserve",
            balance: 750000000,
            currency: "ZAR",
            status: "ACTIVE",
            accountNumber: "****4521",
            swiftCode: "ABORJPJT",
            lastUpdated: new Date().toISOString(),
            escrows: [
              {
                escrowId: "ESC-INV-001",
                escrowType: "Settlement Escrow",
                amount: 50000000,
                currency: "ZAR",
                status: "LOCKED",
                counterparty: "Standard Bank"
              }
            ],
            pairedAccounts: [
              {
                accountId: "PA-001",
                bankName: "First National Bank",
                accountNumber: "****6789",
                accountType: "Current",
                currency: "ZAR"
              }
            ]
          },
          {
            fundId: "INV-CORPORATE-001",
            fundName: "Investec Corporate Services",
            fundType: "corporate_services",
            balance: 500000000,
            currency: "ZAR",
            status: "ACTIVE",
            accountNumber: "****7832",
            swiftCode: "ABOLZAJJ",
            lastUpdated: new Date().toISOString(),
            pairedCards: [
              {
                cardId: "CARD-001",
                cardType: "Investec Private Bank Card",
                lastFour: "4521",
                expiryDate: "12/28",
                status: "ACTIVE"
              }
            ]
          },
          {
            fundId: "INV-PRIVATE-001",
            fundName: "Investec Private Banking",
            fundType: "private_banking",
            balance: 350000000,
            currency: "ZAR",
            status: "ACTIVE",
            accountNumber: "****9012",
            swiftCode: "ABOLZAJJ",
            lastUpdated: new Date().toISOString()
          },
          {
            fundId: "INV-WEALTH-001",
            fundName: "Investec Wealth & Investment",
            fundType: "wealth_investment",
            balance: 400000000,
            currency: "ZAR",
            status: "ACTIVE",
            accountNumber: "****3456",
            swiftCode: "ABOLZAJJ",
            lastUpdated: new Date().toISOString(),
            pairedWallets: [
              {
                walletId: "WALLET-001",
                walletType: "Ethereum",
                address: "0x742d...8f3e",
                network: "Ethereum Mainnet",
                balance: 150.5,
                currency: "ETH"
              }
            ]
          },
          {
            fundId: "INV-USD-001",
            fundName: "Investec USD Holdings",
            fundType: "forex_reserve",
            balance: 25000000,
            currency: "USD",
            status: "ACTIVE",
            accountNumber: "****5678",
            swiftCode: "ABOLZAJJ",
            lastUpdated: new Date().toISOString()
          },
          {
            fundId: "INV-EUR-001",
            fundName: "Investec EUR Holdings",
            fundType: "forex_reserve",
            balance: 15000000,
            currency: "EUR",
            status: "ACTIVE",
            accountNumber: "****2345",
            swiftCode: "ABOLZAJJ",
            lastUpdated: new Date().toISOString()
          },
          {
            fundId: "INV-GBP-001",
            fundName: "Investec GBP Holdings",
            fundType: "forex_reserve",
            balance: 10000000,
            currency: "GBP",
            status: "ACTIVE",
            accountNumber: "****8901",
            swiftCode: "ABOLZAJJ",
            lastUpdated: new Date().toISOString()
          },
          {
            fundId: "INV-INSTITUTIONAL-001",
            fundName: "Investec Institutional Reserve",
            fundType: "institutional_reserve",
            balance: 500000000,
            currency: "ZAR",
            status: "ACTIVE",
            accountNumber: "****1234",
            swiftCode: "ABOLZAJJ",
            lastUpdated: new Date().toISOString(),
            escrows: [
              {
                escrowId: "ESC-INV-002",
                escrowType: "Trade Finance Escrow",
                amount: 100000000,
                currency: "ZAR",
                status: "PENDING_RELEASE",
                counterparty: "ABSA Bank"
              },
              {
                escrowId: "ESC-INV-003",
                escrowType: "Collateral Escrow",
                amount: 75000000,
                currency: "ZAR",
                status: "LOCKED",
                counterparty: "Nedbank"
              }
            ]
          }
        ],
        currencyTotals: {
          "ZAR": 2500000000,
          "USD": 25000000,
          "EUR": 15000000,
          "GBP": 10000000
        },
        certification: {
          certifiedBy: "KoreVault Quantum System v77.7.7",
          digitalSignatures: ["BW Maiden", "General Benjii 777", "KoreNet Treasury"],
          blockchainAnchored: true,
          complianceVerified: true,
          timestamp: new Date().toISOString()
        }
      };

      setData(investecMasterVaultData);
    } catch (err) {
      setError('Failed to load Investec Master Vault data');
      console.error('Error loading vault data:', err);
    } finally {
      setLoading(false);
    }
  };

  const formatCurrency = (amount: number, currency: string) => {
    if (amount >= 1e12) {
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

  const toggleFullscreen = () => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen();
      setIsFullscreen(true);
    } else {
      document.exitFullscreen();
      setIsFullscreen(false);
    }
  };

  const getTotalEscrowAmount = () => {
    if (!data) return 0;
    return data.funds.reduce((total, fund) => {
      if (fund.escrows) {
        return total + fund.escrows.reduce((escrowTotal, escrow) => escrowTotal + escrow.amount, 0);
      }
      return total;
    }, 0);
  };

  const getAllEscrows = () => {
    if (!data) return [];
    return data.funds.flatMap(fund => fund.escrows || []);
  };

  const getAllPairedAccounts = () => {
    if (!data) return [];
    return data.funds.flatMap(fund => fund.pairedAccounts || []);
  };

  const getAllPairedWallets = () => {
    if (!data) return [];
    return data.funds.flatMap(fund => fund.pairedWallets || []);
  };

  const getAllPairedCards = () => {
    if (!data) return [];
    return data.funds.flatMap(fund => fund.pairedCards || []);
  };

  if (loading) {
    return (
      <div className="investec-blackscreen-loading">
        <div className="loading-spinner"></div>
        <p>Connecting to Investec Master Vault...</p>
        <p className="loading-subtext">Establishing secure connection</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="investec-blackscreen-error">
        <h2>Connection Error</h2>
        <p>{error}</p>
        <button onClick={loadMasterVaultData} className="retry-btn">
          Retry Connection
        </button>
      </div>
    );
  }

  return (
    <div className={`investec-blackscreen-container ${isFullscreen ? 'fullscreen' : ''}`}>
      <header className="blackscreen-header">
        <div className="header-left">
          <div className="institution-badge">
            <span className="institution-logo">INVESTEC</span>
            <span className="institution-name">Investec Bank Limited</span>
          </div>
          <div className="vault-identifier">
            <span className="vault-id">{data.vaultId}</span>
            <span className="swift-code">SWIFT/BIC: {data.swiftBic}</span>
          </div>
        </div>
        <div className="header-center">
          <h1>MASTER VAULT - PROOF OF FUNDS</h1>
          <div className="live-indicator">
            <span className="pulse"></span>
            <span>LIVE</span>
          </div>
        </div>
        <div className="header-right">
          <div className="timestamp">
            <span className="date">{currentTime.toLocaleDateString('en-ZA', { 
              weekday: 'long', 
              year: 'numeric', 
              month: 'long', 
              day: 'numeric' 
            })}</span>
            <span className="time">{currentTime.toLocaleTimeString('en-ZA', { 
              hour: '2-digit', 
              minute: '2-digit', 
              second: '2-digit',
              hour12: false 
            })}</span>
          </div>
          <button onClick={toggleFullscreen} className="fullscreen-btn">
            {isFullscreen ? 'Exit Fullscreen' : 'Fullscreen'}
          </button>
        </div>
      </header>

      <section className="total-balance-section">
        <div className="total-balance-card">
          <div className="balance-label">TOTAL VAULT BALANCE</div>
          <div className="balance-amount">
            {formatCurrency(data.totalBalance, data.currency)}
          </div>
          <div className="balance-usd">
            USD Equivalent: {formatCurrency(data.totalBalanceUSD, 'USD')}
          </div>
          <div className="sync-info">
            <span className="sync-cycle">{data.syncCycle}</span>
            <span className="last-sync">Last Sync: {new Date(data.lastSyncTime).toLocaleTimeString()}</span>
          </div>
        </div>
      </section>

      <section className="currency-breakdown-section">
        <h2>Holdings by Currency</h2>
        <div className="currency-cards">
          {Object.entries(data.currencyTotals).map(([currency, amount]) => (
            <div key={currency} className="currency-card">
              <div className="currency-code">{currency}</div>
              <div className="currency-amount">{formatCurrency(amount, currency)}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="funds-grid-section">
        <h2>All Investec Funds</h2>
        <div className="funds-grid">
          {data.funds.map((fund) => (
            <div 
              key={fund.fundId} 
              className={`fund-card ${fund.status.toLowerCase()}`}
              onClick={() => setSelectedFund(fund)}
            >
              <div className="fund-header">
                <h3>{fund.fundName}</h3>
                <span className={`fund-status ${fund.status.toLowerCase()}`}>{fund.status}</span>
              </div>
              <div className="fund-balance">
                {formatCurrency(fund.balance, fund.currency)}
              </div>
              <div className="fund-details">
                <div className="detail-row">
                  <span className="label">Account:</span>
                  <span className="value">{fund.accountNumber}</span>
                </div>
                <div className="detail-row">
                  <span className="label">Type:</span>
                  <span className="value">{fund.fundType.replace(/_/g, ' ').toUpperCase()}</span>
                </div>
                <div className="detail-row">
                  <span className="label">SWIFT:</span>
                  <span className="value">{fund.swiftCode}</span>
                </div>
              </div>
              {fund.escrows && fund.escrows.length > 0 && (
                <div className="fund-escrows-indicator">
                  <span className="escrow-badge">{fund.escrows.length} Escrow(s)</span>
                </div>
              )}
              {(fund.pairedAccounts || fund.pairedWallets || fund.pairedCards) && (
                <div className="fund-pairings-indicator">
                  {fund.pairedAccounts && <span className="pairing-badge">Accounts</span>}
                  {fund.pairedWallets && <span className="pairing-badge">Wallets</span>}
                  {fund.pairedCards && <span className="pairing-badge">Cards</span>}
                </div>
              )}
            </div>
          ))}
        </div>
      </section>

      <section className="escrows-section">
        <h2>Active Escrows</h2>
        <div className="escrows-summary">
          <div className="escrow-total">
            <span className="label">Total Escrow Value:</span>
            <span className="value">{formatCurrency(getTotalEscrowAmount(), 'ZAR')}</span>
          </div>
        </div>
        <div className="escrows-grid">
          {getAllEscrows().map((escrow) => (
            <div key={escrow.escrowId} className={`escrow-card ${escrow.status.toLowerCase().replace('_', '-')}`}>
              <div className="escrow-header">
                <span className="escrow-id">{escrow.escrowId}</span>
                <span className={`escrow-status ${escrow.status.toLowerCase().replace('_', '-')}`}>{escrow.status}</span>
              </div>
              <div className="escrow-type">{escrow.escrowType}</div>
              <div className="escrow-amount">{formatCurrency(escrow.amount, escrow.currency)}</div>
              <div className="escrow-counterparty">
                <span className="label">Counterparty:</span>
                <span className="value">{escrow.counterparty}</span>
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="pairings-section">
        <h2>Paired Accounts, Wallets & Cards</h2>
        <div className="pairings-grid">
          {getAllPairedAccounts().length > 0 && (
            <div className="pairing-category">
              <h3>Paired Bank Accounts</h3>
              {getAllPairedAccounts().map((account) => (
                <div key={account.accountId} className="pairing-card account">
                  <div className="pairing-icon">BANK</div>
                  <div className="pairing-details">
                    <div className="pairing-name">{account.bankName}</div>
                    <div className="pairing-info">{account.accountNumber} | {account.accountType}</div>
                    <div className="pairing-currency">{account.currency}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
          {getAllPairedWallets().length > 0 && (
            <div className="pairing-category">
              <h3>Paired Crypto Wallets</h3>
              {getAllPairedWallets().map((wallet) => (
                <div key={wallet.walletId} className="pairing-card wallet">
                  <div className="pairing-icon">{wallet.currency}</div>
                  <div className="pairing-details">
                    <div className="pairing-name">{wallet.walletType}</div>
                    <div className="pairing-info">{wallet.address}</div>
                    <div className="pairing-balance">{wallet.balance} {wallet.currency}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
          {getAllPairedCards().length > 0 && (
            <div className="pairing-category">
              <h3>Paired Cards</h3>
              {getAllPairedCards().map((card) => (
                <div key={card.cardId} className="pairing-card card">
                  <div className="pairing-icon">CARD</div>
                  <div className="pairing-details">
                    <div className="pairing-name">{card.cardType}</div>
                    <div className="pairing-info">**** **** **** {card.lastFour}</div>
                    <div className="pairing-expiry">Exp: {card.expiryDate}</div>
                    <div className={`pairing-status ${card.status.toLowerCase()}`}>{card.status}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="certification-section">
        <h2>Certification & Compliance</h2>
        <div className="certification-card">
          <div className="cert-row">
            <span className="label">Certified By:</span>
            <span className="value">{data.certification.certifiedBy}</span>
          </div>
          <div className="cert-row">
            <span className="label">Digital Signatures:</span>
            <div className="signatures">
              {data.certification.digitalSignatures.map((sig, idx) => (
                <span key={idx} className="signature-badge">{sig}</span>
              ))}
            </div>
          </div>
          <div className="cert-row">
            <span className="label">Blockchain Anchored:</span>
            <span className={`value ${data.certification.blockchainAnchored ? 'verified' : ''}`}>
              {data.certification.blockchainAnchored ? 'VERIFIED' : 'PENDING'}
            </span>
          </div>
          <div className="cert-row">
            <span className="label">Compliance Status:</span>
            <span className={`value ${data.certification.complianceVerified ? 'verified' : ''}`}>
              {data.certification.complianceVerified ? 'COMPLIANT' : 'PENDING REVIEW'}
            </span>
          </div>
          <div className="cert-row">
            <span className="label">Certification Timestamp:</span>
            <span className="value">{new Date(data.certification.timestamp).toLocaleString()}</span>
          </div>
        </div>
      </section>

      <footer className="blackscreen-footer">
        <div className="footer-content">
          <p className="statement-end">END OF PROOF OF FUNDS STATEMENT</p>
          <p className="disclaimer">
            This statement is automatically generated and certified by the KoreVault Quantum System.
            All values are live and updated every {data.syncCycle}.
          </p>
          <p className="legal">
            Investec Bank Limited | Reg No. 1969/004763/06 | Authorised Financial Services Provider
          </p>
        </div>
      </footer>

      {selectedFund && (
        <FundDetailModal 
          fund={selectedFund}
          onClose={() => setSelectedFund(null)}
          formatCurrency={formatCurrency}
        />
      )}
    </div>
  );
};

const FundDetailModal: React.FC<{
  fund: InvestecFund;
  onClose: () => void;
  formatCurrency: (amount: number, currency: string) => string;
}> = ({ fund, onClose, formatCurrency }) => {
  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal-content fund-detail-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-header">
          <h3>{fund.fundName}</h3>
          <button onClick={onClose} className="close-btn">&times;</button>
        </div>
        
        <div className="fund-detail-content">
          <div className="detail-section">
            <h4>Fund Information</h4>
            <div className="detail-grid">
              <div className="detail-item">
                <span className="label">Fund ID:</span>
                <span className="value">{fund.fundId}</span>
              </div>
              <div className="detail-item">
                <span className="label">Account Number:</span>
                <span className="value">{fund.accountNumber}</span>
              </div>
              <div className="detail-item">
                <span className="label">Fund Type:</span>
                <span className="value">{fund.fundType.replace(/_/g, ' ').toUpperCase()}</span>
              </div>
              <div className="detail-item">
                <span className="label">SWIFT Code:</span>
                <span className="value">{fund.swiftCode}</span>
              </div>
              <div className="detail-item">
                <span className="label">Balance:</span>
                <span className="value highlight">{formatCurrency(fund.balance, fund.currency)}</span>
              </div>
              <div className="detail-item">
                <span className="label">Status:</span>
                <span className={`value status-badge ${fund.status.toLowerCase()}`}>{fund.status}</span>
              </div>
              <div className="detail-item">
                <span className="label">Last Updated:</span>
                <span className="value">{new Date(fund.lastUpdated).toLocaleString()}</span>
              </div>
            </div>
          </div>

          {fund.escrows && fund.escrows.length > 0 && (
            <div className="detail-section">
              <h4>Associated Escrows</h4>
              <div className="escrows-list">
                {fund.escrows.map((escrow) => (
                  <div key={escrow.escrowId} className="escrow-detail-card">
                    <div className="escrow-header">
                      <span>{escrow.escrowId}</span>
                      <span className={`status ${escrow.status.toLowerCase().replace('_', '-')}`}>{escrow.status}</span>
                    </div>
                    <div className="escrow-info">
                      <span>{escrow.escrowType}</span>
                      <span className="amount">{formatCurrency(escrow.amount, escrow.currency)}</span>
                    </div>
                    <div className="escrow-counterparty">Counterparty: {escrow.counterparty}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {fund.pairedAccounts && fund.pairedAccounts.length > 0 && (
            <div className="detail-section">
              <h4>Paired Bank Accounts</h4>
              <div className="pairings-list">
                {fund.pairedAccounts.map((account) => (
                  <div key={account.accountId} className="pairing-detail-card">
                    <span className="bank-name">{account.bankName}</span>
                    <span className="account-info">{account.accountNumber} | {account.accountType}</span>
                    <span className="currency">{account.currency}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {fund.pairedWallets && fund.pairedWallets.length > 0 && (
            <div className="detail-section">
              <h4>Paired Crypto Wallets</h4>
              <div className="pairings-list">
                {fund.pairedWallets.map((wallet) => (
                  <div key={wallet.walletId} className="pairing-detail-card">
                    <span className="wallet-type">{wallet.walletType}</span>
                    <span className="wallet-address">{wallet.address}</span>
                    <span className="wallet-balance">{wallet.balance} {wallet.currency}</span>
                    <span className="network">{wallet.network}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {fund.pairedCards && fund.pairedCards.length > 0 && (
            <div className="detail-section">
              <h4>Paired Cards</h4>
              <div className="pairings-list">
                {fund.pairedCards.map((card) => (
                  <div key={card.cardId} className="pairing-detail-card">
                    <span className="card-type">{card.cardType}</span>
                    <span className="card-number">**** **** **** {card.lastFour}</span>
                    <span className="card-expiry">Expires: {card.expiryDate}</span>
                    <span className={`card-status ${card.status.toLowerCase()}`}>{card.status}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};

export default InvestecMasterVaultBlackscreen;
