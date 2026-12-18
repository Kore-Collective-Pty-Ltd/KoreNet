import React, { useState } from 'react';
import './CorePlatformDashboard.css';

interface Props {
  user: { token: string; email: string; username: string; isVIP: boolean; permissions: string[] };
}

type PlatformTab = 'tenants' | 'identity' | 'rails' | 'settlement' | 'governance' | 'modules' | 'reporting' | 'sentinel-chat' | 'sre' | 'maturity';

const API_BASE = process.env.REACT_APP_API_URL || 'https://api.korenet.cloud';

async function apiFetch(path: string, token: string, options?: RequestInit) {
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${token}`,
        ...(options?.headers || {}),
      },
    });
    if (!res.ok) throw new Error(`API error: ${res.status}`);
    return res.json();
  } catch (err) {
    console.error(`API call failed: ${path}`, err);
    throw err;
  }
}

export default function CorePlatformDashboard({ user }: Props) {
  const [activeTab, setActiveTab] = useState<PlatformTab>('tenants');
  const [loading, setLoading] = useState(false);
  const [result, setResult] = useState<string>('');
  const [formData, setFormData] = useState<Record<string, string>>({});

  const updateField = (key: string, value: string) => {
    setFormData(prev => ({ ...prev, [key]: value }));
  };

  const submitAction = async (method: string, path: string, body?: Record<string, unknown>) => {
    setLoading(true);
    setResult('');
    try {
      const options: RequestInit = { method };
      if (body) options.body = JSON.stringify(body);
      const data = await apiFetch(path, user.token, options);
      setResult(JSON.stringify(data, null, 2));
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Unknown error';
      setResult(`Error: ${message}`);
    } finally {
      setLoading(false);
    }
  };

  const tabs: { key: PlatformTab; label: string }[] = [
    { key: 'tenants', label: 'Tenant Provisioning' },
    { key: 'identity', label: 'Identity' },
    { key: 'rails', label: 'Rails' },
    { key: 'settlement', label: 'Settlement' },
    { key: 'governance', label: 'Governance' },
    { key: 'modules', label: 'Modules' },
    { key: 'reporting', label: 'Reporting' },
    { key: 'sentinel-chat', label: 'Sentinel Chat' },
    { key: 'sre', label: 'SRE' },
    { key: 'maturity', label: 'Maturity' },
  ];

  const renderTabContent = () => {
    switch (activeTab) {
      case 'tenants':
        return (
          <div className="tab-content">
            <h3>Tenant Provisioning Engine</h3>
            <p>Provision new tenant domains, directory entries, and onboarding portals.</p>
            <div className="form-group">
              <label>Application ID</label>
              <input value={formData.applicationId || ''} onChange={e => updateField('applicationId', e.target.value)} placeholder="APP-..." />
            </div>
            <div className="form-group">
              <label>Bank Slug</label>
              <input value={formData.bankSlug || ''} onChange={e => updateField('bankSlug', e.target.value)} placeholder="e.g. acme-bank" />
            </div>
            <div className="action-row">
              <button onClick={() => submitAction('POST', '/api/tenant-provisioning/provision', { applicationId: formData.applicationId, bankSlug: formData.bankSlug })} disabled={loading}>
                Provision Tenant
              </button>
              <button onClick={() => submitAction('GET', '/api/tenant-provisioning/tenants')} disabled={loading}>
                List Tenants
              </button>
            </div>
          </div>
        );

      case 'identity':
        return (
          <div className="tab-content">
            <h3>Identity & Credentials</h3>
            <p>Issue JWT tokens, mTLS certificates, LICK signatures, and manage MFA.</p>
            <div className="form-group">
              <label>Tenant ID</label>
              <input value={formData.tenantId || ''} onChange={e => updateField('tenantId', e.target.value)} placeholder="TNT-..." />
            </div>
            <div className="form-group">
              <label>Admin Email</label>
              <input value={formData.adminEmail || ''} onChange={e => updateField('adminEmail', e.target.value)} placeholder="admin@korenet.vip" />
            </div>
            <div className="action-row">
              <button onClick={() => submitAction('POST', '/api/tenant-identity/credentials', { tenantId: formData.tenantId, adminEmail: formData.adminEmail, adminName: 'Admin', tokenDuration: 'OneWeek', enableMfa: true, enableDeviceTrust: true })} disabled={loading}>
                Issue Credentials
              </button>
            </div>
          </div>
        );

      case 'rails':
        return (
          <div className="tab-content">
            <h3>Rails Framework</h3>
            <p>Provision and manage API, MQ, file, and host-to-host rails with sync capabilities.</p>
            <div className="form-group">
              <label>Tenant ID</label>
              <input value={formData.tenantId || ''} onChange={e => updateField('tenantId', e.target.value)} placeholder="TNT-..." />
            </div>
            <div className="form-group">
              <label>Rail Type</label>
              <select value={formData.railType || ''} onChange={e => updateField('railType', e.target.value)}>
                <option value="">Select...</option>
                <option value="api">API Rail</option>
                <option value="mq">MQ Rail</option>
                <option value="file">File Rail</option>
                <option value="host_to_host">Host-to-Host Rail</option>
              </select>
            </div>
            <div className="form-group">
              <label>Rail Name</label>
              <input value={formData.railName || ''} onChange={e => updateField('railName', e.target.value)} placeholder="e.g. swift-api-rail" />
            </div>
            <div className="action-row">
              <button onClick={() => submitAction('POST', '/api/rails/provision', { tenantId: formData.tenantId, railType: formData.railType, railName: formData.railName })} disabled={loading}>
                Provision Rail
              </button>
              <button onClick={() => submitAction('GET', `/api/rails/tenant/${formData.tenantId || 'all'}`)} disabled={loading}>
                List Rails
              </button>
            </div>
          </div>
        );

      case 'settlement':
        return (
          <div className="tab-content">
            <h3>Universal Settlement Engine</h3>
            <p>Configure settlement windows, cutoff times, currency mappings, and routing logic.</p>
            <div className="form-group">
              <label>Tenant ID</label>
              <input value={formData.tenantId || ''} onChange={e => updateField('tenantId', e.target.value)} placeholder="TNT-..." />
            </div>
            <div className="form-group">
              <label>Rail ID</label>
              <input value={formData.railId || ''} onChange={e => updateField('railId', e.target.value)} placeholder="RAIL-..." />
            </div>
            <div className="action-row">
              <button onClick={() => submitAction('POST', '/api/settlement-config/configure', { tenantId: formData.tenantId, railId: formData.railId, defaultCurrency: 'USD', settlementMode: 'realtime' })} disabled={loading}>
                Configure Settlement
              </button>
              <button onClick={() => submitAction('GET', `/api/settlement-config/tenant/${formData.tenantId || 'all'}`)} disabled={loading}>
                View Config
              </button>
            </div>
          </div>
        );

      case 'governance':
        return (
          <div className="tab-content">
            <h3>ConfigMap Governance</h3>
            <p>Manage SLA configs, templates, automation rules, routing rules, and policies with versioning and rollback.</p>
            <div className="form-group">
              <label>Tenant ID</label>
              <input value={formData.tenantId || ''} onChange={e => updateField('tenantId', e.target.value)} placeholder="TNT-..." />
            </div>
            <div className="form-group">
              <label>Config Type</label>
              <select value={formData.configType || ''} onChange={e => updateField('configType', e.target.value)}>
                <option value="">Select...</option>
                <option value="sla">SLA Config</option>
                <option value="template">Template</option>
                <option value="automation_rule">Automation Rule</option>
                <option value="routing_rule">Routing Rule</option>
                <option value="policy">Policy</option>
              </select>
            </div>
            <div className="form-group">
              <label>Config Key</label>
              <input value={formData.configKey || ''} onChange={e => updateField('configKey', e.target.value)} placeholder="e.g. default-sla" />
            </div>
            <div className="action-row">
              <button onClick={() => submitAction('POST', '/api/governance/config', { tenantId: formData.tenantId, configType: formData.configType, configKey: formData.configKey, configValue: '{}', changeReason: 'Initial configuration' })} disabled={loading}>
                Update Config
              </button>
              <button onClick={() => submitAction('GET', `/api/governance/config/tenant/${formData.tenantId || 'all'}`)} disabled={loading}>
                List Configs
              </button>
            </div>
          </div>
        );

      case 'modules':
        return (
          <div className="tab-content">
            <h3>Modules System</h3>
            <p>Deploy and manage optional modules: Liquidity Sentinel, Treasury, Fraud, Reconciliation, Risk.</p>
            <div className="form-group">
              <label>Tenant ID</label>
              <input value={formData.tenantId || ''} onChange={e => updateField('tenantId', e.target.value)} placeholder="TNT-..." />
            </div>
            <div className="form-group">
              <label>Module Type</label>
              <select value={formData.moduleType || ''} onChange={e => updateField('moduleType', e.target.value)}>
                <option value="">Select...</option>
                <option value="liquidity_sentinel">Liquidity Sentinel</option>
                <option value="treasury_orchestration">Treasury Orchestration</option>
                <option value="fraud_monitoring">Fraud Monitoring</option>
                <option value="reconciliation_engine">Reconciliation Engine</option>
                <option value="risk_monitoring">Risk Monitoring</option>
              </select>
            </div>
            <div className="action-row">
              <button onClick={() => submitAction('POST', '/api/modules/register', { tenantId: formData.tenantId, moduleName: formData.moduleType, moduleType: formData.moduleType, endpoint: `https://${formData.moduleType}.korenet.cloud` })} disabled={loading}>
                Register Module
              </button>
              <button onClick={() => submitAction('GET', `/api/modules/tenant/${formData.tenantId || 'all'}`)} disabled={loading}>
                List Modules
              </button>
            </div>
          </div>
        );

      case 'reporting':
        return (
          <div className="tab-content">
            <h3>Reporting Platform</h3>
            <p>Dashboard, subscriptions, scheduled reports, alerts, and API feeds.</p>
            <div className="form-group">
              <label>Tenant ID</label>
              <input value={formData.tenantId || ''} onChange={e => updateField('tenantId', e.target.value)} placeholder="TNT-..." />
            </div>
            <div className="form-group">
              <label>Report Type</label>
              <select value={formData.reportType || ''} onChange={e => updateField('reportType', e.target.value)}>
                <option value="">Select...</option>
                <option value="settlement_summary">Settlement Summary</option>
                <option value="rail_health">Rail Health</option>
                <option value="compliance_audit">Compliance Audit</option>
                <option value="transaction_volume">Transaction Volume</option>
                <option value="risk_summary">Risk Summary</option>
              </select>
            </div>
            <div className="action-row">
              <button onClick={() => submitAction('POST', '/api/reporting/subscribe', { tenantId: formData.tenantId, reportName: formData.reportType, reportType: formData.reportType, schedule: 'daily', outputFormat: 'pdf' })} disabled={loading}>
                Subscribe
              </button>
              <button onClick={() => submitAction('GET', `/api/reporting/dashboard/${formData.tenantId || 'all'}`)} disabled={loading}>
                View Dashboard
              </button>
            </div>
          </div>
        );

      case 'sentinel-chat':
        return (
          <div className="tab-content">
            <h3>Sentinel Chat</h3>
            <p>Embedded flyout chat with 5 personas: Ops, Treasury, Compliance, Support, Relationship Manager.</p>
            <div className="form-group">
              <label>Tenant ID</label>
              <input value={formData.tenantId || ''} onChange={e => updateField('tenantId', e.target.value)} placeholder="TNT-..." />
            </div>
            <div className="form-group">
              <label>Persona</label>
              <select value={formData.persona || ''} onChange={e => updateField('persona', e.target.value)}>
                <option value="">Select...</option>
                <option value="ops">Ops</option>
                <option value="treasury">Treasury</option>
                <option value="compliance">Compliance</option>
                <option value="support">Support</option>
                <option value="relationship_manager">Relationship Manager</option>
              </select>
            </div>
            <div className="form-group">
              <label>Subject</label>
              <input value={formData.subject || ''} onChange={e => updateField('subject', e.target.value)} placeholder="Conversation subject..." />
            </div>
            <div className="action-row">
              <button onClick={() => submitAction('POST', '/api/sentinel-chat/conversations', { tenantId: formData.tenantId, persona: formData.persona, subject: formData.subject })} disabled={loading}>
                Start Conversation
              </button>
              <button onClick={() => submitAction('GET', `/api/sentinel-chat/conversations/tenant/${formData.tenantId || 'all'}`)} disabled={loading}>
                List Conversations
              </button>
            </div>
          </div>
        );

      case 'sre':
        return (
          <div className="tab-content">
            <h3>Monitoring + SRE Layer</h3>
            <p>Dashboards, SLO tracking, tracing, latency monitoring, rail health, anomaly detection.</p>
            <div className="form-group">
              <label>Tenant ID</label>
              <input value={formData.tenantId || ''} onChange={e => updateField('tenantId', e.target.value)} placeholder="TNT-..." />
            </div>
            <div className="form-group">
              <label>Service Name</label>
              <input value={formData.serviceName || ''} onChange={e => updateField('serviceName', e.target.value)} placeholder="e.g. settlement-engine" />
            </div>
            <div className="action-row">
              <button onClick={() => submitAction('POST', '/api/monitoring/slo', { tenantId: formData.tenantId, serviceName: formData.serviceName, metricName: 'availability', targetValue: 99.9, targetUnit: 'percent' })} disabled={loading}>
                Define SLO
              </button>
              <button onClick={() => submitAction('GET', `/api/monitoring/dashboard/${formData.tenantId || 'all'}`)} disabled={loading}>
                View Dashboard
              </button>
            </div>
          </div>
        );

      case 'maturity':
        return (
          <div className="tab-content">
            <h3>Rail Maturity Scoring Engine</h3>
            <p>7-dimension scoring (connectivity, real-time, security, sync, observability, automation, resilience) with roadmap generation.</p>
            <div className="form-group">
              <label>Tenant ID</label>
              <input value={formData.tenantId || ''} onChange={e => updateField('tenantId', e.target.value)} placeholder="TNT-..." />
            </div>
            <div className="form-group">
              <label>Rail ID</label>
              <input value={formData.railId || ''} onChange={e => updateField('railId', e.target.value)} placeholder="RAIL-..." />
            </div>
            <div className="action-row">
              <button onClick={() => submitAction('POST', '/api/rail-maturity/score', { tenantId: formData.tenantId, railId: formData.railId })} disabled={loading}>
                Calculate Score
              </button>
              <button onClick={() => submitAction('GET', `/api/rail-maturity/history/${formData.tenantId || 'all'}/${formData.railId || 'all'}`)} disabled={loading}>
                View History
              </button>
            </div>
          </div>
        );

      default:
        return null;
    }
  };

  return (
    <div className="core-platform-dashboard">
      <div className="dashboard-header">
        <h2>Core Platform Dashboard</h2>
        <span className="version-badge">v7.7.7</span>
      </div>

      <div className="platform-tabs">
        {tabs.map(tab => (
          <button
            key={tab.key}
            className={`platform-tab ${activeTab === tab.key ? 'active' : ''}`}
            onClick={() => { setActiveTab(tab.key); setResult(''); }}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="platform-content">
        {renderTabContent()}

        {loading && <div className="loading-indicator">Processing...</div>}

        {result && (
          <div className="result-panel">
            <h4>Response</h4>
            <pre>{result}</pre>
          </div>
        )}
      </div>
    </div>
  );
}
