import React, { useState, useEffect } from 'react';
import './InvestecPaymentYellowscreen.css';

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

interface InvestecPayment {
  paymentId: string;
  koreId: string;
  uetr: string;
  amount: number;
  currency: string;
  senderName: string;
  senderBic: string;
  senderAccount: string;
  beneficiaryName: string;
  beneficiaryBic: string;
  beneficiaryAccount: string;
  beneficiaryCountry: string;
  paymentType: string;
  settlementType: string;
  status: string;
  initiatedAt: string;
  settledAt: string;
  railPaymentId: string;
  riskClassification: string;
  complianceStatus: string;
  deepRootTrace: DeepRootTraceEntry[];
  auditTrail: AuditTrailEntry[];
  paypack: PayPackReference;
}

interface InvestecPaymentsScreenData {
  screenId: string;
  screenType: string;
  institution: string;
  institutionBic: string;
  totalPayments: number;
  totalAmount: number;
  totalCurrency: string;
  generatedAt: string;
  payments: InvestecPayment[];
  sovereignVersion: string;
}

const InvestecPaymentYellowscreen: React.FC = () => {
  const [data, setData] = useState<InvestecPaymentsScreenData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [expandedPayment, setExpandedPayment] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<'trace' | 'audit' | 'paypack'>('trace');
  const [currentTime, setCurrentTime] = useState(new Date());

  useEffect(() => {
    loadPaymentData();
    const timer = setInterval(() => setCurrentTime(new Date()), 1000);
    return () => clearInterval(timer);
  }, []);

  const loadPaymentData = async () => {
    try {
      setLoading(true);
      const apiBase = process.env.REACT_APP_API_URL || 'https://api.korenet.cloud/api';
      const resp = await fetch(`${apiBase}/v1/investec/payments/yellowscreen`);
      if (resp.ok) {
        const json = await resp.json();
        setData(json);
        setError('');
      } else {
        setError('Investec payment yellowscreen data unavailable — awaiting live rail connection.');
      }
    } catch {
      setError('Investec payment yellowscreen data unavailable — awaiting live rail connection.');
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

  const togglePayment = (paymentId: string) => {
    setExpandedPayment(expandedPayment === paymentId ? null : paymentId);
    if (expandedPayment !== paymentId) setActiveTab('trace');
  };

  if (loading) {
    return (
      <div className="investec-yellow-loading">
        <div className="loading-spinner-yellow"></div>
        <p>Connecting to Investec Sovereign Payment Rail...</p>
        <p className="loading-subtext-yellow">Establishing high-value settlement channel</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="investec-yellow-error">
        <h2>Connection Status</h2>
        <p>{error}</p>
        <button onClick={loadPaymentData} className="retry-btn-yellow">Retry Connection</button>
      </div>
    );
  }

  return (
    <div className="investec-yellowscreen-container">
      <header className="yellow-header">
        <div className="yellow-header-left">
          <div className="institution-badge-yellow">
            <span className="institution-logo-yellow">INVESTEC</span>
            <span className="institution-sub-yellow">Bank Limited — Sovereign Treasury</span>
          </div>
          <div className="screen-id-yellow">
            <span>{data.screenId}</span>
            <span className="bic-yellow">BIC: {data.institutionBic}</span>
          </div>
        </div>
        <div className="yellow-header-center">
          <h1>PAYMENT YELLOWSCREEN — SOVEREIGN TREASURY</h1>
          <div className="version-badge-yellow">PayPack v{data.sovereignVersion}</div>
          <div className="live-indicator-yellow">
            <span className="pulse-yellow"></span>
            <span>LIVE</span>
          </div>
        </div>
        <div className="yellow-header-right">
          <div className="timestamp-yellow">
            <span className="date-yellow">{currentTime.toLocaleDateString('en-ZA', {
              weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
            })}</span>
            <span className="time-yellow">{currentTime.toLocaleTimeString('en-ZA', {
              hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false
            })}</span>
          </div>
        </div>
      </header>

      <section className="yellow-summary-section">
        <div className="yellow-summary-card">
          <div className="summary-label-yellow">SOVEREIGN TREASURY — INVESTEC PAYMENTS</div>
          <div className="summary-count-yellow">{data.totalPayments} Payments</div>
          <div className="summary-amount-yellow">{formatCurrency(data.totalAmount, data.totalCurrency)}</div>
          <div className="summary-meta-yellow">
            <span>Deep Root Traced</span>
            <span>LICK Signed</span>
            <span>T+0 Settlement</span>
          </div>
        </div>
      </section>

      <section className="yellow-payments-section">
        <h2 className="section-title-yellow">Payment Records — Deep Root Trace & Audit Trail</h2>
        {data.payments.map((payment) => (
          <div key={payment.paymentId} className="yellow-payment-card">
            <div className="payment-header-yellow" onClick={() => togglePayment(payment.paymentId)}>
              <div className="payment-id-group-yellow">
                <span className="payment-id-yellow">{payment.paymentId}</span>
                <span className="kore-id-yellow">KoreID: {payment.koreId}</span>
                <span className="uetr-yellow">UETR: {payment.uetr}</span>
              </div>
              <div className="payment-amount-group-yellow">
                <span className="payment-amount-yellow">{formatCurrency(payment.amount, payment.currency)}</span>
                <span className={`payment-status-yellow ${payment.status.toLowerCase()}`}>{payment.status}</span>
              </div>
            </div>

            <div className="payment-details-grid-yellow">
              <div className="detail-col-yellow">
                <div className="detail-row-yellow"><span className="label-yellow">Sender:</span><span className="value-yellow">{payment.senderName}</span></div>
                <div className="detail-row-yellow"><span className="label-yellow">Sender BIC:</span><span className="value-yellow">{payment.senderBic}</span></div>
                <div className="detail-row-yellow"><span className="label-yellow">Sender Account:</span><span className="value-yellow">{payment.senderAccount}</span></div>
              </div>
              <div className="detail-col-yellow">
                <div className="detail-row-yellow"><span className="label-yellow">Beneficiary:</span><span className="value-yellow">{payment.beneficiaryName}</span></div>
                <div className="detail-row-yellow"><span className="label-yellow">Beneficiary BIC:</span><span className="value-yellow">{payment.beneficiaryBic}</span></div>
                <div className="detail-row-yellow"><span className="label-yellow">Beneficiary Account:</span><span className="value-yellow">{payment.beneficiaryAccount}</span></div>
              </div>
              <div className="detail-col-yellow">
                <div className="detail-row-yellow"><span className="label-yellow">Payment Type:</span><span className="value-yellow">{payment.paymentType}</span></div>
                <div className="detail-row-yellow"><span className="label-yellow">Settlement:</span><span className="value-yellow">{payment.settlementType}</span></div>
                <div className="detail-row-yellow"><span className="label-yellow">Rail ID:</span><span className="value-yellow">{payment.railPaymentId}</span></div>
              </div>
            </div>

            {expandedPayment === payment.paymentId && (
              <div className="payment-expanded-yellow">
                <div className="tab-bar-yellow">
                  <button className={`tab-btn-yellow ${activeTab === 'trace' ? 'active' : ''}`} onClick={() => setActiveTab('trace')}>Deep Root Trace</button>
                  <button className={`tab-btn-yellow ${activeTab === 'audit' ? 'active' : ''}`} onClick={() => setActiveTab('audit')}>Audit Trail</button>
                  <button className={`tab-btn-yellow ${activeTab === 'paypack' ? 'active' : ''}`} onClick={() => setActiveTab('paypack')}>PayPack v7.7.7</button>
                </div>

                {activeTab === 'trace' && (
                  <div className="trace-panel-yellow">
                    <h3>Deep Root Trace Chain</h3>
                    <div className="trace-chain-yellow">
                      {payment.deepRootTrace.map((entry, idx) => (
                        <div key={entry.traceId} className={`trace-entry-yellow ${entry.status.toLowerCase()}`}>
                          <div className="trace-connector-yellow">
                            <span className="trace-dot-yellow"></span>
                            {idx < payment.deepRootTrace.length - 1 && <span className="trace-line-yellow"></span>}
                          </div>
                          <div className="trace-content-yellow">
                            <div className="trace-header-yellow">
                              <span className="trace-layer-yellow">{entry.layer}</span>
                              <span className={`trace-status-yellow ${entry.status.toLowerCase()}`}>{entry.status}</span>
                            </div>
                            <div className="trace-action-yellow">{entry.action}</div>
                            <div className="trace-meta-yellow">
                              <span>Node: {entry.nodeRef}</span>
                              <span>{new Date(entry.timestamp).toLocaleString()}</span>
                            </div>
                            <div className="trace-sig-yellow">LICK: {entry.lickSignature.substring(0, 24)}...</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeTab === 'audit' && (
                  <div className="audit-panel-yellow">
                    <h3>Audit Trail — Immutable Event Log</h3>
                    <div className="audit-table-yellow">
                      <div className="audit-header-row-yellow">
                        <span>Event</span><span>Actor</span><span>Description</span><span>Timestamp</span><span>LICK Hash</span>
                      </div>
                      {payment.auditTrail.map((entry) => (
                        <div key={entry.eventId} className="audit-row-yellow">
                          <span className="audit-type-yellow">{entry.eventType}</span>
                          <span>{entry.actor}</span>
                          <span>{entry.description}</span>
                          <span>{new Date(entry.timestamp).toLocaleString()}</span>
                          <span className="audit-hash-yellow">{entry.lickHash.substring(0, 16)}...</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeTab === 'paypack' && (
                  <div className="paypack-panel-yellow">
                    <h3>PayPack v7.7.7 — Comprehensive Documentation</h3>
                    <div className="paypack-details-yellow">
                      <div className="paypack-row-yellow"><span className="label-yellow">PayPack ID:</span><span className="value-yellow">{payment.paypack.paypackId}</span></div>
                      <div className="paypack-row-yellow"><span className="label-yellow">Version:</span><span className="value-yellow">{payment.paypack.version}</span></div>
                      <div className="paypack-row-yellow"><span className="label-yellow">Verification Hash:</span><span className="value-yellow mono">{payment.paypack.verificationHash}</span></div>
                      <div className="paypack-row-yellow"><span className="label-yellow">Generated At:</span><span className="value-yellow">{new Date(payment.paypack.generatedAt).toLocaleString()}</span></div>
                      <div className="paypack-signers-yellow">
                        <span className="label-yellow">Required Signers:</span>
                        <div className="signers-list-yellow">
                          {payment.paypack.signers.map((signer, idx) => (
                            <span key={idx} className="signer-badge-yellow">{signer}</span>
                          ))}
                        </div>
                      </div>
                    </div>
                  </div>
                )}
              </div>
            )}
          </div>
        ))}
      </section>

      <footer className="yellow-footer">
        <p className="footer-statement-yellow">END OF INVESTEC PAYMENT YELLOWSCREEN — SOVEREIGN TREASURY v{data.sovereignVersion}</p>
        <p className="footer-disclaimer-yellow">
          Deep root traces and audit trails are LICK-signed, blockchain-anchored, and immutable.
          All payments verified through KoreNet Omega Ultra v7.7.7 sovereign settlement layer.
        </p>
        <p className="footer-legal-yellow">
          Investec Bank Limited | Reg No. 1969/004763/06 | Authorised Financial Services Provider
        </p>
      </footer>
    </div>
  );
};

export default InvestecPaymentYellowscreen;
