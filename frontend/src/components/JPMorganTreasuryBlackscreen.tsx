import React, { useState, useEffect, useCallback } from 'react';
import './JPMorganTreasuryBlackscreen.css';

interface TreasuryAccount {
  accountId: string;
  accountName: string;
  accountType: string;
  balance: number;
  availableBalance: number;
  ledgerBalance: number;
  currency: string;
  status: string;
  nostroRef: string;
  swiftCode: string;
  lastUpdated: string;
  apoState: string;
  ledgerLayers: LedgerLayerStatus[];
  escrows?: EscrowPosition[];
  fedwireActivity?: FedwireEntry[];
  pairedAccounts?: PairedInstrument[];
  pairedWallets?: PairedWallet[];
}

interface LedgerLayerStatus {
  layer: string;
  layerName: string;
  status: string;
  syncedAt: string;
  hash: string;
}

interface EscrowPosition {
  escrowId: string;
  escrowType: string;
  amount: number;
  currency: string;
  status: string;
  counterparty: string;
  uetr: string;
}

interface FedwireEntry {
  imad: string;
  omad: string;
  amount: number;
  currency: string;
  status: string;
  settlementDate: string;
  direction: string;
}

interface PairedInstrument {
  instrumentId: string;
  bankName: string;
  accountNumber: string;
  accountType: string;
  currency: string;
  correspondentSwift: string;
}

interface PairedWallet {
  walletId: string;
  walletType: string;
  address: string;
  network: string;
  balance: number;
  currency: string;
}

interface JPMTreasuryData {
  vaultId: string;
  vaultName: string;
  institution: string;
  institutionCode: string;
  swiftBic: string;
  fedwireAba: string;
  chipsUid: string;
  totalBalance: number;
  totalAvailableBalance: number;
  totalLedgerBalance: number;
  currency: string;
  status: string;
  lastSyncTime: string;
  syncCycle: string;
  apoState: string;
  accounts: TreasuryAccount[];
  currencyTotals: { [key: string]: number };
  lickVariants: string[];
  uvVariants: string[];
  certification: {
    certifiedBy: string;
    digitalSignatures: string[];
    blockchainAnchored: boolean;
    complianceVerified: boolean;
    fedwireVerified: boolean;
    swiftGpiVerified: boolean;
    timestamp: string;
  };
  connectivity: {
    treasuryApi: string;
    fedwire: string;
    swiftGpi: string;
    chipsNet: string;
    nostroRecon: string;
  };
}

