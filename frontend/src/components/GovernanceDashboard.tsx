import React, { useState } from 'react';
import './GovernanceDashboard.css';

interface GovernanceDashboardProps {
  user: any;
}

const TABS = [
  { id: 'security', label: 'Security Enforcement', icon: '🛡️' },
  { id: 'credentials', label: 'Credential Lifecycle', icon: '🔑' },
  { id: 'risk', label: 'Risk Engine', icon: '⚖️' },
  { id: 'threats', label: 'Threat Defense', icon: '🚨' },
  { id: 'compliance', label: 'Compliance', icon: '📋' },
  { id: 'orchestration', label: 'Orchestration', icon: '🎯' },
  { id: 'governance', label: 'Audit & Governance', icon: '📜' },
  { id: 'reliability', label: 'Reliability', icon: '🔒' },
  { id: 'optimization', label: 'Optimization', icon: '⚡' },
  { id: 'validation', label: 'Validation Gate', icon: '✓' },
];

const GovernanceDashboard: React.FC<GovernanceDashboardProps> = ({ user }) => {
  const [activeTab, setActiveTab] = useState('security');

  const renderSecurityTab = () => (
    <div className="gov-panel">
      <h3>Zero Trust Security Enforcement</h3>
      <div className="gov-grid">
        <div className="gov-card">
          <div className="gov-card-header">Continuous Authentication</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Re-auth Interval</span><span className="gov-stat-value">15 min</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Session Validation</span><span className="gov-stat-value active">Active</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Token Rotation</span><span className="gov-stat-value active">Enabled</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Behavioral Monitoring</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Login Anomalies</span><span className="gov-stat-value">0</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Privilege Anomalies</span><span className="gov-stat-value">0</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Baseline Status</span><span className="gov-stat-value active">Calibrated</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Device & Geo</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Device Fingerprinting</span><span className="gov-stat-value active">Active</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Geo Velocity Check</span><span className="gov-stat-value active">Enabled</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Max Velocity</span><span className="gov-stat-value">900 km/h</span></div>
          </div>
        </div>
      </div>
    </div>
  );

  const renderCredentialsTab = () => (
    <div className="gov-panel">
      <h3>Credential Lifecycle Management</h3>
      <div className="gov-grid">
        <div className="gov-card">
          <div className="gov-card-header">Rotation Schedule</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">JWT Rotation</span><span className="gov-stat-value">90 days</span></div>
            <div className="gov-stat"><span className="gov-stat-label">mTLS Rotation</span><span className="gov-stat-value">365 days</span></div>
            <div className="gov-stat"><span className="gov-stat-label">LICK Key Rotation</span><span className="gov-stat-value">180 days</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Revocation Status</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Active Credentials</span><span className="gov-stat-value">0</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Revoked (30d)</span><span className="gov-stat-value">0</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Anomaly Revocations</span><span className="gov-stat-value">0</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Expiry Management</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Expiring (7d)</span><span className="gov-stat-value">0</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Expiring (30d)</span><span className="gov-stat-value">0</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Auto-Renew</span><span className="gov-stat-value active">Enabled</span></div>
          </div>
        </div>
      </div>
    </div>
  );

  const renderRiskTab = () => (
    <div className="gov-panel">
      <h3>Risk Assessment Engine</h3>
      <div className="gov-grid">
        <div className="gov-card wide">
          <div className="gov-card-header">Risk Factors (Weighted)</div>
          <div className="gov-card-body">
            <div className="gov-factor"><span>Jurisdiction</span><div className="gov-bar"><div className="gov-bar-fill" style={{width: '25%'}}></div></div><span>25%</span></div>
            <div className="gov-factor"><span>Behavior</span><div className="gov-bar"><div className="gov-bar-fill" style={{width: '20%'}}></div></div><span>20%</span></div>
            <div className="gov-factor"><span>Anomalies</span><div className="gov-bar"><div className="gov-bar-fill" style={{width: '20%'}}></div></div><span>20%</span></div>
            <div className="gov-factor"><span>Documents</span><div className="gov-bar"><div className="gov-bar-fill" style={{width: '20%'}}></div></div><span>20%</span></div>
            <div className="gov-factor"><span>IP Reputation</span><div className="gov-bar"><div className="gov-bar-fill" style={{width: '15%'}}></div></div><span>15%</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Decision Thresholds</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Auto Approve</span><span className="gov-stat-value">&ge; 80</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Manual Review</span><span className="gov-stat-value">50-79</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Auto Reject</span><span className="gov-stat-value">&lt; 50</span></div>
          </div>
        </div>
      </div>
    </div>
  );

  const renderThreatsTab = () => (
    <div className="gov-panel">
      <h3>Threat Defense Layer</h3>
      <div className="gov-grid">
        <div className="gov-card">
          <div className="gov-card-header">WAF & Rate Limiting</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">WAF Status</span><span className="gov-stat-value active">Active</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Rate Limit</span><span className="gov-stat-value">1000 req/min</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Blocked (24h)</span><span className="gov-stat-value">0</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Replay & Signature</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Replay Detection</span><span className="gov-stat-value active">Active</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Payload Signing</span><span className="gov-stat-value active">HMAC-SHA256</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Nonce Validation</span><span className="gov-stat-value active">Enabled</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Circuit Breakers</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Status</span><span className="gov-stat-value active">Closed</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Trip Threshold</span><span className="gov-stat-value">Critical severity</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Trips (24h)</span><span className="gov-stat-value">0</span></div>
          </div>
        </div>
      </div>
    </div>
  );

  const renderComplianceTab = () => (
    <div className="gov-panel">
      <h3>Compliance Frameworks</h3>
      <div className="gov-grid">
        {['SOC2', 'ISO27001', 'PCI', 'BANKING'].map(fw => (
          <div className="gov-card" key={fw}>
            <div className="gov-card-header">{fw}</div>
            <div className="gov-card-body">
              <div className="gov-stat"><span className="gov-stat-label">Controls</span><span className="gov-stat-value">Mapped</span></div>
              <div className="gov-stat"><span className="gov-stat-label">Status</span><span className="gov-stat-value active">Active</span></div>
              <div className="gov-stat"><span className="gov-stat-label">Cross-Mapped</span><span className="gov-stat-value active">Yes</span></div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );

  const renderOrchestrationTab = () => (
    <div className="gov-panel">
      <h3>Central Orchestration Layer</h3>
      <div className="gov-grid">
        {['Provisioning', 'Approvals', 'Rails Sync', 'Monitoring', 'Module Lifecycle'].map(wf => (
          <div className="gov-card" key={wf}>
            <div className="gov-card-header">{wf}</div>
            <div className="gov-card-body">
              <div className="gov-stat"><span className="gov-stat-label">Status</span><span className="gov-stat-value active">Active</span></div>
              <div className="gov-stat"><span className="gov-stat-label">Active Workflows</span><span className="gov-stat-value">0</span></div>
              <div className="gov-stat"><span className="gov-stat-label">Failed (24h)</span><span className="gov-stat-value">0</span></div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );

  const renderGovernanceTab = () => (
    <div className="gov-panel">
      <h3>Audit & Governance</h3>
      <div className="gov-grid">
        <div className="gov-card wide">
          <div className="gov-card-header">Immutable Audit Log</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Retention</span><span className="gov-stat-value">7 years (2555 days)</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Integrity Chain</span><span className="gov-stat-value active">SHA-256 Linked</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Immutability</span><span className="gov-stat-value active">Enforced</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Attribution</span><span className="gov-stat-value active">Actor + IP + UA</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Log Statistics</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Total Entries</span><span className="gov-stat-value">0</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Today</span><span className="gov-stat-value">0</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Integrity Status</span><span className="gov-stat-value active">Valid</span></div>
          </div>
        </div>
        <div className="gov-card wide emergency-payroll-governance">
          <div className="gov-card-header">KORS.GoLive Emergency Payroll Gate</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">State</span><span className="gov-stat-value active">ARMED – NON-EXECUTING</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Execution</span><span className="gov-stat-value failed">Disabled</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Runbooks</span><span className="gov-stat-value">2 registered, disabled</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Envelope Use</span><span className="gov-stat-value">Single-use, intent only</span></div>
          </div>
        </div>
        <div className="gov-card emergency-payroll-governance">
          <div className="gov-card-header">Required Human Gate</div>
          <div className="gov-card-body">
            <div className="gov-check"><span className="gov-check-icon passed">✓</span><span>Human Ops authority required</span></div>
            <div className="gov-check"><span className="gov-check-icon passed">✓</span><span>CFO approval required</span></div>
            <div className="gov-check"><span className="gov-check-icon passed">✓</span><span>CEO approval required</span></div>
          </div>
        </div>
        <div className="gov-card emergency-payroll-governance">
          <div className="gov-card-header">Fail-Closed Evidence</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Pay Pack</span><span className="gov-stat-value active">v7.7.7 required</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Evidence Hash</span><span className="gov-stat-value active">Audit anchored</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Ops Queue</span><span className="gov-stat-value pending">Observe only</span></div>
          </div>
        </div>
      </div>
    </div>
  );

  const renderReliabilityTab = () => (
    <div className="gov-panel">
      <h3>Reliability Guarantees</h3>
      <div className="gov-grid">
        <div className="gov-card">
          <div className="gov-card-header">Zero Data Loss</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Event Recording</span><span className="gov-stat-value active">Active</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Idempotency</span><span className="gov-stat-value active">Enforced</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Data Loss Events</span><span className="gov-stat-value">0</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Deterministic Replay</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Replay Engine</span><span className="gov-stat-value active">Ready</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Events Replayed</span><span className="gov-stat-value">0</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Traceability</span><span className="gov-stat-value active">Full</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Failover</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Failover Routing</span><span className="gov-stat-value active">Configured</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Recovery Mode</span><span className="gov-stat-value active">Auto</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Failover Tests</span><span className="gov-stat-value">0</span></div>
          </div>
        </div>
      </div>
    </div>
  );

  const renderOptimizationTab = () => (
    <div className="gov-panel">
      <h3>Continuous Optimization Engine</h3>
      <div className="gov-grid">
        <div className="gov-card">
          <div className="gov-card-header">Bottleneck Detection</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Analysis Status</span><span className="gov-stat-value active">Running</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Bottlenecks Found</span><span className="gov-stat-value">0</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Last Scan</span><span className="gov-stat-value">Just now</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Routing Optimization</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Optimal Routes</span><span className="gov-stat-value active">Calculated</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Efficiency</span><span className="gov-stat-value">100%</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Recommendations</span><span className="gov-stat-value">0</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Congestion Forecast</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Next Hour</span><span className="gov-stat-value active">Normal</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Next 24h</span><span className="gov-stat-value active">Normal</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Next 7d</span><span className="gov-stat-value active">Normal</span></div>
          </div>
        </div>
      </div>
    </div>
  );

  const renderValidationTab = () => (
    <div className="gov-panel">
      <h3>Production Validation Gate</h3>
      <div className="gov-grid">
        <div className="gov-card wide">
          <div className="gov-card-header">Readiness Checks</div>
          <div className="gov-card-body">
            <div className="gov-check"><span className="gov-check-icon pending">○</span><span>Monitoring Live</span></div>
            <div className="gov-check"><span className="gov-check-icon pending">○</span><span>Logs Verified</span></div>
            <div className="gov-check"><span className="gov-check-icon pending">○</span><span>Security Active</span></div>
            <div className="gov-check"><span className="gov-check-icon pending">○</span><span>Rails Validated</span></div>
            <div className="gov-check"><span className="gov-check-icon pending">○</span><span>Failover Tested</span></div>
            <div className="gov-check"><span className="gov-check-icon pending">○</span><span>Reporting Active</span></div>
          </div>
        </div>
        <div className="gov-card">
          <div className="gov-card-header">Gate Status</div>
          <div className="gov-card-body">
            <div className="gov-stat"><span className="gov-stat-label">Overall</span><span className="gov-stat-value pending">Pending Validation</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Last Run</span><span className="gov-stat-value">Never</span></div>
            <div className="gov-stat"><span className="gov-stat-label">Blockers</span><span className="gov-stat-value">6</span></div>
          </div>
        </div>
      </div>
    </div>
  );

  const renderTabContent = () => {
    switch (activeTab) {
      case 'security': return renderSecurityTab();
      case 'credentials': return renderCredentialsTab();
      case 'risk': return renderRiskTab();
      case 'threats': return renderThreatsTab();
      case 'compliance': return renderComplianceTab();
      case 'orchestration': return renderOrchestrationTab();
      case 'governance': return renderGovernanceTab();
      case 'reliability': return renderReliabilityTab();
      case 'optimization': return renderOptimizationTab();
      case 'validation': return renderValidationTab();
      default: return renderSecurityTab();
    }
  };

  return (
    <div className="governance-dashboard">
      <div className="gov-header">
        <h2>Governance & Hardening Dashboard</h2>
        <span className="gov-version">v7.7.7</span>
      </div>
      <div className="gov-tabs">
        {TABS.map(tab => (
          <button
            key={tab.id}
            className={`gov-tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            <span className="gov-tab-icon">{tab.icon}</span>
            <span className="gov-tab-label">{tab.label}</span>
          </button>
        ))}
      </div>
      <div className="gov-content">
        {renderTabContent()}
      </div>
    </div>
  );
};

export default GovernanceDashboard;
