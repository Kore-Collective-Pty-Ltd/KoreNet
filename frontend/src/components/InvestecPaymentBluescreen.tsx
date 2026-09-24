import React, { useState, useEffect } from 'react';
import './InvestecPaymentBluescreen.css';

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

const InvestecPaymentBluescreen: React.FC = () => {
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
      const resp = await fetch(`${apiBase}/v1/investec/payments/bluescreen`);
      if (resp.ok) {
        const json = await resp.json();
        setData(json);
        setError('');
      } else {
        setError('Investec payment bluescreen data unavailable — awaiting live rail connection.');
      }
    } catch {
      setError('Investec payment bluescreen data unavailable — awaiting live rail connection.');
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
      <div className="investec-blue-loading">
        <div className="loading-spinner-blue"></div>
        <p>Connecting to Investec Payment Rail...</p>
        <p className="loading-subtext">Establishing secure SWIFT gpi connection</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="investec-blue-error">
        <h2>Connection Status</h2>
        <p>{error}</p>
        <button onClick={loadPaymentData} className="retry-btn-blue">
          Retry Connection
        </button>
      </div>
    );
  }

  return (
    <div className="investec-bluescreen-container">
      <header className="blue-header">
        <div className="blue-header-left">
          <div className="institution-badge-blue">
            <span className="institution-logo-blue">INVESTEC</span>
            <span className="institution-sub-blue">Bank Limited — Payment Operations</span>
          </div>
          <div className="screen-id-blue">
            <span>{data.screenId}</span>
            <span className="bic-blue">BIC: {data.institutionBic}</span>
          </div>
        </div>
        <div className="blue-header-center">
          <h1>PAYMENT BLUESCREEN — SOVEREIGN OPERATIONS</h1>
          <div className="version-badge-blue">PayPack v{data.sovereignVersion}</div>
          <div className="live-indicator-blue">
            <span className="pulse-blue"></span>
            <span>LIVE</span>
          </div>
        </div>
        <div className="blue-header-right">
          <div className="timestamp-blue">
            <span className="date-blue">{currentTime.toLocaleDateString('en-ZA', {
              weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
            })}</span>
            <span className="time-blue">{currentTime.toLocaleTimeString('en-ZA', {
              hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false
            })}</span>
          </div>
        </div>
      </header>

      <section className="blue-summary-section">
        <div className="blue-summary-card">
          <div className="summary-label-blue">TOTAL PAYMENTS TO INVESTEC</div>
          <div className="summary-count-blue">{data.totalPayments} Payments</div>
          <div className="summary-amount-blue">{formatCurrency(data.totalAmount, data.totalCurrency)}</div>
          <div className="summary-meta-blue">
            <span>Deep Root Traced</span>
            <span>LICK Signed</span>
            <span>T+0 Settlement</span>
          </div>
        </div>
      </section>

      <section className="blue-payments-section">
        <h2 className="section-title-blue">Payment Records — Deep Root Trace & Audit Trail</h2>
        {data.payments.map((payment) => (
          <div key={payment.paymentId} className="blue-payment-card">
            <div className="payment-header-blue" onClick={() => togglePayment(payment.paymentId)}>
              <div className="payment-id-group-blue">
                <span className="payment-id-blue">{payment.paymentId}</span>
                <span className="kore-id-blue">KoreID: {payment.koreId}</span>
                <span className="uetr-blue">UETR: {payment.uetr}</span>
              </div>
              <div className="payment-amount-group-blue">
                <span className="payment-amount-blue">{formatCurrency(payment.amount, payment.currency)}</span>
                <span className={`payment-status-blue ${payment.status.toLowerCase()}`}>{payment.status}</span>
              </div>
            </div>

            <div className="payment-details-grid-blue">
              <div className="detail-col-blue">
                <div className="detail-row-blue">
                  <span className="label-blue">Sender:</span>
                  <span className="value-blue">{payment.senderName}</span>
                </div>
                <div className="detail-row-blue">
                  <span className="label-blue">Sender BIC:</span>
                  <span className="value-blue">{payment.senderBic}</span>
                </div>
                <div className="detail-row-blue">
                  <span className="label-blue">Sender Account:</span>
                  <span className="value-blue">{payment.senderAccount}</span>
                </div>
              </div>
              <div className="detail-col-blue">
                <div className="detail-row-blue">
                  <span className="label-blue">Beneficiary:</span>
                  <span className="value-blue">{payment.beneficiaryName}</span>
                </div>
                <div className="detail-row-blue">
                  <span className="label-blue">Beneficiary BIC:</span>
                  <span className="value-blue">{payment.beneficiaryBic}</span>
                </div>
                <div className="detail-row-blue">
                  <span className="label-blue">Beneficiary Account:</span>
                  <span className="value-blue">{payment.beneficiaryAccount}</span>
                </div>
              </div>
              <div className="detail-col-blue">
                <div className="detail-row-blue">
                  <span className="label-blue">Payment Type:</span>
                  <span className="value-blue">{payment.paymentType}</span>
                </div>
                <div className="detail-row-blue">
                  <span className="label-blue">Settlement:</span>
                  <span className="value-blue">{payment.settlementType}</span>
                </div>
                <div className="detail-row-blue">
                  <span className="label-blue">Rail ID:</span>
                  <span className="value-blue">{payment.railPaymentId}</span>
                </div>
              </div>
            </div>

            {expandedPayment === payment.paymentId && (
              <div className="payment-expanded-blue">
                <div className="tab-bar-blue">
                  <button
                    className={`tab-btn-blue ${activeTab === 'trace' ? 'active' : ''}`}
                    onClick={() => setActiveTab('trace')}
                  >Deep Root Trace</button>
                  <button
                    className={`tab-btn-blue ${activeTab === 'audit' ? 'active' : ''}`}
                    onClick={() => setActiveTab('audit')}
                  >Audit Trail</button>
                  <button
                    className={`tab-btn-blue ${activeTab === 'paypack' ? 'active' : ''}`}
                    onClick={() => setActiveTab('paypack')}
                  >PayPack v7.7.7</button>
                </div>

                {activeTab === 'trace' && (
                  <div className="trace-panel-blue">
                    <h3>Deep Root Trace Chain</h3>
                    <div className="trace-chain-blue">
                      {payment.deepRootTrace.map((entry, idx) => (
                        <div key={entry.traceId} className={`trace-entry-blue ${entry.status.toLowerCase()}`}>
                          <div className="trace-connector-blue">
                            <span className="trace-dot-blue"></span>
                            {idx < payment.deepRootTrace.length - 1 && <span className="trace-line-blue"></span>}
                          </div>
                          <div className="trace-content-blue">
                            <div className="trace-header-blue">
                              <span className="trace-layer-blue">{entry.layer}</span>
                              <span className={`trace-status-blue ${entry.status.toLowerCase()}`}>{entry.status}</span>
                            </div>
                            <div className="trace-action-blue">{entry.action}</div>
                            <div className="trace-meta-blue">
                              <span>Node: {entry.nodeRef}</span>
                              <span>{new Date(entry.timestamp).toLocaleString()}</span>
                            </div>
                            <div className="trace-sig-blue">LICK: {entry.lickSignature.substring(0, 24)}...</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeTab === 'audit' && (
                  <div className="audit-panel-blue">
                    <h3>Audit Trail — Immutable Event Log</h3>
                    <div className="audit-table-blue">
                      <div className="audit-header-row-blue">
                        <span>Event</span>
                        <span>Actor</span>
                        <span>Description</span>
                        <span>Timestamp</span>
                        <span>LICK Hash</span>
                      </div>
                      {payment.auditTrail.map((entry) => (
                        <div key={entry.eventId} className="audit-row-blue">
                          <span className="audit-type-blue">{entry.eventType}</span>
                          <span>{entry.actor}</span>
                          <span>{entry.description}</span>
                          <span>{new Date(entry.timestamp).toLocaleString()}</span>
                          <span className="audit-hash-blue">{entry.lickHash.substring(0, 16)}...</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeTab === 'paypack' && (
                  <div className="paypack-panel-blue">
                    <h3>PayPack v7.7.7 — Comprehensive Documentation</h3>
                    <div className="paypack-details-blue">
                      <div className="paypack-row-blue">
                        <span className="label-blue">PayPack ID:</span>
                        <span className="value-blue">{payment.paypack.paypackId}</span>
                      </div>
                      <div className="paypack-row-blue">
                        <span className="label-blue">Version:</span>
                        <span className="value-blue">{payment.paypack.version}</span>
                      </div>
                      <div className="paypack-row-blue">
                        <span className="label-blue">Verification Hash:</span>
                        <span className="value-blue mono">{payment.paypack.verificationHash}</span>
                      </div>
                      <div className="paypack-row-blue">
                        <span className="label-blue">Generated At:</span>
                        <span className="value-blue">{new Date(payment.paypack.generatedAt).toLocaleString()}</span>
                      </div>
                      <div className="paypack-signers-blue">
                        <span className="label-blue">Required Signers:</span>
                        <div className="signers-list-blue">
                          {payment.paypack.signers.map((signer, idx) => (
                            <span key={idx} className="signer-badge-blue">{signer}</span>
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

      <footer className="blue-footer">
        <p className="footer-statement-blue">END OF INVESTEC PAYMENT BLUESCREEN — SOVEREIGN OPERATIONS v{data.sovereignVersion}</p>
        <p className="footer-disclaimer-blue">
          Deep root traces and audit trails are LICK-signed, blockchain-anchored, and immutable.
          All payments verified through KoreNet Omega Ultra v7.7.7 sovereign settlement layer.
        </p>
        <p className="footer-legal-blue">
          Investec Bank Limited | Reg No. 1969/004763/06 | Authorised Financial Services Provider
        </p>
      </footer>
    </div>
  );
};

export default InvestecPaymentBluescreen;