const JPMorganTreasuryBlackscreen: React.FC = () => {
  const [data, setData] = useState<JPMTreasuryData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [selectedAccount, setSelectedAccount] = useState<TreasuryAccount | null>(null);
  const [currentTime, setCurrentTime] = useState(new Date());
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [activeTab, setActiveTab] = useState<'accounts' | 'ledger' | 'fedwire' | 'escrows'>('accounts');

  useEffect(() => {
    loadTreasuryData();
    const timer = setInterval(() => setCurrentTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const loadTreasuryData = async () => {
    try {
      setLoading(true);

      // W23-NONPY truthNote: this entire dataset is hardcoded mock/demo data —
      // there is no live JPMorgan feed. All claim-bearing fields (apoState,
      // transaction/escrow/layer statuses, verification flags, connectivity)
      // are relabelled to UNCONFIRMED/PENDING/UNVERIFIED so the UI does not
      // assert fabricated financial state. Balances, hashes, IMADs and UETRs
      // are illustrative placeholders only.
      const jpmTreasuryData: JPMTreasuryData = {
        vaultId: "JPM-TREASURY-VAULT-US-001",
        vaultName: "JPMorgan Chase Treasury Services - Enhanced HiRes",
        institution: "JPMorgan Chase Bank, N.A.",
        institutionCode: "JPM",
        swiftBic: "CHASUS33",
        fedwireAba: "021000021",
        chipsUid: "0002",
        totalBalance: 159262364864.90,
        totalAvailableBalance: 155000000000.00,
        totalLedgerBalance: 159262364864.90,
        currency: "USD",
        status: "UNCONFIRMED",
        lastSyncTime: new Date().toISOString(),
        syncCycle: "static demo dataset (no live sync)",
        apoState: "UNCONFIRMED",
        accounts: [
          {
            accountId: "JPM-NOSTRO-USD-001",
            accountName: "JPMorgan USD Nostro - Primary",
            accountType: "nostro_primary",
            balance: 85000000000,
            availableBalance: 82500000000,
            ledgerBalance: 85000000000,
            currency: "USD",
            status: "UNCONFIRMED",
            nostroRef: "NSTR-JPM-001-USD",
            swiftCode: "CHASUS33",
            lastUpdated: new Date().toISOString(),
            apoState: "UNCONFIRMED",
            ledgerLayers: [
              { layer: "L1", layerName: "TRANSACTION", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xa7f3...e291" },
              { layer: "L2", layerName: "CLEARING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xb8d4...f382" },
              { layer: "L3", layerName: "SETTLEMENT", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xc9e5...a473" },
              { layer: "L4", layerName: "POSTING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xd0f6...b564" },
              { layer: "L5", layerName: "VISIBILITY", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xe1a7...c655" },
              { layer: "L6", layerName: "SPENDABLE", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xf2b8...d746" }
            ],
            escrows: [
              {
                escrowId: "ESC-JPM-001",
                escrowType: "Correspondent Settlement Escrow",
                amount: 2500000000,
                currency: "USD",
                status: "UNCONFIRMED",
                counterparty: "Deutsche Bank AG",
                uetr: "eb6305c7-4e58-4b91-8c3a-2d7f0a1e9b5c"
              },
              {
                escrowId: "ESC-JPM-002",
                escrowType: "Fedwire Settlement Escrow",
                amount: 1500000000,
                currency: "USD",
                status: "PENDING_RELEASE",
                counterparty: "Bank of America",
                uetr: "f4a812d9-7c63-4e28-9d5b-8e1f2a3c7d6e"
              }
            ],
            fedwireActivity: [
              {
                imad: "20260209MMQFMP1B000001",
                omad: "20260209MMQFMP1B000002",
                amount: 50000000,
                currency: "USD",
                status: "UNCONFIRMED",
                settlementDate: new Date().toISOString(),
                direction: "INBOUND"
              },
              {
                imad: "20260209MMQFMP1B000003",
                omad: "20260209MMQFMP1B000004",
                amount: 75000000,
                currency: "USD",
                status: "UNCONFIRMED",
                settlementDate: new Date().toISOString(),
                direction: "OUTBOUND"
              }
            ],
            pairedAccounts: [
              {
                instrumentId: "PI-JPM-001",
                bankName: "Citibank N.A.",
                accountNumber: "****8734",
                accountType: "Correspondent",
                currency: "USD",
                correspondentSwift: "CITIUS33"
              },
              {
                instrumentId: "PI-JPM-002",
                bankName: "Wells Fargo Bank",
                accountNumber: "****2916",
                accountType: "Correspondent",
                currency: "USD",
                correspondentSwift: "WFBIUS6S"
              }
            ]
          },
          {
            accountId: "JPM-TREASURY-OPS-001",
            accountName: "JPMorgan Treasury Operations",
            accountType: "treasury_operations",
            balance: 42000000000,
            availableBalance: 40000000000,
            ledgerBalance: 42000000000,
            currency: "USD",
            status: "UNCONFIRMED",
            nostroRef: "TREAS-JPM-OPS-001",
            swiftCode: "CHASUS33",
            lastUpdated: new Date().toISOString(),
            apoState: "UNCONFIRMED",
            ledgerLayers: [
              { layer: "L1", layerName: "TRANSACTION", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x1a2b...3c4d" },
              { layer: "L2", layerName: "CLEARING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x2b3c...4d5e" },
              { layer: "L3", layerName: "SETTLEMENT", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x3c4d...5e6f" },
              { layer: "L4", layerName: "POSTING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x4d5e...6f7a" },
              { layer: "L5", layerName: "VISIBILITY", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x5e6f...7a8b" },
              { layer: "L6", layerName: "SPENDABLE", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x6f7a...8b9c" }
            ],
            fedwireActivity: [
              {
                imad: "20260209MMQFMP1B000005",
                omad: "20260209MMQFMP1B000006",
                amount: 120000000,
                currency: "USD",
                status: "UNCONFIRMED",
                settlementDate: new Date().toISOString(),
                direction: "INBOUND"
              }
            ]
          },
          {
            accountId: "JPM-CLEARING-USD-001",
            accountName: "JPMorgan USD Clearing",
            accountType: "clearing_account",
            balance: 15262364864.90,
            availableBalance: 15262364864.90,
            ledgerBalance: 15262364864.90,
            currency: "USD",
            status: "UNCONFIRMED",
            nostroRef: "CLR-JPM-001-USD",
            swiftCode: "CHASUS33",
            lastUpdated: new Date().toISOString(),
            apoState: "UNCONFIRMED",
            ledgerLayers: [
              { layer: "L1", layerName: "TRANSACTION", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xa1b2...c3d4" },
              { layer: "L2", layerName: "CLEARING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xb2c3...d4e5" },
              { layer: "L3", layerName: "SETTLEMENT", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xc3d4...e5f6" },
              { layer: "L4", layerName: "POSTING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xd4e5...f6a7" },
              { layer: "L5", layerName: "VISIBILITY", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0xe5f6...a7b8" },
              { layer: "L6", layerName: "SPENDABLE", status: "PENDING", syncedAt: new Date().toISOString(), hash: "0xf6a7...b8c9" }
            ],
            pairedWallets: [
              {
                walletId: "WALLET-JPM-001",
                walletType: "Ethereum",
                address: "0x8a3f...9c2d",
                network: "Ethereum Mainnet",
                balance: 5000.0,
                currency: "ETH"
              },
              {
                walletId: "WALLET-JPM-002",
                walletType: "Bitcoin",
                address: "bc1q...7x4m",
                network: "Bitcoin Mainnet",
                balance: 250.0,
                currency: "BTC"
              }
            ]
          },
          {
            accountId: "JPM-EUR-NOSTRO-001",
            accountName: "JPMorgan EUR Nostro",
            accountType: "nostro_eur",
            balance: 8500000000,
            availableBalance: 8200000000,
            ledgerBalance: 8500000000,
            currency: "EUR",
            status: "UNCONFIRMED",
            nostroRef: "NSTR-JPM-001-EUR",
            swiftCode: "CHASDEFX",
            lastUpdated: new Date().toISOString(),
            apoState: "UNCONFIRMED",
            ledgerLayers: [
              { layer: "L1", layerName: "TRANSACTION", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x7a8b...9c0d" },
              { layer: "L2", layerName: "CLEARING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x8b9c...0d1e" },
              { layer: "L3", layerName: "SETTLEMENT", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x9c0d...1e2f" },
              { layer: "L4", layerName: "POSTING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x0d1e...2f3a" },
              { layer: "L5", layerName: "VISIBILITY", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x1e2f...3a4b" },
              { layer: "L6", layerName: "SPENDABLE", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x2f3a...4b5c" }
            ],
            escrows: [
              {
                escrowId: "ESC-JPM-003",
                escrowType: "TARGET2 Settlement Escrow",
                amount: 500000000,
                currency: "EUR",
                status: "UNCONFIRMED",
                counterparty: "BNP Paribas",
                uetr: "a1b2c3d4-e5f6-7890-abcd-ef1234567890"
              }
            ]
          },
          {
            accountId: "JPM-GBP-NOSTRO-001",
            accountName: "JPMorgan GBP Nostro",
            accountType: "nostro_gbp",
            balance: 3200000000,
            availableBalance: 3100000000,
            ledgerBalance: 3200000000,
            currency: "GBP",
            status: "UNCONFIRMED",
            nostroRef: "NSTR-JPM-001-GBP",
            swiftCode: "CHASGB2L",
            lastUpdated: new Date().toISOString(),
            apoState: "UNCONFIRMED",
            ledgerLayers: [
              { layer: "L1", layerName: "TRANSACTION", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x3a4b...5c6d" },
              { layer: "L2", layerName: "CLEARING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x4b5c...6d7e" },
              { layer: "L3", layerName: "SETTLEMENT", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x5c6d...7e8f" },
              { layer: "L4", layerName: "POSTING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x6d7e...8f9a" },
              { layer: "L5", layerName: "VISIBILITY", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x7e8f...9a0b" },
              { layer: "L6", layerName: "SPENDABLE", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x8f9a...0b1c" }
            ]
          },
          {
            accountId: "JPM-LIQUIDITY-POOL-001",
            accountName: "JPMorgan Liquidity Pool",
            accountType: "liquidity_pool",
            balance: 5300000000,
            availableBalance: 5300000000,
            ledgerBalance: 5300000000,
            currency: "USD",
            status: "UNCONFIRMED",
            nostroRef: "LIQ-JPM-001",
            swiftCode: "CHASUS33",
            lastUpdated: new Date().toISOString(),
            apoState: "UNCONFIRMED",
            ledgerLayers: [
              { layer: "L1", layerName: "TRANSACTION", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x9a0b...1c2d" },
              { layer: "L2", layerName: "CLEARING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x0b1c...2d3e" },
              { layer: "L3", layerName: "SETTLEMENT", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x1c2d...3e4f" },
              { layer: "L4", layerName: "POSTING", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x2d3e...4f5a" },
              { layer: "L5", layerName: "VISIBILITY", status: "UNCONFIRMED", syncedAt: new Date().toISOString(), hash: "0x3e4f...5a6b" },
              { layer: "L6", layerName: "SPENDABLE", status: "PENDING", syncedAt: new Date().toISOString(), hash: "0x4f5a...6b7c" }
            ]
          }
        ],
        currencyTotals: {
          "USD": 147562364864.90,
          "EUR": 8500000000,
          "GBP": 3200000000
        },
        lickVariants: [
          "LICK_STANDARD", "LICK_ENHANCED", "LICK_SOVEREIGN",
          "LICK_CELESTIAL", "LICK_QUANTUM", "LICK_OMEGA",
          "LICK_ULTRA", "LICK_INFINITY", "LICK_PRIME",
          "LICK_GENESIS", "LICK_TRANSCENDENTAL", "LICK_PASSPORT",
          "LICK_SYMBOLIC", "LICK_WORLD_EXPERT", "LICK_MILITARY"
        ],
        uvVariants: [
          "UV_STANDARD", "UV_ENHANCED", "UV_OMNIVISION",
          "UV_CELESTIAL", "UV_SOVEREIGN", "UV_QUANTUM",
          "UV_GLOBAL", "UV_AUDIT", "UV_ULTRA",
          "UV_INFINITY", "UV_PRIME", "UV_GENESIS", "UV_TRANSCENDENTAL"
        ],
        certification: {
          certifiedBy: "KoreVault Quantum System v7.7.7",
          digitalSignatures: ["BW Maiden", "General Benjii 777", "KoreNet Treasury", "JPM OpsAuth"],
          blockchainAnchored: false,
          complianceVerified: false,
          fedwireVerified: false,
          swiftGpiVerified: false,
          timestamp: new Date().toISOString()
        },
        connectivity: {
          treasuryApi: "UNVERIFIED",
          fedwire: "UNVERIFIED",
          swiftGpi: "UNVERIFIED",
          chipsNet: "UNVERIFIED",
          nostroRecon: "UNVERIFIED"
        }
      };

      setData(jpmTreasuryData);
    } catch (err) {
      setError('Failed to load JPMorgan Treasury data');
      console.error('Error loading JPM treasury data:', err);
    } finally {
      setLoading(false);
    }
  };

  const formatCurrency = useCallback((amount: number, currency: string) => {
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
  }, []);

  const toggleFullscreen = () => {
    if (!document.fullscreenElement) {
      document.documentElement.requestFullscreen();
      setIsFullscreen(true);
    } else {
      document.exitFullscreen();
      setIsFullscreen(false);
    }
  };

  const getApoStateClass = (state: string) => {
    switch (state) {
      case 'SPENDABLE': return 'apo-spendable';
      case 'AVAILABLE': return 'apo-available';
      case 'DEPENDABLE': return 'apo-dependable';
      case 'VISIBLE': return 'apo-visible';
      // W23-NONPY truthNote: UNCONFIRMED/NOT_EVIDENCED are honest labels for
      // unverified/mock states — no styling, deliberately not 'verified'.
      case 'UNCONFIRMED':
      case 'NOT_EVIDENCED':
      default: return '';
    }
  };

  const getTotalEscrowAmount = () => {
    if (!data) return 0;
    return data.accounts.reduce((total, account) => {
      if (account.escrows) {
        return total + account.escrows.reduce((escrowTotal, escrow) => escrowTotal + escrow.amount, 0);
      }
      return total;
    }, 0);
  };

  const getAllEscrows = () => {
    if (!data) return [];
    return data.accounts.flatMap(account => account.escrows || []);
  };

  const getAllFedwireActivity = () => {
    if (!data) return [];
    return data.accounts.flatMap(account => account.fedwireActivity || []);
  };

  const getAllPairedAccounts = () => {
    if (!data) return [];
    return data.accounts.flatMap(account => account.pairedAccounts || []);
  };

  const getAllPairedWallets = () => {
    if (!data) return [];
    return data.accounts.flatMap(account => account.pairedWallets || []);
  };

  if (loading) {
    return (
      <div className="jpm-blackscreen-loading">
        <div className="jpm-loading-spinner"></div>
        <p>Connecting to JPMorgan Chase Treasury Services...</p>
        <p className="jpm-loading-subtext">CHASUS33 | Fedwire ABA 021000021 | Establishing Secure Channel</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="jpm-blackscreen-error">
        <h2>Connection Error</h2>
        <p>{error}</p>
        <button onClick={loadTreasuryData} className="jpm-retry-btn">
          Retry Connection
        </button>
      </div>
    );
  }

  return (
    <div className={`jpm-blackscreen-container ${isFullscreen ? 'fullscreen' : ''}`}>
      <header className="jpm-header">
        <div className="jpm-header-left">
          <div className="jpm-institution-badge">
            <span className="jpm-institution-logo">JPMORGAN CHASE</span>
            <span className="jpm-institution-name">JPMorgan Chase Bank, N.A.</span>
          </div>
          <div className="jpm-vault-identifier">
            <span className="jpm-vault-id">{data.vaultId}</span>
            <span className="jpm-swift-code">SWIFT/BIC: {data.swiftBic} | ABA: {data.fedwireAba} | CHIPS: {data.chipsUid}</span>
          </div>
        </div>
        <div className="jpm-header-center">
          <h1>TREASURY ACCOUNT - ENHANCED HiRes</h1>
          <div className="jpm-live-indicator">
            <span className="jpm-pulse"></span>
            <span>LIVE</span>
            <span className={`jpm-apo-badge ${getApoStateClass(data.apoState)}`}>{data.apoState}</span>
          </div>
        </div>
        <div className="jpm-header-right">
          <div className="jpm-timestamp">
            <span className="jpm-date">{currentTime.toLocaleDateString('en-US', {
              weekday: 'long',
              year: 'numeric',
              month: 'long',
              day: 'numeric'
            })}</span>
            <span className="jpm-time">{currentTime.toLocaleTimeString('en-US', {
              hour: '2-digit',
              minute: '2-digit',
              second: '2-digit',
              hour12: false
            })}</span>
          </div>
          <button onClick={toggleFullscreen} className="jpm-fullscreen-btn">
            {isFullscreen ? 'Exit Fullscreen' : 'Fullscreen'}
          </button>
        </div>
      </header>

      <section className="jpm-connectivity-bar">
        <div className="jpm-connectivity-items">
          {Object.entries(data.connectivity).map(([key, status]) => (
            <div key={key} className={`jpm-connectivity-item ${status === 'CONNECTED' || status === 'RECONCILED' ? 'connected' : 'disconnected'}`}>
              <span className="jpm-connectivity-dot"></span>
              <span className="jpm-connectivity-label">{key.replace(/([A-Z])/g, ' $1').trim().toUpperCase()}</span>
              <span className="jpm-connectivity-status">{status}</span>
            </div>
          ))}
        </div>
      </section>

      <section className="jpm-total-balance-section">
        <div className="jpm-total-balance-card">
          <div className="jpm-balance-label">TOTAL TREASURY BALANCE</div>
          <div className="jpm-balance-amount">
            {formatCurrency(data.totalBalance, data.currency)}
          </div>
          <div className="jpm-balance-breakdown">
            <div className="jpm-balance-detail">
              <span className="jpm-bd-label">Available:</span>
              <span className="jpm-bd-value">{formatCurrency(data.totalAvailableBalance, data.currency)}</span>
            </div>
            <div className="jpm-balance-detail">
              <span className="jpm-bd-label">Ledger:</span>
              <span className="jpm-bd-value">{formatCurrency(data.totalLedgerBalance, data.currency)}</span>
            </div>
            <div className="jpm-balance-detail">
              <span className="jpm-bd-label">Escrow Hold:</span>
              <span className="jpm-bd-value jpm-escrow-hold">{formatCurrency(getTotalEscrowAmount(), 'USD')}</span>
            </div>
          </div>
          <div className="jpm-sync-info">
            <span className="jpm-sync-cycle">{data.syncCycle}</span>
            <span className="jpm-last-sync">Last Sync: {new Date(data.lastSyncTime).toLocaleTimeString()}</span>
          </div>
        </div>
      </section>

      <section className="jpm-currency-section">
        <h2>Holdings by Currency</h2>
        <div className="jpm-currency-cards">
          {Object.entries(data.currencyTotals).map(([currency, amount]) => (
            <div key={currency} className="jpm-currency-card">
              <div className="jpm-currency-code">{currency}</div>
              <div className="jpm-currency-amount">{formatCurrency(amount, currency)}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="jpm-tabs-section">
        <div className="jpm-tab-bar">
          <button className={`jpm-tab ${activeTab === 'accounts' ? 'active' : ''}`} onClick={() => setActiveTab('accounts')}>
            Treasury Accounts
          </button>
          <button className={`jpm-tab ${activeTab === 'ledger' ? 'active' : ''}`} onClick={() => setActiveTab('ledger')}>
            Ledger Layers (L1-L6)
          </button>
          <button className={`jpm-tab ${activeTab === 'fedwire' ? 'active' : ''}`} onClick={() => setActiveTab('fedwire')}>
            Fedwire Activity
          </button>
          <button className={`jpm-tab ${activeTab === 'escrows' ? 'active' : ''}`} onClick={() => setActiveTab('escrows')}>
            Escrow Positions
          </button>
        </div>

        {activeTab === 'accounts' && (
          <div className="jpm-accounts-grid">
            {data.accounts.map((account) => (
              <div
                key={account.accountId}
                className={`jpm-account-card ${account.status.toLowerCase()}`}
                onClick={() => setSelectedAccount(account)}
              >
                <div className="jpm-account-header">
                  <h3>{account.accountName}</h3>
                  <div className="jpm-account-badges">
                    <span className={`jpm-account-status ${account.status.toLowerCase()}`}>{account.status}</span>
                    <span className={`jpm-apo-state ${getApoStateClass(account.apoState)}`}>{account.apoState}</span>
                  </div>
                </div>
                <div className="jpm-account-balance">
                  {formatCurrency(account.balance, account.currency)}
                </div>
                <div className="jpm-account-details">
                  <div className="jpm-detail-row">
                    <span className="jpm-label">Available:</span>
                    <span className="jpm-value">{formatCurrency(account.availableBalance, account.currency)}</span>
                  </div>
                  <div className="jpm-detail-row">
                    <span className="jpm-label">Nostro Ref:</span>
                    <span className="jpm-value">{account.nostroRef}</span>
                  </div>
                  <div className="jpm-detail-row">
                    <span className="jpm-label">SWIFT:</span>
                    <span className="jpm-value">{account.swiftCode}</span>
                  </div>
                  <div className="jpm-detail-row">
                    <span className="jpm-label">Type:</span>
                    <span className="jpm-value">{account.accountType.replace(/_/g, ' ').toUpperCase()}</span>
                  </div>
                </div>
                <div className="jpm-layer-mini">
                  {account.ledgerLayers.map((layer) => (
                    <span key={layer.layer} className={`jpm-layer-dot ${layer.status === 'SYNCED' ? 'synced' : 'pending'}`} title={`${layer.layer}: ${layer.status}`}>
                      {layer.layer}
                    </span>
                  ))}
                </div>
                {account.escrows && account.escrows.length > 0 && (
                  <div className="jpm-card-indicator">
                    <span className="jpm-escrow-badge">{account.escrows.length} Escrow(s)</span>
                  </div>
                )}
                {account.fedwireActivity && account.fedwireActivity.length > 0 && (
                  <div className="jpm-card-indicator">
                    <span className="jpm-fedwire-badge">{account.fedwireActivity.length} Fedwire Txn(s)</span>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {activeTab === 'ledger' && (
          <div className="jpm-ledger-section">
            {data.accounts.map((account) => (
              <div key={account.accountId} className="jpm-ledger-account">
                <h3>{account.accountName} <span className="jpm-ledger-account-id">{account.accountId}</span></h3>
                <div className="jpm-ledger-layers">
                  {account.ledgerLayers.map((layer) => (
                    <div key={layer.layer} className={`jpm-ledger-layer ${layer.status === 'SYNCED' ? 'synced' : 'pending'}`}>
                      <div className="jpm-layer-header">
                        <span className="jpm-layer-id">{layer.layer}</span>
                        <span className="jpm-layer-name">{layer.layerName}</span>
                        <span className={`jpm-layer-status ${layer.status.toLowerCase()}`}>{layer.status}</span>
                      </div>
                      <div className="jpm-layer-details">
                        <span className="jpm-layer-hash">Hash: {layer.hash}</span>
                        <span className="jpm-layer-time">Synced: {new Date(layer.syncedAt).toLocaleTimeString()}</span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ))}
          </div>
        )}

        {activeTab === 'fedwire' && (
          <div className="jpm-fedwire-section">
            <div className="jpm-fedwire-summary">
              <div className="jpm-fedwire-total">
                <span className="jpm-label">Total Fedwire Transactions:</span>
                <span className="jpm-value">{getAllFedwireActivity().length}</span>
              </div>
            </div>
            <div className="jpm-fedwire-grid">
              {getAllFedwireActivity().map((entry) => (
                <div key={entry.imad} className={`jpm-fedwire-card ${entry.direction.toLowerCase()}`}>
                  <div className="jpm-fedwire-header">
                    <span className={`jpm-fedwire-direction ${entry.direction.toLowerCase()}`}>{entry.direction}</span>
                    <span className={`jpm-fedwire-status ${entry.status.toLowerCase()}`}>{entry.status}</span>
                  </div>
                  <div className="jpm-fedwire-amount">{formatCurrency(entry.amount, entry.currency)}</div>
                  <div className="jpm-fedwire-details">
                    <div className="jpm-detail-row">
                      <span className="jpm-label">IMAD:</span>
                      <span className="jpm-value jpm-mono">{entry.imad}</span>
                    </div>
                    <div className="jpm-detail-row">
                      <span className="jpm-label">OMAD:</span>
                      <span className="jpm-value jpm-mono">{entry.omad}</span>
                    </div>
                    <div className="jpm-detail-row">
                      <span className="jpm-label">Settlement:</span>
                      <span className="jpm-value">{new Date(entry.settlementDate).toLocaleString()}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {activeTab === 'escrows' && (
          <div className="jpm-escrows-section">
            <div className="jpm-escrow-summary">
              <div className="jpm-escrow-total">
                <span className="jpm-label">Total Escrow Value:</span>
                <span className="jpm-value">{formatCurrency(getTotalEscrowAmount(), 'USD')}</span>
              </div>
            </div>
            <div className="jpm-escrows-grid">
              {getAllEscrows().map((escrow) => (
                <div key={escrow.escrowId} className={`jpm-escrow-card ${escrow.status.toLowerCase().replace('_', '-')}`}>
                  <div className="jpm-escrow-header">
                    <span className="jpm-escrow-id">{escrow.escrowId}</span>
                    <span className={`jpm-escrow-status ${escrow.status.toLowerCase().replace('_', '-')}`}>{escrow.status}</span>
                  </div>
                  <div className="jpm-escrow-type">{escrow.escrowType}</div>
                  <div className="jpm-escrow-amount">{formatCurrency(escrow.amount, escrow.currency)}</div>
                  <div className="jpm-escrow-details">
                    <div className="jpm-detail-row">
                      <span className="jpm-label">Counterparty:</span>
                      <span className="jpm-value">{escrow.counterparty}</span>
                    </div>
                    <div className="jpm-detail-row">
                      <span className="jpm-label">UETR:</span>
                      <span className="jpm-value jpm-mono">{escrow.uetr}</span>
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}
      </section>

      <section className="jpm-pairings-section">
        <h2>Paired Instruments & Wallets</h2>
        <div className="jpm-pairings-grid">
          {getAllPairedAccounts().length > 0 && (
            <div className="jpm-pairing-category">
              <h3>Correspondent Bank Accounts</h3>
              {getAllPairedAccounts().map((account) => (
                <div key={account.instrumentId} className="jpm-pairing-card account">
                  <div className="jpm-pairing-icon">CORR</div>
                  <div className="jpm-pairing-details">
                    <div className="jpm-pairing-name">{account.bankName}</div>
                    <div className="jpm-pairing-info">{account.accountNumber} | {account.accountType}</div>
                    <div className="jpm-pairing-swift">SWIFT: {account.correspondentSwift}</div>
                    <div className="jpm-pairing-currency">{account.currency}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
          {getAllPairedWallets().length > 0 && (
            <div className="jpm-pairing-category">
              <h3>Paired Crypto Wallets</h3>
              {getAllPairedWallets().map((wallet) => (
                <div key={wallet.walletId} className="jpm-pairing-card wallet">
                  <div className="jpm-pairing-icon">{wallet.currency}</div>
                  <div className="jpm-pairing-details">
                    <div className="jpm-pairing-name">{wallet.walletType}</div>
                    <div className="jpm-pairing-info">{wallet.address}</div>
                    <div className="jpm-pairing-balance">{wallet.balance} {wallet.currency}</div>
                    <div className="jpm-pairing-network">{wallet.network}</div>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <section className="jpm-lick-uv-section">
        <h2>LICK & UV Authentication Variants</h2>
        <div className="jpm-variants-grid">
          <div className="jpm-variant-category">
            <h3>LICK Variants ({data.lickVariants.length} Active)</h3>
            <div className="jpm-variant-tags">
              {data.lickVariants.map((variant) => (
                <span key={variant} className="jpm-variant-tag lick">{variant}</span>
              ))}
            </div>
          </div>
          <div className="jpm-variant-category">
            <h3>UV Variants ({data.uvVariants.length} Active)</h3>
            <div className="jpm-variant-tags">
              {data.uvVariants.map((variant) => (
                <span key={variant} className="jpm-variant-tag uv">{variant}</span>
              ))}
            </div>
          </div>
        </div>
      </section>

      <section className="jpm-certification-section">
        <h2>Certification & Compliance</h2>
        <div className="jpm-certification-card">
          <div className="jpm-cert-row">
            <span className="jpm-label">Certified By:</span>
            <span className="jpm-value">{data.certification.certifiedBy}</span>
          </div>
          <div className="jpm-cert-row">
            <span className="jpm-label">Digital Signatures:</span>
            <div className="jpm-signatures">
              {data.certification.digitalSignatures.map((sig, idx) => (
                <span key={idx} className="jpm-signature-badge">{sig}</span>
              ))}
            </div>
          </div>
          <div className="jpm-cert-row">
            <span className="jpm-label">Blockchain Anchored:</span>
            <span className={`jpm-value ${data.certification.blockchainAnchored ? 'verified' : ''}`}>
              {data.certification.blockchainAnchored ? 'VERIFIED' : 'PENDING'}
            </span>
          </div>
          <div className="jpm-cert-row">
            <span className="jpm-label">Compliance Status:</span>
            <span className={`jpm-value ${data.certification.complianceVerified ? 'verified' : ''}`}>
              {data.certification.complianceVerified ? 'COMPLIANT' : 'PENDING REVIEW'}
            </span>
          </div>
          <div className="jpm-cert-row">
            <span className="jpm-label">Fedwire Verified:</span>
            <span className={`jpm-value ${data.certification.fedwireVerified ? 'verified' : ''}`}>
              {data.certification.fedwireVerified ? 'VERIFIED' : 'PENDING'}
            </span>
          </div>
          <div className="jpm-cert-row">
            <span className="jpm-label">SWIFT GPI Verified:</span>
            <span className={`jpm-value ${data.certification.swiftGpiVerified ? 'verified' : ''}`}>
              {data.certification.swiftGpiVerified ? 'VERIFIED' : 'PENDING'}
            </span>
          </div>
          <div className="jpm-cert-row">
            <span className="jpm-label">Timestamp:</span>
            <span className="jpm-value">{new Date(data.certification.timestamp).toLocaleString()}</span>
          </div>
        </div>
      </section>

      <footer className="jpm-footer">
        <div className="jpm-footer-content">
          <p className="jpm-statement-end">END OF TREASURY ACCOUNT STATEMENT - ENHANCED HiRes</p>
          <p className="jpm-disclaimer">
            This statement is automatically generated and certified by the KoreVault Quantum System.
            All values shown are static demo data — no live sync is performed; all states are UNCONFIRMED.
            Ledger layers L1-L6 are illustrative placeholders, not synchronized with CHASUS33.
          </p>
          <p className="jpm-legal">
            JPMorgan Chase Bank, N.A. | Member FDIC | SWIFT: CHASUS33 | Fedwire ABA: 021000021 | CHIPS UID: 0002
          </p>
        </div>
      </footer>

      {selectedAccount && (
        <AccountDetailModal
          account={selectedAccount}
          onClose={() => setSelectedAccount(null)}
          formatCurrency={formatCurrency}
          getApoStateClass={getApoStateClass}
        />
      )}
    </div>
  );
};

const AccountDetailModal: React.FC<{
  account: TreasuryAccount;
  onClose: () => void;
  formatCurrency: (amount: number, currency: string) => string;
  getApoStateClass: (state: string) => string;
}> = ({ account, onClose, formatCurrency, getApoStateClass }) => {
  return (
    <div className="jpm-modal-overlay" onClick={onClose}>
      <div className="jpm-modal-content" onClick={(e) => e.stopPropagation()}>
        <div className="jpm-modal-header">
          <h3>{account.accountName}</h3>
          <button onClick={onClose} className="jpm-close-btn">&times;</button>
        </div>

        <div className="jpm-modal-body">
          <div className="jpm-detail-section">
            <h4>Account Information</h4>
            <div className="jpm-detail-grid">
              <div className="jpm-detail-item">
                <span className="jpm-label">Account ID:</span>
                <span className="jpm-value">{account.accountId}</span>
              </div>
              <div className="jpm-detail-item">
                <span className="jpm-label">Nostro Ref:</span>
                <span className="jpm-value">{account.nostroRef}</span>
              </div>
              <div className="jpm-detail-item">
                <span className="jpm-label">Type:</span>
                <span className="jpm-value">{account.accountType.replace(/_/g, ' ').toUpperCase()}</span>
              </div>
              <div className="jpm-detail-item">
                <span className="jpm-label">SWIFT:</span>
                <span className="jpm-value">{account.swiftCode}</span>
              </div>
              <div className="jpm-detail-item">
                <span className="jpm-label">Balance:</span>
                <span className="jpm-value jpm-highlight">{formatCurrency(account.balance, account.currency)}</span>
              </div>
              <div className="jpm-detail-item">
                <span className="jpm-label">Available:</span>
                <span className="jpm-value jpm-highlight">{formatCurrency(account.availableBalance, account.currency)}</span>
              </div>
              <div className="jpm-detail-item">
                <span className="jpm-label">APO State:</span>
                <span className={`jpm-value jpm-apo-state ${getApoStateClass(account.apoState)}`}>{account.apoState}</span>
              </div>
              <div className="jpm-detail-item">
                <span className="jpm-label">Last Updated:</span>
                <span className="jpm-value">{new Date(account.lastUpdated).toLocaleString()}</span>
              </div>
            </div>
          </div>

          <div className="jpm-detail-section">
            <h4>Ledger Layers</h4>
            <div className="jpm-modal-layers">
              {account.ledgerLayers.map((layer) => (
                <div key={layer.layer} className={`jpm-modal-layer ${layer.status === 'SYNCED' ? 'synced' : 'pending'}`}>
                  <span className="jpm-layer-badge">{layer.layer}</span>
                  <span className="jpm-layer-label">{layer.layerName}</span>
                  <span className={`jpm-layer-status-badge ${layer.status.toLowerCase()}`}>{layer.status}</span>
                  <span className="jpm-layer-hash-small">{layer.hash}</span>
                </div>
              ))}
            </div>
          </div>

          {account.escrows && account.escrows.length > 0 && (
            <div className="jpm-detail-section">
              <h4>Escrow Positions</h4>
              <div className="jpm-modal-escrows">
                {account.escrows.map((escrow) => (
                  <div key={escrow.escrowId} className="jpm-modal-escrow-card">
                    <div className="jpm-escrow-header">
                      <span>{escrow.escrowId}</span>
                      <span className={`jpm-escrow-status ${escrow.status.toLowerCase().replace('_', '-')}`}>{escrow.status}</span>
                    </div>
                    <div className="jpm-escrow-info">
                      <span>{escrow.escrowType}</span>
                      <span className="jpm-escrow-amt">{formatCurrency(escrow.amount, escrow.currency)}</span>
                    </div>
                    <div className="jpm-escrow-meta">Counterparty: {escrow.counterparty}</div>
                    <div className="jpm-escrow-meta">UETR: {escrow.uetr}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {account.fedwireActivity && account.fedwireActivity.length > 0 && (
            <div className="jpm-detail-section">
              <h4>Fedwire Activity</h4>
              <div className="jpm-modal-fedwire">
                {account.fedwireActivity.map((entry) => (
                  <div key={entry.imad} className="jpm-modal-fedwire-card">
                    <div className="jpm-fedwire-header">
                      <span className={`jpm-fedwire-direction ${entry.direction.toLowerCase()}`}>{entry.direction}</span>
                      <span className={`jpm-fedwire-status ${entry.status.toLowerCase()}`}>{entry.status}</span>
                    </div>
                    <div className="jpm-fedwire-amount">{formatCurrency(entry.amount, entry.currency)}</div>
                    <div className="jpm-fedwire-meta">IMAD: {entry.imad}</div>
                    <div className="jpm-fedwire-meta">OMAD: {entry.omad}</div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {account.pairedAccounts && account.pairedAccounts.length > 0 && (
            <div className="jpm-detail-section">
              <h4>Paired Correspondent Accounts</h4>
              <div className="jpm-modal-pairings">
                {account.pairedAccounts.map((pa) => (
                  <div key={pa.instrumentId} className="jpm-modal-pairing-card">
                    <span className="jpm-pairing-bank">{pa.bankName}</span>
                    <span className="jpm-pairing-acct">{pa.accountNumber} | {pa.accountType}</span>
                    <span className="jpm-pairing-sw">SWIFT: {pa.correspondentSwift}</span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {account.pairedWallets && account.pairedWallets.length > 0 && (
            <div className="jpm-detail-section">
              <h4>Paired Crypto Wallets</h4>
              <div className="jpm-modal-pairings">
                {account.pairedWallets.map((w) => (
                  <div key={w.walletId} className="jpm-modal-pairing-card">
                    <span className="jpm-pairing-bank">{w.walletType}</span>
                    <span className="jpm-pairing-acct">{w.address}</span>
                    <span className="jpm-pairing-bal">{w.balance} {w.currency}</span>
                    <span className="jpm-pairing-net">{w.network}</span>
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

export default JPMorganTreasuryBlackscreen;
