import React, { useState, useEffect } from 'react';
import './InvestecPaymentWhitescreen.css';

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

const InvestecPaymentWhitescreen: React.FC = () => {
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
      const resp = await fetch(`${apiBase}/v1/investec/payments/whitescreen`);
      if (resp.ok) {
        const json = await resp.json();
        setData(json);
        setError('');
      } else {
        setError('Investec payment whitescreen data unavailable — awaiting live rail connection.');
      }
    } catch {
      setError('Investec payment whitescreen data unavailable — awaiting live rail connection.');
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
      <div className="investec-white-loading">
        <div className="loading-spinner-white"></div>
        <p>Connecting to Investec Payment Rail...</p>
        <p className="loading-subtext-white">Establishing secure SWIFT gpi connection</p>
      </div>
    );
  }

  if (error || !data) {
    return (
      <div className="investec-white-error">
        <h2>Connection Status</h2>
        <p>{error}</p>
        <button onClick={loadPaymentData} className="retry-btn-white">Retry Connection</button>
      </div>
    );
  }

  return (
    <div className="investec-whitescreen-container">
      <header className="white-header">
        <div className="white-header-left">
          <div className="institution-badge-white">
            <span className="institution-logo-white">INVESTEC</span>
            <span className="institution-sub-white">Bank Limited — Payment Compliance</span>
          </div>
          <div className="screen-id-white">
            <span>{data.screenId}</span>
            <span className="bic-white">BIC: {data.institutionBic}</span>
          </div>
        </div>
        <div className="white-header-center">
          <h1>PAYMENT WHITESCREEN — COMPLIANCE DOCUMENTATION</h1>
          <div className="version-badge-white">PayPack v{data.sovereignVersion}</div>
          <div className="live-indicator-white">
            <span className="pulse-white"></span>
            <span>LIVE</span>
          </div>
        </div>
        <div className="white-header-right">
          <div className="timestamp-white">
            <span className="date-white">{currentTime.toLocaleDateString('en-ZA', {
              weekday: 'long', year: 'numeric', month: 'long', day: 'numeric'
            })}</span>
            <span className="time-white">{currentTime.toLocaleTimeString('en-ZA', {
              hour: '2-digit', minute: '2-digit', second: '2-digit', hour12: false
            })}</span>
          </div>
        </div>
      </header>

      <section className="white-summary-section">
        <div className="white-summary-card">
          <div className="summary-label-white">TOTAL PAYMENTS TO INVESTEC</div>
          <div className="summary-count-white">{data.totalPayments} Payments</div>
          <div className="summary-amount-white">{formatCurrency(data.totalAmount, data.totalCurrency)}</div>
          <div className="summary-meta-white">
            <span>Deep Root Traced</span>
            <span>LICK Signed</span>
            <span>T+0 Settlement</span>
          </div>
        </div>
      </section>

      <section className="white-payments-section">
        <h2 className="section-title-white">Payment Records — Deep Root Trace & Audit Trail</h2>
        {data.payments.map((payment) => (
          <div key={payment.paymentId} className="white-payment-card">
            <div className="payment-header-white" onClick={() => togglePayment(payment.paymentId)}>
              <div className="payment-id-group-white">
                <span className="payment-id-white">{payment.paymentId}</span>
                <span className="kore-id-white">KoreID: {payment.koreId}</span>
                <span className="uetr-white">UETR: {payment.uetr}</span>
              </div>
              <div className="payment-amount-group-white">
                <span className="payment-amount-white">{formatCurrency(payment.amount, payment.currency)}</span>
                <span className={`payment-status-white ${payment.status.toLowerCase()}`}>{payment.status}</span>
              </div>
            </div>

            <div className="payment-details-grid-white">
              <div className="detail-col-white">
                <div className="detail-row-white"><span className="label-white">Sender:</span><span className="value-white">{payment.senderName}</span></div>
                <div className="detail-row-white"><span className="label-white">Sender BIC:</span><span className="value-white">{payment.senderBic}</span></div>
                <div className="detail-row-white"><span className="label-white">Sender Account:</span><span className="value-white">{payment.senderAccount}</span></div>
              </div>
              <div className="detail-col-white">
                <div className="detail-row-white"><span className="label-white">Beneficiary:</span><span className="value-white">{payment.beneficiaryName}</span></div>
                <div className="detail-row-white"><span className="label-white">Beneficiary BIC:</span><span className="value-white">{payment.beneficiaryBic}</span></div>
                <div className="detail-row-white"><span className="label-white">Beneficiary Account:</span><span className="value-white">{payment.beneficiaryAccount}</span></div>
              </div>
              <div className="detail-col-white">
                <div className="detail-row-white"><span className="label-white">Payment Type:</span><span className="value-white">{payment.paymentType}</span></div>
                <div className="detail-row-white"><span className="label-white">Settlement:</span><span className="value-white">{payment.settlementType}</span></div>
                <div className="detail-row-white"><span className="label-white">Rail ID:</span><span className="value-white">{payment.railPaymentId}</span></div>
              </div>
            </div>

            {expandedPayment === payment.paymentId && (
              <div className="payment-expanded-white">
                <div className="tab-bar-white">
                  <button className={`tab-btn-white ${activeTab === 'trace' ? 'active' : ''}`} onClick={() => setActiveTab('trace')}>Deep Root Trace</button>
                  <button className={`tab-btn-white ${activeTab === 'audit' ? 'active' : ''}`} onClick={() => setActiveTab('audit')}>Audit Trail</button>
                  <button className={`tab-btn-white ${activeTab === 'paypack' ? 'active' : ''}`} onClick={() => setActiveTab('paypack')}>PayPack v7.7.7</button>
                </div>

                {activeTab === 'trace' && (
                  <div className="trace-panel-white">
                    <h3>Deep Root Trace Chain</h3>
                    <div className="trace-chain-white">
                      {payment.deepRootTrace.map((entry, idx) => (
                        <div key={entry.traceId} className={`trace-entry-white ${entry.status.toLowerCase()}`}>
                          <div className="trace-connector-white">
                            <span className="trace-dot-white"></span>
                            {idx < payment.deepRootTrace.length - 1 && <span className="trace-line-white"></span>}
                          </div>
                          <div className="trace-content-white">
                            <div className="trace-header-white">
                              <span className="trace-layer-white">{entry.layer}</span>
                              <span className={`trace-status-white ${entry.status.toLowerCase()}`}>{entry.status}</span>
                            </div>
                            <div className="trace-action-white">{entry.action}</div>
                            <div className="trace-meta-white">
                              <span>Node: {entry.nodeRef}</span>
                              <span>{new Date(entry.timestamp).toLocaleString()}</span>
                            </div>
                            <div className="trace-sig-white">LICK: {entry.lickSignature.substring(0, 24)}...</div>
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeTab === 'audit' && (
                  <div className="audit-panel-white">
                    <h3>Audit Trail — Immutable Event Log</h3>
                    <div className="audit-table-white">
                      <div className="audit-header-row-white">
                        <span>Event</span><span>Actor</span><span>Description</span><span>Timestamp</span><span>LICK Hash</span>
                      </div>
                      {payment.auditTrail.map((entry) => (
                        <div key={entry.eventId} className="audit-row-white">
                          <span className="audit-type-white">{entry.eventType}</span>
                          <span>{entry.actor}</span>
                          <span>{entry.description}</span>
                          <span>{new Date(entry.timestamp).toLocaleString()}</span>
                          <span className="audit-hash-white">{entry.lickHash.substring(0, 16)}...</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {activeTab === 'paypack' && (
                  <div className="paypack-panel-white">
                    <h3>PayPack v7.7.7 — Comprehensive Documentation</h3>
                    <div className="paypack-details-white">
                      <div className="paypack-row-white"><span className="label-white">PayPack ID:</span><span className="value-white">{payment.paypack.paypackId}</span></div>
                      <div className="paypack-row-white"><span className="label-white">Version:</span><span className="value-white">{payment.paypack.version}</span></div>
                      <div className="paypack-row-white"><span className="label-white">Verification Hash:</span><span className="value-white mono">{payment.paypack.verificationHash}</span></div>
                      <div className="paypack-row-white"><span className="label-white">Generated At:</span><span className="value-white">{new Date(payment.paypack.generatedAt).toLocaleString()}</span></div>
                      <div className="paypack-signers-white">
                        <span className="label-white">Required Signers:</span>
                        <div className="signers-list-white">
                          {payment.paypack.signers.map((signer, idx) => (
                            <span key={idx} className="signer-badge-white">{signer}</span>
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

      <footer className="white-footer">
        <p className="footer-statement-white">END OF INVESTEC PAYMENT WHITESCREEN — COMPLIANCE DOCUMENTATION v{data.sovereignVersion}</p>
        <p className="footer-disclaimer-white">
          Deep root traces and audit trails are LICK-signed, blockchain-anchored, and immutable.
          All payments verified through KoreNet Omega Ultra v7.7.7 sovereign settlement layer.
        </p>
        <p className="footer-legal-white">
          Investec Bank Limited | Reg No. 1969/004763/06 | Authorised Financial Services Provider
        </p>
      </footer>
    </div>
  );
};

export default InvestecPaymentWhitescreen;
