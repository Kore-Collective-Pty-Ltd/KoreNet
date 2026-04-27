import React, { useState, useEffect } from 'react';
import './InvestecPaymentBlackscreen.css';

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

const InvestecPaymentBlackscreen: React.FC = () => {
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
      const resp = await fetch(`${apiBase}/v1/investec/payments/blackscreen`);
      if (resp.ok) {
        const json = await resp.json();
        setData(json);
        setError('');
      } else {
        setError('Investec payment blackscreen data unavailable — awaiting live rail connection.');
      }
    } catch {
      setError('Investec payment blackscreen data unavailable — awaiting live rail connection.');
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
      <div className="investec-black-loading">
        <div className="loading-spinner-black"></div>
        <p>Connecting to Investec Payment Rail...</p>
        <p className="loading-subtext-black">Establishing secure terminal connection</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="investec-black-error">
        <h2>Connection Status</h2>
        <p>{error}</p>
        <button onClick={loadPaymentData} className="retry-btn-black">Retry Connection</button>
      </div>
    );
  }

  return (
    <div className="investec-payment-blackscreen-container">
      <header className="black-header">
        <div className="black-header-left">
          <div className="institution-badge-black">
            <span className="institution-logo-black">INVESTEC</span>
            <span className="institution-sub-black">Bank Limited — Terminal Operations</span>
          </div>
          <div className="screen-id-black">
            <span>{data.screenId}</span>
            <span className="bic-black">BIC: {data.institutionBic}</span>
          </div>
        </div>
        <div className="black-header-center">
          <h1>PAYMENT BLACKSCREEN — TERMINAL OPERATIONS</h1>
          <div className="version-badge-black">PayPack v{data.sovereignVersion}</div>
          <div className="live-indicator-black">
            <span className="pulse-black"></span>
            <span>LIVE</span>
          </div>
        </div>
        <div className="black-header-right">
          <div className="timestamp-black">
            <span className="date-black">{currentTime.toLocaleDateString('en-ZA', {
              weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
            })}</span>
            <span className="time-black">{currentTime.toLocaleTimeString('en-ZA', {
              hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false
            })}</span>
          </div>
        </div>
      </header>

      <section className="black-summary-section">
        <div className="black-summary-card">
          <div className="summary-label-black">TERMINAL — INVESTEC PAYMENTS</div>
          <div className="summary-count-black">{data.totalPayments} Payments</div>
          <div className="summary-amount-black">{formatCurrency(data.totalAmount, data.totalCurrency)}</div>
          <div className="summary-meta-black">
            <span>Deep Root Traced</span>
            <span>LICK Signed</span>
            <span>T+0 Settlement</span>
          </div>
        </div>
      </section>

      <section className="black-payments-section">
        <h2 className="section-title-black">Payment Records — Deep Root Trace & Audit Trail</h2>
        {data.payments.map((payment) => (
          <div key={payment.paymentId} className="black-payment-card">
            <div className="payment-header-black" onClick={() => togglePayment(payment.paymentId)}>
              <div className="payment-id-group-black">
                <span className="payment-id-black">{payment.paymentId}</span>
                <span className="kore-id-black">KoreID: {payment.koreId}</span>
                <span className="uetr-black">UETR: {payment.uetr}</span>
              </div>
              <div className="payment-amount-group-black">
                <span className="payment-amount-black">{formatCurrency(payment.amount, payment.currency)}</span>
                <span className={`payment-status-black ${payment.status.toLowerCase()}`}>{payment.status}</span>
              </div>
            </div>

            <div className="payment-details-grid-black">
              <div className="detail-col-black">
                <div className="detail-row-black"><span className="label-black">Sender:</span><span className="value-black">{payment.senderName}</span></div>
                <div className="detail-row-black"><span className="label-black">Sender BIC:</span><span className="value-black">{payment.senderBic}</span></div>
                <div className="detail-row-black"><span className="label-black">Sender Account:</span><span className="value-black">{payment.senderAccount}</span></div>
              </div>
              <div className="detail-col-black">
                <div className="detail-row-black"><span className="label-black">Beneficiary:</span><span className="value-black">{payment.beneficiaryName}</span></div>
                <div className="detail-row-black"><span className="label-black">Beneficiary BIC:</span><span className="value-black">{payment.beneficiaryBic}</span></div>
                <div className="detail-row-black"><span className="label-black">Beneficiary Account:</span><span className="value-black">{payment.beneficiaryAccount}</span></div>
              </div>
              <div className="detail-col-black">
                <div className="detail-row-black"><span className="label-black">Payment Type:</span><span className="value-black">{payment.paymentType}</span></div>
                <div className="detail-row-black"><span className="label-black">Settlement:</span><span className="value-black">{payment.settlementType}</span></div>
                <div className="detail-row-black"><span className="label-black">Rail ID:</span><span className="value-black">{payment.railPaymentId}</span></div>
              </div>
            </div>

            {expandedPayment === payment.paymentId && (
              <div className="payment-expanded-black">
                <div className="tab-bar-black">
                  <button className={`tab-btn-black ${activeTab === 'trace' ? 'active' : ''}`} onClick={() => setActiveTab('trace')}>Deep Root Trace</button>
                  <button className={`tab-btn-black ${activeTab === 'audit' ? 'active' : ''}`} onClick={() => setActiveTab('audit')}>Audit Trail</button>
                  <button className={`tab-btn-black ${activeTab === 'paypack' ? 'active' : ''}`} onClick={() => setActiveTab('paypack')}>PayPack v7.7.7</button>
                </div>

                {activeTab === 'trace' && (
                  <div className="trace-panel-black">
                    <h3>Deep Root Trace Chain</h3>
                    <div className="trace-chain-black">
                      {payment.deepRootTrace.map((entry, idx) => (
                        <div key={entry.traceId} className={`trace-entry-black ${entry.status.toLowerCase()}`}>
                          <div className="trace-connector-black">
                            <span className="trace-dot-black"></span>
                            {idx < payment.deepRootTrace.length - 1 && <span className="trace-line-black"></span>}
                          </div>
                          <div className="trace-content-black">
                            <div className="trace-header-black">
                              <span className="trace-layer-black">{entry.layer}</span>
                              <span className={`trace-status-black ${entry.status.toLowerCase()}`}>{entry.status}</span>
                            </div>
                            <div className="trace-action-black">{entry.action}</div>
                            <div className="trace-meta-black">
                              <span>Node: {entry.nodeRef}</span>
                              <span>{new Date(entry.timestamp).toLocaleString()}</span>
                            </div>
                            <div className="trace-sig-black">LICK: {entry.lickSignature.substring(0, 24)}...</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeTab === 'audit' && (
                  <div className="audit-panel-black">
                    <h3>Audit Trail — Immutable Event Log</h3>
                    <div className="audit-table-black">
                      <div className="audit-header-row-black">
                        <span>Event</span><span>Actor</span><span>Description</span><span>Timestamp</span><span>LICK Hash</span>
                      </div>
                      {payment.auditTrail.map((entry) => (
                        <div key={entry.eventId} className="audit-row-black">
                          <span className="audit-type-black">{entry.eventType}</span>
                          <span>{entry.actor}</span>
                          <span>{entry.description}</span>
                          <span>{new Date(entry.timestamp).toLocaleString()}</span>
                          <span className="audit-hash-black">{entry.lickHash.substring(0, 16)}...</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeTab === 'paypack' && (
                  <div className="paypack-panel-black">
                    <h3>PayPack v7.7.7 — Comprehensive Documentation</h3>
                    <div className="paypack-details-black">
                      <div className="paypack-row-black"><span className="label-black">PayPack ID:</span><span className="value-black">{payment.paypack.paypackId}</span></div>
                      <div className="paypack-row-black"><span className="label-black">Version:</span><span className="value-black">{payment.paypack.version}</span></div>
                      <div className="paypack-row-black"><span className="label-black">Verification Hash:</span><span className="value-black mono">{payment.paypack.verificationHash}</span></div>
                      <div className="paypack-row-black"><span className="label-black">Generated At:</span><span className="value-black">{new Date(payment.paypack.generatedAt).toLocaleString()}</span></div>
                      <div className="paypack-signers-black">
                        <span className="label-black">Required Signers:</span>
                        <div className="signers-list-black">
                          {payment.paypack.signers.map((signer, idx) => (
                            <span key={idx} className="signer-badge-black">{signer}</span>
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

      <footer className="black-footer">
        <p className="footer-statement-black">END OF INVESTEC PAYMENT BLACKSCREEN — TERMINAL OPERATIONS v{data.sovereignVersion}</p>
        <p className="footer-disclaimer-black">
          Deep root traces and audit trails are LICK-signed, blockchain-anchored, and immutable.
          All payments verified through KoreNet Omega Ultra v7.7.7 sovereign settlement layer.
        </p>
        <p className="footer-legal-black">
          Investec Bank Limited | Reg No. 1969/004763/06 | Authorised Financial Services Provider
        </p>
      </footer>
    </div>
  );
};

export default InvestecPaymentBlackscreen;
