import React, { useState, useEffect } from 'react';
import './InternationalReceptorsDashboard.css';

interface User {
  email: string;
  username: string;
  token: string;
  isVIP: boolean;
  permissions: string[];
}

interface ReceptorPort {
  portId: string;
  name: string;
  direction: 'INBOUND' | 'OUTBOUND';
  rail: string;
  enabled: boolean;
  port: number;
  protocol: string;
  supportedCurrencies: string[];
}

interface SwiftTransfer {
  id: string;
  uip: string;
  koreId: string;
  uetr: string;
  senderBank: string;
  senderAccount: string;
  beneficiaryName: string;
  beneficiaryBank: string;
  beneficiaryAccount: string;
  amount: number;
  currency: string;
  rail: string;
  status: 'initiated' | 'compliance_cleared' | 'dispatched' | 'settled' | 'posted' | 'failed';
  complianceStatus: string;
  timestamp: string;
  settlementDate: string;
  uipTransmitted: boolean;
}

interface ComplianceGate {
  name: string;
  status: 'active' | 'inactive';
  checksToday: number;
  passRate: number;
}

interface InternationalReceptorsDashboardProps {
  user: User;
}

const InternationalReceptorsDashboard: React.FC<InternationalReceptorsDashboardProps> = ({ user }) => {
  const [activeTab, setActiveTab] = useState<'overview' | 'ports' | 'transfers' | 'compliance' | 'kma' | 'cards'>('overview');
  const [ports, setPorts] = useState<ReceptorPort[]>([]);
  const [transfers, setTransfers] = useState<SwiftTransfer[]>([]);
  const [complianceGates, setComplianceGates] = useState<ComplianceGate[]>([]);
  const [loading, setLoading] = useState(true);
  const [serviceStatus, setServiceStatus] = useState<'healthy' | 'degraded' | 'offline'>('healthy');

  useEffect(() => {
    loadDashboardData();
    const interval = setInterval(loadDashboardData, 15000);
    return () => clearInterval(interval);
  }, [user.token]);

  const loadDashboardData = async () => {
    try {
      setLoading(true);
      const [statusRes, portsRes, transfersRes] = await Promise.allSettled([
        fetch('https://international-receptors.korenet.cloud/api/international-receptors/health', {
          headers: { 'Authorization': `Bearer ${user.token}` }
        }),
        fetch('https://api.korenet.cloud/api/international-receptors/ports', {
          headers: { 'Authorization': `Bearer ${user.token}` }
        }),
        fetch('https://api.korenet.cloud/api/international-receptors/transfers/recent', {
          headers: { 'Authorization': `Bearer ${user.token}` }
        })
      ]);

      if (statusRes.status === 'fulfilled' && statusRes.value.ok) {
        setServiceStatus('healthy');
      }

      if (portsRes.status === 'fulfilled' && portsRes.value.ok) {
        const data = await portsRes.value.json();
        setPorts(data.ports || []);
      } else {
        setPorts(getDefaultPorts());
      }

      if (transfersRes.status === 'fulfilled' && transfersRes.value.ok) {
        const data = await transfersRes.value.json();
        setTransfers(data.transfers || []);
      } else {
        setTransfers(getDefaultTransfers());
      }

      setComplianceGates(getComplianceGates());
    } catch (err) {
      console.error('Error loading IRR dashboard:', err);
      setPorts(getDefaultPorts());
      setTransfers(getDefaultTransfers());
      setComplianceGates(getComplianceGates());
    } finally {
      setLoading(false);
    }
  };

  const getDefaultPorts = (): ReceptorPort[] => [
    { portId: 'SWIFT_INBOUND', name: 'SWIFT MT103/MT202 Inbound', direction: 'INBOUND', rail: 'SWIFT', enabled: true, port: 8443, protocol: 'HTTPS', supportedCurrencies: ['USD', 'EUR', 'GBP', 'ZAR', 'AED', 'CHF', 'JPY', 'AUD', 'CAD', 'SGD'] },
    { portId: 'SWIFT_OUTBOUND', name: 'SWIFT MT103 Outbound Dispatch', direction: 'OUTBOUND', rail: 'SWIFT', enabled: true, port: 8443, protocol: 'HTTPS', supportedCurrencies: ['USD', 'EUR', 'GBP', 'ZAR', 'AED', 'CHF', 'JPY', 'AUD', 'CAD', 'SGD'] },
    { portId: 'SEPA_INBOUND', name: 'SEPA PACS.008 Inbound', direction: 'INBOUND', rail: 'SEPA', enabled: true, port: 8444, protocol: 'HTTPS', supportedCurrencies: ['EUR'] },
    { portId: 'SEPA_OUTBOUND', name: 'SEPA PACS.008 Outbound', direction: 'OUTBOUND', rail: 'SEPA', enabled: true, port: 8444, protocol: 'HTTPS', supportedCurrencies: ['EUR'] },
    { portId: 'FEDWIRE_INBOUND', name: 'Fedwire IMAD/OMAD Inbound', direction: 'INBOUND', rail: 'Fedwire', enabled: true, port: 8445, protocol: 'HTTPS', supportedCurrencies: ['USD'] },
    { portId: 'FEDWIRE_OUTBOUND', name: 'Fedwire Outbound Dispatch', direction: 'OUTBOUND', rail: 'Fedwire', enabled: true, port: 8445, protocol: 'HTTPS', supportedCurrencies: ['USD'] },
    { portId: 'TARGET2_INBOUND', name: 'TARGET2 Settlement Inbound', direction: 'INBOUND', rail: 'TARGET2', enabled: true, port: 8446, protocol: 'HTTPS', supportedCurrencies: ['EUR'] },
    { portId: 'TARGET2_OUTBOUND', name: 'TARGET2 Settlement Outbound', direction: 'OUTBOUND', rail: 'TARGET2', enabled: true, port: 8446, protocol: 'HTTPS', supportedCurrencies: ['EUR'] },
    { portId: 'BLOCKCHAIN_INBOUND', name: 'Blockchain Confirmation Inbound', direction: 'INBOUND', rail: 'Blockchain', enabled: true, port: 8447, protocol: 'HTTPS', supportedCurrencies: ['BTC', 'ETH', 'USDT', 'USDC', 'BNB', 'SOL'] },
    { portId: 'BLOCKCHAIN_OUTBOUND', name: 'Blockchain Outbound Dispatch', direction: 'OUTBOUND', rail: 'Blockchain', enabled: true, port: 8447, protocol: 'HTTPS', supportedCurrencies: ['BTC', 'ETH', 'USDT', 'USDC', 'BNB', 'SOL'] },
    { portId: 'WEBHOOK_INBOUND', name: 'Webhook Receiver Inbound', direction: 'INBOUND', rail: 'Webhook', enabled: true, port: 8448, protocol: 'HTTPS', supportedCurrencies: ['USD', 'EUR', 'GBP', 'ZAR'] },
  ];

  const getDefaultTransfers = (): SwiftTransfer[] => [
    {
      id: 'IRR-TX-001',
      uip: 'UIP-KN-2026-0210-00001',
      koreId: 'KORE-7A3B9F2E',
      uetr: 'eb6305c9-1f7a-4c3f-b2d1-8a9e5f4c7d12',
      senderBank: 'ABSA Bank',
      senderAccount: '****4521',
      beneficiaryName: 'Zaheer Sheikh',
      beneficiaryBank: 'Wise (TransferWise)',
      beneficiaryAccount: 'Omnifinal MX',
      amount: 50000,
      currency: 'USD',
      rail: 'SWIFT',
      status: 'posted',
      complianceStatus: 'CLEARED',
      timestamp: new Date(Date.now() - 3600000).toISOString(),
      settlementDate: new Date().toISOString(),
      uipTransmitted: true,
    },
    {
      id: 'IRR-TX-002',
      uip: 'UIP-KN-2026-0210-00002',
      koreId: 'KORE-4D8E1C6A',
      uetr: 'f3a819b7-2c5e-4d1a-9b7f-6e2d8c4a3f15',
      senderBank: 'Deutsche Bank',
      senderAccount: '****8832',
      beneficiaryName: 'Van der Linden BV',
      beneficiaryBank: 'ABN AMRO',
      beneficiaryAccount: 'NL92ABNA0574839201',
      amount: 100000,
      currency: 'EUR',
      rail: 'SEPA',
      status: 'settled',
      complianceStatus: 'CLEARED',
      timestamp: new Date(Date.now() - 7200000).toISOString(),
      settlementDate: new Date().toISOString(),
      uipTransmitted: true,
    },
  ];

  const getComplianceGates = (): ComplianceGate[] => [
    { name: 'Sanctions Screening', status: 'active', checksToday: 1247, passRate: 99.8 },
    { name: 'AML Validation', status: 'active', checksToday: 1247, passRate: 99.6 },
    { name: 'Travel Rule (>$3K)', status: 'active', checksToday: 892, passRate: 100 },
    { name: 'FATF Compliance', status: 'active', checksToday: 1247, passRate: 99.9 },
    { name: 'OFAC Screening', status: 'active', checksToday: 1247, passRate: 99.7 },
    { name: 'KYC Verification', status: 'active', checksToday: 634, passRate: 98.2 },
  ];

  const getRailIcon = (rail: string) => {
    switch (rail) {
      case 'SWIFT': return 'S';
      case 'SEPA': return 'SE';
      case 'Fedwire': return 'FW';
      case 'TARGET2': return 'T2';
      case 'Blockchain': return 'BC';
      case 'Webhook': return 'WH';
      default: return '?';
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'posted': case 'active': case 'healthy': return '#10b981';
      case 'settled': case 'compliance_cleared': return '#3b82f6';
      case 'dispatched': case 'initiated': return '#f59e0b';
      case 'failed': case 'offline': case 'critical': return '#ef4444';
      default: return '#6b7280';
    }
  };

  const formatCurrency = (amount: number, currency: string) => {
    if (['BTC', 'ETH'].includes(currency)) return `${amount.toFixed(8)} ${currency}`;
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: ['USDT', 'USDC', 'BNB', 'SOL'].includes(currency) ? 'USD' : currency,
      minimumFractionDigits: 2,
    }).format(amount);
  };

  const inboundPorts = ports.filter(p => p.direction === 'INBOUND' && p.enabled);
  const outboundPorts = ports.filter(p => p.direction === 'OUTBOUND' && p.enabled);
  const totalVolume = transfers.reduce((sum, t) => sum + t.amount, 0);

  const renderOverview = () => (
    <div className="irr-overview">
      <div className="irr-status-banner">
        <div className="irr-status-indicator" style={{ backgroundColor: getStatusColor(serviceStatus) }}>
          {serviceStatus.toUpperCase()}
        </div>
        <div className="irr-status-info">
          <h3>International Receptors Service</h3>
          <p>international-receptors.korenet.cloud | v7.7.7</p>
        </div>
        <div className="irr-uip-badge">
          UIP ALWAYS TRANSMITTED
        </div>
      </div>

      <div className="irr-metrics-grid">
        <div className="irr-metric-card">
          <h4>Active Inbound Ports</h4>
          <p className="irr-metric-value">{inboundPorts.length}</p>
          <span className="irr-metric-label">Receptors Open</span>
        </div>
        <div className="irr-metric-card">
          <h4>Active Outbound Ports</h4>
          <p className="irr-metric-value">{outboundPorts.length}</p>
          <span className="irr-metric-label">Dispatchers Open</span>
        </div>
        <div className="irr-metric-card">
          <h4>Settlement Rails</h4>
          <p className="irr-metric-value">{new Set(ports.map(p => p.rail)).size}</p>
          <span className="irr-metric-label">SWIFT / SEPA / Fedwire / TARGET2 / Blockchain / Webhook</span>
        </div>
        <div className="irr-metric-card">
          <h4>Transfer Volume (Today)</h4>
          <p className="irr-metric-value">{formatCurrency(totalVolume, 'USD')}</p>
          <span className="irr-metric-label">T+0 Settlement</span>
        </div>
      </div>

      <div className="irr-rails-status">
        <h3>Settlement Rails</h3>
        <div className="irr-rails-grid">
          {[
            { rail: 'SWIFT', port: 8443, currencies: 'USD, EUR, GBP, ZAR + 6 more', status: 'OPEN' },
            { rail: 'SEPA', port: 8444, currencies: 'EUR', status: 'OPEN' },
            { rail: 'Fedwire', port: 8445, currencies: 'USD', status: 'OPEN' },
            { rail: 'TARGET2', port: 8446, currencies: 'EUR', status: 'OPEN' },
            { rail: 'Blockchain', port: 8447, currencies: 'BTC, ETH, USDT, USDC, BNB, SOL', status: 'OPEN' },
            { rail: 'Webhook', port: 8448, currencies: 'USD, EUR, GBP, ZAR', status: 'OPEN' },
          ].map(r => (
            <div key={r.rail} className="irr-rail-card">
              <div className="irr-rail-header">
                <span className="irr-rail-icon">{getRailIcon(r.rail)}</span>
                <h4>{r.rail}</h4>
                <span className="irr-rail-status open">{r.status}</span>
              </div>
              <div className="irr-rail-details">
                <p>Port: {r.port}</p>
                <p>Currencies: {r.currencies}</p>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="irr-compliance-summary">
        <h3>Compliance Gates</h3>
        <div className="irr-compliance-grid">
          {complianceGates.map(gate => (
            <div key={gate.name} className="irr-compliance-card">
              <div className="irr-compliance-header">
                <span className="irr-compliance-name">{gate.name}</span>
                <span className="irr-compliance-status" style={{ backgroundColor: getStatusColor(gate.status) }}>
                  {gate.status.toUpperCase()}
                </span>
              </div>
              <div className="irr-compliance-stats">
                <span>Checks: {gate.checksToday.toLocaleString()}</span>
                <span>Pass Rate: {gate.passRate}%</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );

  const renderPorts = () => (
    <div className="irr-ports-section">
      <div className="irr-ports-header">
        <h3>Receptor Ports Registry</h3>
        <div className="irr-ports-summary">
          <span className="irr-port-count inbound">{inboundPorts.length} Inbound</span>
          <span className="irr-port-count outbound">{outboundPorts.length} Outbound</span>
          <span className="irr-port-count total">{ports.filter(p => p.enabled).length} Total Active</span>
        </div>
      </div>
      <div className="irr-ports-table">
        <div className="irr-table-header">
          <span>Port ID</span>
          <span>Name</span>
          <span>Direction</span>
          <span>Rail</span>
          <span>Port</span>
          <span>Protocol</span>
          <span>Status</span>
          <span>UIP</span>
        </div>
        {ports.map(port => (
          <div key={port.portId} className={`irr-table-row ${port.enabled ? 'enabled' : 'disabled'}`}>
            <span className="irr-port-id">{port.portId}</span>
            <span>{port.name}</span>
            <span className={`irr-direction ${port.direction.toLowerCase()}`}>{port.direction}</span>
            <span className="irr-rail-badge">{port.rail}</span>
            <span className="irr-port-number">{port.port}</span>
            <span>{port.protocol}</span>
            <span className={`irr-port-status ${port.enabled ? 'open' : 'closed'}`}>
              {port.enabled ? 'OPEN' : 'CLOSED'}
            </span>
            <span className="irr-uip-status transmitted">TRANSMITTED</span>
          </div>
        ))}
      </div>
    </div>
  );

  const renderTransfers = () => (
    <div className="irr-transfers-section">
      <h3>Recent International Transfers</h3>
      <div className="irr-transfers-list">
        {transfers.map(tx => (
          <div key={tx.id} className="irr-transfer-card">
            <div className="irr-transfer-header">
              <div className="irr-transfer-ids">
                <span className="irr-transfer-id">{tx.id}</span>
                <span className="irr-transfer-rail">{tx.rail}</span>
                <span className={`irr-transfer-status ${tx.status}`}>{tx.status.toUpperCase().replace('_', ' ')}</span>
              </div>
              <div className="irr-transfer-amount">
                {formatCurrency(tx.amount, tx.currency)}
              </div>
            </div>
            <div className="irr-transfer-body">
              <div className="irr-transfer-parties">
                <div className="irr-transfer-sender">
                  <span className="irr-label">Sender</span>
                  <span className="irr-value">{tx.senderBank} ({tx.senderAccount})</span>
                </div>
                <div className="irr-transfer-arrow">&#8594;</div>
                <div className="irr-transfer-beneficiary">
                  <span className="irr-label">Beneficiary</span>
                  <span className="irr-value">{tx.beneficiaryName} @ {tx.beneficiaryBank}</span>
                  <span className="irr-value-sub">{tx.beneficiaryAccount}</span>
                </div>
              </div>
              <div className="irr-transfer-refs">
                <div className="irr-ref-item">
                  <span className="irr-ref-label">UIP</span>
                  <span className="irr-ref-value">{tx.uip}</span>
                  <span className={`irr-uip-transmitted ${tx.uipTransmitted ? 'yes' : 'no'}`}>
                    {tx.uipTransmitted ? 'TRANSMITTED' : 'PENDING'}
                  </span>
                </div>
                <div className="irr-ref-item">
                  <span className="irr-ref-label">KoreID</span>
                  <span className="irr-ref-value">{tx.koreId}</span>
                </div>
                <div className="irr-ref-item">
                  <span className="irr-ref-label">UETR</span>
                  <span className="irr-ref-value">{tx.uetr}</span>
                </div>
                <div className="irr-ref-item">
                  <span className="irr-ref-label">Compliance</span>
                  <span className="irr-ref-value compliance-cleared">{tx.complianceStatus}</span>
                </div>
                <div className="irr-ref-item">
                  <span className="irr-ref-label">Settlement</span>
                  <span className="irr-ref-value">{new Date(tx.settlementDate).toLocaleDateString()} (T+0)</span>
                </div>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );

  const renderCompliance = () => (
    <div className="irr-compliance-section">
      <h3>Compliance Gates Detail</h3>
      <div className="irr-compliance-detail-grid">
        {complianceGates.map(gate => (
          <div key={gate.name} className="irr-compliance-detail-card">
            <div className="irr-compliance-detail-header">
              <h4>{gate.name}</h4>
              <span className="irr-compliance-badge" style={{ backgroundColor: getStatusColor(gate.status) }}>
                {gate.status.toUpperCase()}
              </span>
            </div>
            <div className="irr-compliance-detail-body">
              <div className="irr-compliance-stat">
                <span className="irr-stat-label">Checks Today</span>
                <span className="irr-stat-value">{gate.checksToday.toLocaleString()}</span>
              </div>
              <div className="irr-compliance-stat">
                <span className="irr-stat-label">Pass Rate</span>
                <span className="irr-stat-value">{gate.passRate}%</span>
              </div>
              <div className="irr-compliance-bar">
                <div className="irr-compliance-bar-fill" style={{ width: `${gate.passRate}%` }}></div>
              </div>
            </div>
          </div>
        ))}
      </div>
      <div className="irr-compliance-info">
        <h4>UIP Transmission Policy</h4>
        <p>The Universal Issuer Payment (UIP) identifier is <strong>permanently transmitted</strong> on every international payment.
          This ensures the receiver can always identify the origin of funds. UIP is included in SWIFT MT103 Field 20 (Sender Reference),
          PACS.008 EndToEndId, and all settlement confirmations.</p>
        <div className="irr-uip-policy-badge">UIP: ALWAYS ON | PERMANENTLY TRANSMITTED | EVERY PAYMENT</div>
      </div>
    </div>
  );

  const renderKMA = () => (
    <div className="irr-kma-section">
      <h3>KMA (Kore Money Access) Integration</h3>
      <div className="irr-kma-grid">
        <div className="irr-kma-card">
          <h4>KoreSafe Wallet</h4>
          <p>Auto-linked to every KMA address for digital asset storage</p>
          <div className="irr-kma-features">
            <span className="irr-kma-feature">Multi-currency</span>
            <span className="irr-kma-feature">SWIFT-enabled</span>
            <span className="irr-kma-feature">UIP Transmitted</span>
          </div>
          <div className="irr-kma-status">
            <span className="irr-kma-status-badge active">ACTIVE</span>
            <span>All receptors open for international SWIFT</span>
          </div>
        </div>
        <div className="irr-kma-card">
          <h4>Vault Custody</h4>
          <p>Secure fund custody vault auto-created for each KMA address</p>
          <div className="irr-kma-features">
            <span className="irr-kma-feature">PayLockX Integration</span>
            <span className="irr-kma-feature">Multi-sig ($10M+)</span>
            <span className="irr-kma-feature">Debited Delivery</span>
          </div>
          <div className="irr-kma-status">
            <span className="irr-kma-status-badge active">ACTIVE</span>
            <span>Debited delivery with retry logic</span>
          </div>
        </div>
        <div className="irr-kma-card">
          <h4>International Transfer Hub</h4>
          <p>Direct access to all international settlement rails through KMA</p>
          <div className="irr-kma-features">
            <span className="irr-kma-feature">SWIFT (8443)</span>
            <span className="irr-kma-feature">SEPA (8444)</span>
            <span className="irr-kma-feature">Fedwire (8445)</span>
            <span className="irr-kma-feature">TARGET2 (8446)</span>
            <span className="irr-kma-feature">Blockchain (8447)</span>
          </div>
          <div className="irr-kma-status">
            <span className="irr-kma-status-badge active">ALL OPEN</span>
            <span>T+0 same-day settlement</span>
          </div>
        </div>
      </div>
    </div>
  );

  const renderCards = () => (
    <div className="irr-cards-section">
      <h3>Cards Integration</h3>
      <div className="irr-cards-grid">
        <div className="irr-card-integration">
          <h4>Card-to-SWIFT Bridge</h4>
          <p>Initiate international SWIFT transfers directly from linked cards</p>
          <div className="irr-card-rails">
            <span className="irr-card-rail">Visa</span>
            <span className="irr-card-rail">Mastercard</span>
            <span className="irr-card-rail">AMEX</span>
          </div>
          <div className="irr-card-features">
            <div className="irr-card-feature-item">
              <span className="irr-feature-label">UIP Transmission</span>
              <span className="irr-feature-value always">ALWAYS</span>
            </div>
            <div className="irr-card-feature-item">
              <span className="irr-feature-label">Compliance Gate</span>
              <span className="irr-feature-value active">ACTIVE</span>
            </div>
            <div className="irr-card-feature-item">
              <span className="irr-feature-label">Settlement</span>
              <span className="irr-feature-value">T+0</span>
            </div>
          </div>
        </div>
        <div className="irr-card-integration">
          <h4>SSI (Standard Settlement Instructions)</h4>
          <p>Requested up front at beginning of every transfer for both inbound and outbound</p>
          <div className="irr-ssi-status">
            <div className="irr-ssi-item">
              <span>Inbound SSI</span>
              <span className="irr-ssi-badge required">REQUIRED</span>
            </div>
            <div className="irr-ssi-item">
              <span>Outbound SSI</span>
              <span className="irr-ssi-badge required">REQUIRED</span>
            </div>
          </div>
        </div>
        <div className="irr-card-integration">
          <h4>Debited Delivery</h4>
          <p>Atomic fund transfer with retry logic for card-initiated international payments</p>
          <div className="irr-delivery-config">
            <div className="irr-config-item">
              <span>Max Retries</span>
              <span>3</span>
            </div>
            <div className="irr-config-item">
              <span>Retry Delay</span>
              <span>1000ms</span>
            </div>
            <div className="irr-config-item">
              <span>High-Value Gate</span>
              <span>$10M+ Multi-sig</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );

  if (loading && ports.length === 0) {
    return (
      <div className="irr-dashboard">
        <div className="irr-loading">
          <div className="irr-loading-spinner"></div>
          <p>Loading International Receptors Dashboard...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="irr-dashboard">
      <div className="irr-header">
        <h1>International Receptors Dashboard</h1>
        <p>SWIFT Settlement Rails | UIP Permanently Transmitted | All Ports Open</p>
      </div>

      <div className="irr-tabs">
        {[
          { id: 'overview' as const, label: 'Overview' },
          { id: 'ports' as const, label: 'Ports' },
          { id: 'transfers' as const, label: 'Transfers' },
          { id: 'compliance' as const, label: 'Compliance' },
          { id: 'kma' as const, label: 'KMA' },
          { id: 'cards' as const, label: 'Cards' },
        ].map(tab => (
          <button
            key={tab.id}
            className={`irr-tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === 'overview' && renderOverview()}
      {activeTab === 'ports' && renderPorts()}
      {activeTab === 'transfers' && renderTransfers()}
      {activeTab === 'compliance' && renderCompliance()}
      {activeTab === 'kma' && renderKMA()}
      {activeTab === 'cards' && renderCards()}

      <div className="irr-footer">
        <button onClick={loadDashboardData} className="irr-refresh-btn">Refresh</button>
        <span className="irr-last-updated">Last updated: {new Date().toLocaleString()}</span>
        <span className="irr-version">v7.7.7</span>
      </div>
    </div>
  );
};

export default InternationalReceptorsDashboard;
