import React, { useState, useEffect } from 'react';
import './InvestecCov202Screen.css';

interface DeepRootTraceEntry {
  traceId: string;
  layer: string;
  action: string;
  status: string;
  timestamp: string;
  lickSignature: string;
  nodeRef: string;
}

interface AuditTrailEntry {
  eventId: string;
  eventType: string;
  actor: string;
  description: string;
  timestamp: string;
  ipAddress: string;
  lickHash: string;
}

interface PayPackReference {
  paypackId: string;
  version: string;
  verificationHash: string;
  generatedAt: string;
  signers: string[];
}

interface Cov202Payment {
  paymentId: string;
  koreId: string;
  uetr: string;
  customerUetr: string;
  amount: number;
  currency: string;
  orderingInstitution: string;
  orderingBic: string;
  beneficiaryInstitution: string;
  beneficiaryBic: string;
  nostroAccount: string;
  coverReference: string;
  mt202CovMessageId: string;
  pacs009CovMessageId: string;
  transmissionMode: string;
  transmissionStatus: string;
  settlementType: string;
  status: string;
  initiatedAt: string;
  settledAt: string;
  deepRootTrace: DeepRootTraceEntry[];
  auditTrail: AuditTrailEntry[];
  paypack: PayPackReference;
  bankIssuedDocuments: string[];
  zipDownloadUrl: string;
}

interface Cov202ScreenData {
  screenId: string;
  screenType: string;
  screenTheme: string;
  institution: string;
  institutionBic: string;
  totalPayments: number;
  totalAmount: number;
  totalCurrency: string;
  generatedAt: string;
  payments: Cov202Payment[];
  sovereignVersion: string;
}

type ScreenTheme = 'blue' | 'white' | 'yellow' | 'black';

interface InvestecCov202ScreenProps {
  theme: ScreenTheme;
}

const THEME_LABELS: Record<ScreenTheme, string> = {
  blue: 'BLUESCREEN — SOVEREIGN OPERATIONS',
  white: 'WHITESCREEN — COMPLIANCE DOCUMENTATION',
  yellow: 'YELLOWSCREEN — SOVEREIGN TREASURY',
  black: 'BLACKSCREEN — TERMINAL OPERATIONS',
};

const InvestecCov202Screen: React.FC<InvestecCov202ScreenProps> = ({ theme }) => {
  const [data, setData] = useState<Cov202ScreenData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [expandedPayment, setExpandedPayment] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'trace' | 'audit' | 'paypack' | 'documents'>('trace');
  const [currentTime, setCurrentTime] = useState(new Date());

  useEffect(() => {
    loadData();
    const timer = setInterval(() => setCurrentTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, [theme]);

  const loadData = async () => {
    try {
      setLoading(true);
      const apiBase = process.env.REACT_APP_API_URL || 'https://api.korenet.cloud/api';
      const resp = await fetch(`${apiBase}/v1/investec/cov202/${theme}screen`);
      if (resp.ok) {
        setData(await resp.json());
        setError('');
      } else {
        setError(`Investec COV 202 ${theme}screen data unavailable — awaiting live rail connection.`);
      }
    } catch {
      setError(`Investec COV 202 ${theme}screen data unavailable — awaiting live rail connection.`);
    } finally {
      setLoading(false);
    }
  };

  const formatCurrency = (amount: number, currency: string) => {
    if (amount >= 1e12) return `${(amount / 1e12).toFixed(2)} Trillion ${currency}`;
    if (amount >= 1e9) return `${(amount / 1e9).toFixed(2)} Billion ${currency}`;
    if (amount >= 1e6) return `${(amount / 1e6).toFixed(2)} Million ${currency}`;
    return new Intl.NumberFormat('en-US', {
      style: 'currency', currency, minimumFractionDigits: 0, maximumFractionDigits: 0
    }).format(amount);
  };

  const togglePayment = (id: string) => {
    setExpandedPayment(expandedPayment === id ? null : id);
    if (expandedPayment !== id) setActiveTab('trace');
  };

  if (loading) {
    return (
      <div className={`cov202-loading cov202-${theme}`}>
        <div className={`loading-spinner-cov202 cov202-${theme}`}></div>
        <p>Connecting to Investec COV 202 Rail...</p>
        <p className="loading-sub-cov202">Establishing MT202 COV + pacs.009 COV channel</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className={`cov202-error cov202-${theme}`}>
        <h2>Connection Status</h2>
        <p>{error}</p>
        <button onClick={loadData} className={`retry-btn-cov202 cov202-${theme}`}>Retry Connection</button>
      </div>
    );
  }

  return (
    <div className={`cov202-container cov202-${theme}`}>
      <header className="cov202-header">
        <div className="cov202-header-left">
          <div className="cov202-institution">
            <span className="cov202-logo">INVESTEC</span>
            <span className="cov202-sub">Bank Limited — COV 202 Cover Payments</span>
          </div>
          <div className="cov202-screen-id">
            <span>{data.screenId}</span>
            <span className="cov202-bic">BIC: {data.institutionBic}</span>
          </div>
        </div>
        <div className="cov202-header-center">
          <h1>COV 202 {THEME_LABELS[theme]}</h1>
          <div className="cov202-version">PayPack v{data.sovereignVersion} | MT202 COV + pacs.009 COV</div>
          <div className="cov202-live">
            <span className="cov202-pulse"></span>
            <span>LIVE</span>
          </div>
        </div>
        <div className="cov202-header-right">
          <span className="cov202-date">{currentTime.toLocaleDateString('en-ZA', {
            weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
          })}</span>
          <span className="cov202-time">{currentTime.toLocaleTimeString('en-ZA', {
            hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false
          })}</span>
        </div>
      </header>

      <section className="cov202-summary">
        <div className="cov202-summary-card">
          <div className="cov202-summary-label">TOTAL COV 202 COVER PAYMENTS — 29B EUR</div>
          <div className="cov202-summary-count">{data.totalPayments} Cover Payments</div>
          <div className="cov202-summary-amount">{formatCurrency(data.totalAmount, data.totalCurrency)}</div>
          <div className="cov202-summary-meta">
            <span>MT202 COV</span>
            <span>pacs.009 COV</span>
            <span>Deep Root Traced</span>
            <span>LICK Signed</span>
            <span>T+0 Settlement</span>
          </div>
        </div>
      </section>

      <section className="cov202-payments">
        <h2 className="cov202-section-title">COV 202 Cover Payment Records — Deep Root Trace & Audit Trail</h2>
        {data.payments.map((payment) => (
          <div key={payment.paymentId} className="cov202-payment-card">
            <div className="cov202-payment-header" onClick={() => togglePayment(payment.paymentId)}>
              <div className="cov202-payment-ids">
                <span className="cov202-pid">{payment.paymentId}</span>
                <span className="cov202-kid">KoreID: {payment.koreId}</span>
                <span className="cov202-uetr">UETR: {payment.uetr}</span>
                <span className="cov202-customer-uetr">Customer UETR: {payment.customerUetr}</span>
              </div>
              <div className="cov202-payment-amount-group">
                <span className="cov202-payment-amount">{formatCurrency(payment.amount, payment.currency)}</span>
                <span className={`cov202-payment-status ${payment.status.toLowerCase()}`}>{payment.status}</span>
              </div>
            </div>

            <div className="cov202-details-grid">
              <div className="cov202-detail-col">
                <div className="cov202-detail-row"><span className="cov202-label">Ordering Institution:</span><span className="cov202-value">{payment.orderingInstitution}</span></div>
                <div className="cov202-detail-row"><span className="cov202-label">Ordering BIC:</span><span className="cov202-value">{payment.orderingBic}</span></div>
                <div className="cov202-detail-row"><span className="cov202-label">Nostro Account:</span><span className="cov202-value">{payment.nostroAccount}</span></div>
              </div>
              <div className="cov202-detail-col">
                <div className="cov202-detail-row"><span className="cov202-label">Beneficiary Institution:</span><span className="cov202-value">{payment.beneficiaryInstitution}</span></div>
                <div className="cov202-detail-row"><span className="cov202-label">Beneficiary BIC:</span><span className="cov202-value">{payment.beneficiaryBic}</span></div>
                <div className="cov202-detail-row"><span className="cov202-label">Cover Reference:</span><span className="cov202-value">{payment.coverReference}</span></div>
              </div>
              <div className="cov202-detail-col">
                <div className="cov202-detail-row"><span className="cov202-label">MT202 COV ID:</span><span className="cov202-value">{payment.mt202CovMessageId}</span></div>
                <div className="cov202-detail-row"><span className="cov202-label">pacs.009 COV ID:</span><span className="cov202-value">{payment.pacs009CovMessageId}</span></div>
                <div className="cov202-detail-row"><span className="cov202-label">Transmission:</span><span className="cov202-value">{payment.transmissionMode} — {payment.transmissionStatus}</span></div>
              </div>
            </div>

            {expandedPayment === payment.paymentId && (
              <div className="cov202-expanded">
                <div className="cov202-tabs">
                  <button className={`cov202-tab ${activeTab === 'trace' ? 'active' : ''}`} onClick={() => setActiveTab('trace')}>Deep Root Trace</button>
                  <button className={`cov202-tab ${activeTab === 'audit' ? 'active' : ''}`} onClick={() => setActiveTab('audit')}>Audit Trail</button>
                  <button className={`cov202-tab ${activeTab === 'paypack' ? 'active' : ''}`} onClick={() => setActiveTab('paypack')}>PayPack v7.7.7</button>
                  <button className={`cov202-tab ${activeTab === 'documents' ? 'active' : ''}`} onClick={() => setActiveTab('documents')}>Bank-Issued Documents</button>
                </div>

                {activeTab === 'trace' && (
                  <div className="cov202-trace-panel">
                    <h3>Deep Root Trace Chain — COV 202</h3>
                    <div className="cov202-trace-chain">
                      {payment.deepRootTrace.map((entry, idx) => (
                        <div key={entry.traceId} className={`cov202-trace-entry ${entry.status.toLowerCase()}`}>
                          <div className="cov202-trace-connector">
                            <span className="cov202-trace-dot"></span>
                            {idx < payment.deepRootTrace.length - 1 && <span className="cov202-trace-line"></span>}
                          </div>
                          <div className="cov202-trace-content">
                            <div className="cov202-trace-header">
                              <span className="cov202-trace-layer">{entry.layer}</span>
                              <span className={`cov202-trace-status ${entry.status.toLowerCase()}`}>{entry.status}</span>
                            </div>
                            <div className="cov202-trace-action">{entry.action}</div>
                            <div className="cov202-trace-meta">
                              <span>Node: {entry.nodeRef}</span>
                              <span>{new Date(entry.timestamp).toLocaleString()}</span>
                            </div>
                            <div className="cov202-trace-sig">LICK: {entry.lickSignature.substring(0, 24)}...</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeTab === 'audit' && (
                  <div className="cov202-audit-panel">
                    <h3>Audit Trail — Immutable Event Log</h3>
                    <div className="cov202-audit-table">
                      <div className="cov202-audit-header">
                        <span>Event</span><span>Actor</span><span>Description</span><span>Timestamp</span><span>LICK Hash</span>
                      </div>
                      {payment.auditTrail.map((entry) => (
                        <div key={entry.eventId} className="cov202-audit-row">
                          <span className="cov202-audit-type">{entry.eventType}</span>
                          <span>{entry.actor}</span>
                          <span>{entry.description}</span>
                          <span>{new Date(entry.timestamp).toLocaleString()}</span>
                          <span className="cov202-audit-hash">{entry.lickHash.substring(0, 16)}...</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeTab === 'paypack' && (
                  <div className="cov202-paypack-panel">
                    <h3>PayPack v7.7.7 — COV 202 Documentation</h3>
                    <div className="cov202-paypack-details">
                      <div className="cov202-pp-row"><span className="cov202-label">PayPack ID:</span><span className="cov202-value">{payment.paypack.paypackId}</span></div>
                      <div className="cov202-pp-row"><span className="cov202-label">Version:</span><span className="cov202-value">{payment.paypack.version}</span></div>
                      <div className="cov202-pp-row"><span className="cov202-label">Verification Hash:</span><span className="cov202-value mono">{payment.paypack.verificationHash}</span></div>
                      <div className="cov202-pp-row"><span className="cov202-label">Generated At:</span><span className="cov202-value">{new Date(payment.paypack.generatedAt).toLocaleString()}</span></div>
                      <div className="cov202-pp-signers">
                        <span className="cov202-label">Required Signers:</span>
                        <div className="cov202-signers-list">
                          {payment.paypack.signers.map((s, i) => (
                            <span key={i} className="cov202-signer-badge">{s}</span>
                          ))}
                        </div>
                      </div>
                    </div>
                  </div>
                )}

                {activeTab === 'documents' && (
                  <div className="cov202-documents-panel">
                    <h3>Bank-Issued Documents — Per Payment ZIP</h3>
                    <p className="cov202-docs-info">
                      Each payment includes bank-issued TXT documents bundled in a downloadable ZIP archive.
                    </p>
                    <div className="cov202-docs-list">
                      {payment.bankIssuedDocuments.map((doc, idx) => (
                        <div key={idx} className="cov202-doc-item">
                          <span className="cov202-doc-icon">TXT</span>
                          <span className="cov202-doc-name">{doc}</span>
                        </div>
                      ))}
                    </div>
                    {payment.zipDownloadUrl && (
                      <a href={payment.zipDownloadUrl} className="cov202-download-btn" download>
                        Download Payment ZIP Archive
                      </a>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
      </section>

      <footer className="cov202-footer">
        <p className="cov202-footer-statement">END OF COV 202 {THEME_LABELS[theme]} v{data.sovereignVersion}</p>
        <p className="cov202-footer-disclaimer">
          MT202 COV + pacs.009 COV cover payments — deep root traced, LICK-signed, blockchain-anchored.
          All cover legs verified through KoreNet Omega Ultra v7.7.7 sovereign settlement layer.
          Bank-issued TXT documents included per payment ZIP archive.
        </p>
        <p className="cov202-footer-legal">
          Investec Bank Limited | Reg No. 1969/004763/06 | Authorised Financial Services Provider
        </p>
      </footer>
    </div>
  );
};

export default InvestecCov202Screen;
