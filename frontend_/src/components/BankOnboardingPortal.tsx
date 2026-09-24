import React, { useState, useCallback } from 'react';
import './BankOnboardingPortal.css';

interface Props {
  user: { token: string; email: string; username: string; isVIP: boolean; permissions: string[] };
}

const API_BASE = process.env.REACT_APP_API_URL || 'https://api.korenet.cloud';

const LICK_VARIANTS = [
  'Universal', 'Sovereign', 'Omega Ultra', 'Celestial', 'Genesis', 'Transcendental',
  'Passport', 'Symbolic', 'World', 'Expert', 'Military', 'Primeval-Grandmaster',
  'Omega-Celestial-Sovereign-Quantum', 'Omega-Ultra-Prime-Infinity',
  'Celestial-Sovereign-Quantum', 'Totality-IMAX-Global-Audit',
  'Omega-Ultra-Sovereign-Universal', 'Omega-Celestial', 'Novision', 'UV', 'Omni-View'
];

const UV_VARIANTS = [
  'KYC', 'AML', 'FATF', 'Sanctions', 'PEP', 'Registry', 'DNS', 'IP', 'Document', 'Financial'
];

const ORCHESTRATION_STEPS = [
  'UV Verification', 'LICK Signing', 'Cross Integration', 'Risk Assessment',
  'Compliance Review', 'Admin Approval', 'Credential Provisioning',
  'Tenant Provisioning', 'Rails Sync', 'Module Deployment',
  'Monitoring Setup', 'Validation Gate', 'Activation'
];

const CROSS_SERVICES = [
  'SecurityEnforcement', 'RiskEngine', 'CompliancePolicy', 'GovernanceAudit',
  'CredentialLifecycle', 'ThreatDefense', 'Orchestration'
];

interface LickSignature {
  id: number;
  applicationId: string;
  lickVariant: string;
  signature: string;
  status: string;
  keyDomain: string;
  generatedAt: string;
  validatedAt: string | null;
  expiredAt: string | null;
}

interface UvCheck {
  id: number;
  applicationId: string;
  uvVariant: string;
  result: string;
  details: string;
  riskContribution: number;
  dataSource: string;
  checkedAt: string;
}

interface CrossIntegrationEvent {
  id: number;
  applicationId: string;
  targetService: string;
  operation: string;
  status: string;
  initiatedAt: string;
  completedAt: string | null;
}

interface OrchestrationStep {
  stepName: string;
  stepOrder: number;
  status: string;
  startedAt: string | null;
  completedAt: string | null;
}

interface WorkflowStatus {
  workflowId: string;
  applicationId: string;
  overallStatus: string;
  currentStep: string;
  totalSteps: number;
  completedSteps: number;
  progressPercent: number;
  steps: OrchestrationStep[];
}

interface DashboardMetrics {
  totalApplications: number;
  applicationsByStatus: Record<string, number>;
  uvChecksCompleted: number;
  uvChecksPassed: number;
  uvChecksFailed: number;
  lickSignaturesActive: number;
  lickSignaturesTotal: number;
  crossIntegrationsCompleted: number;
  crossIntegrationsTotal: number;
  activeAlerts: number;
}

interface ValidationGateResult {
  applicationId: string;
  passed: boolean;
  overallResult: string;
  totalChecks: number;
  passedChecks: number;
  failedChecks: number;
  checks: Array<{ checkName: string; passed: boolean; details: string }>;
  executedAt: string;
}

interface Alert {
  id: number;
  applicationId: string;
  eventType: string;
  severity: string;
  message: string;
  occurredAt: string;
}

type TabKey = 'overview' | 'lick' | 'uv' | 'orchestration' | 'monitoring';

async function apiFetch(path: string, token: string, options?: RequestInit) {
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
}

export default function BankOnboardingPortal({ user }: Props) {
  const [activeTab, setActiveTab] = useState<TabKey>('overview');
  const [applicationId, setApplicationId] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [lickSignatures, setLickSignatures] = useState<LickSignature[]>([]);
  const [uvChecks, setUvChecks] = useState<UvCheck[]>([]);
  const [crossEvents, setCrossEvents] = useState<CrossIntegrationEvent[]>([]);
  const [workflow, setWorkflow] = useState<WorkflowStatus | null>(null);
  const [dashboard, setDashboard] = useState<DashboardMetrics | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [validationGate, setValidationGate] = useState<ValidationGateResult | null>(null);

  const handleError = useCallback((err: unknown) => {
    const msg = err instanceof Error ? err.message : 'Unknown error';
    setError(msg);
    setTimeout(() => setError(null), 5000);
  }, []);

  const loadLickSignatures = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    try {
      const data = await apiFetch(`/api/onboard/enhanced/lick/signatures/${applicationId}`, user.token);
      setLickSignatures(Array.isArray(data) ? data : []);
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, handleError]);

  const generateAllLick = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    try {
      await apiFetch('/api/onboard/enhanced/lick/generate-all', user.token, {
        method: 'POST',
        body: JSON.stringify({ applicationId, data: 'bank-onboarding-payload', authorizedBy: user.email }),
      });
      await loadLickSignatures();
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, user.email, handleError, loadLickSignatures]);

  const verifyAllLick = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    try {
      await apiFetch(`/api/onboard/enhanced/lick/verify-all/${applicationId}?authorizedBy=${user.email}`, user.token, { method: 'POST' });
      await loadLickSignatures();
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, user.email, handleError, loadLickSignatures]);

  const loadUvChecks = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    try {
      const data = await apiFetch(`/api/onboard/enhanced/uv/results/${applicationId}`, user.token);
      setUvChecks(Array.isArray(data) ? data : []);
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, handleError]);

  const runAllUvChecks = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    try {
      await apiFetch(`/api/onboard/enhanced/uv/run/${applicationId}`, user.token, { method: 'POST' });
      await loadUvChecks();
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, handleError, loadUvChecks]);

  const loadCrossIntegration = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    try {
      const data = await apiFetch(`/api/onboard/enhanced/cross-integration/events/${applicationId}`, user.token);
      setCrossEvents(Array.isArray(data) ? data : []);
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, handleError]);

  const runCrossIntegration = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    try {
      await apiFetch(`/api/onboard/enhanced/cross-integration/run/${applicationId}`, user.token, { method: 'POST' });
      await loadCrossIntegration();
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, handleError, loadCrossIntegration]);

  const loadOrchestration = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    try {
      const data = await apiFetch(`/api/onboard/enhanced/orchestration/status/${applicationId}`, user.token);
      setWorkflow(data);
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, handleError]);

  const initiateOrchestration = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    try {
      await apiFetch('/api/onboard/enhanced/orchestration/initiate', user.token, {
        method: 'POST',
        body: JSON.stringify({ applicationId, triggeredBy: user.email }),
      });
      await loadOrchestration();
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, user.email, handleError, loadOrchestration]);

  const advanceOrchestration = useCallback(async () => {
    if (!applicationId || !workflow) return;
    setLoading(true);
    try {
      await apiFetch('/api/onboard/enhanced/orchestration/advance', user.token, {
        method: 'POST',
        body: JSON.stringify({ applicationId, workflowId: workflow.workflowId }),
      });
      await loadOrchestration();
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, workflow, handleError, loadOrchestration]);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch('/api/onboard/enhanced/monitoring/dashboard', user.token);
      setDashboard(data);
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [user.token, handleError]);

  const loadAlerts = useCallback(async () => {
    try {
      const data = await apiFetch('/api/onboard/enhanced/monitoring/alerts', user.token);
      setAlerts(Array.isArray(data) ? data : []);
    } catch (err) { handleError(err); }
  }, [user.token, handleError]);

  const runValidationGate = useCallback(async () => {
    if (!applicationId) return;
    setLoading(true);
    try {
      const data = await apiFetch(`/api/onboard/enhanced/validation-gate/${applicationId}`, user.token, { method: 'POST' });
      setValidationGate(data);
    } catch (err) { handleError(err); }
    finally { setLoading(false); }
  }, [applicationId, user.token, handleError]);

  const formatDate = (d: string | null) => d ? new Date(d).toLocaleString() : '-';

  const tabs: { key: TabKey; label: string }[] = [
    { key: 'overview', label: 'Overview' },
    { key: 'lick', label: `LICK (${LICK_VARIANTS.length})` },
    { key: 'uv', label: `UV (${UV_VARIANTS.length})` },
    { key: 'orchestration', label: `Orchestration (${ORCHESTRATION_STEPS.length})` },
    { key: 'monitoring', label: 'Monitoring' },
  ];

  return (
    <div className="bank-onboarding-portal">
      <div className="portal-header">
        <h2>Bank Onboarding Enhanced Portal</h2>
        <span className="portal-version">v7.7.7 | {LICK_VARIANTS.length} LICK | {UV_VARIANTS.length} UV | {ORCHESTRATION_STEPS.length} Steps | {CROSS_SERVICES.length} Integrations</span>
      </div>

      {error && <div style={{ background: '#ef444420', border: '1px solid #ef4444', borderRadius: 8, padding: '10px 16px', marginBottom: 16, color: '#ef4444', fontSize: '0.85rem' }}>{error}</div>}

      <div className="app-selector">
        <label>Application ID:</label>
        <input
          type="text"
          placeholder="Enter application ID to manage..."
          value={applicationId}
          onChange={(e) => setApplicationId(e.target.value)}
        />
        {loading && <span className="loading-spinner-sm" />}
      </div>

      <div className="portal-tabs">
        {tabs.map((tab) => (
          <button
            key={tab.key}
            className={`portal-tab ${activeTab === tab.key ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.key)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <div className="tab-content">
        {activeTab === 'overview' && (
          <div>
            <div className="overview-grid">
              <div className="overview-card">
                <h3>LICK Signatures</h3>
                <div className="stat-row"><span className="stat-label">Total Variants</span><span className="stat-value">{LICK_VARIANTS.length}</span></div>
                <div className="stat-row"><span className="stat-label">Active</span><span className="stat-value pass">{lickSignatures.filter(s => s.status === 'active').length}</span></div>
                <div className="stat-row"><span className="stat-label">Expired</span><span className="stat-value warn">{lickSignatures.filter(s => s.status === 'expired').length}</span></div>
                <div className="stat-row"><span className="stat-label">Revoked</span><span className="stat-value fail">{lickSignatures.filter(s => s.status === 'revoked').length}</span></div>
              </div>

              <div className="overview-card">
                <h3>UV Checks</h3>
                <div className="stat-row"><span className="stat-label">Total Variants</span><span className="stat-value">{UV_VARIANTS.length}</span></div>
                <div className="stat-row"><span className="stat-label">Passed</span><span className="stat-value pass">{uvChecks.filter(c => c.result === 'pass').length}</span></div>
                <div className="stat-row"><span className="stat-label">Review</span><span className="stat-value warn">{uvChecks.filter(c => c.result === 'manual_review').length}</span></div>
                <div className="stat-row"><span className="stat-label">Rejected</span><span className="stat-value fail">{uvChecks.filter(c => c.result === 'reject').length}</span></div>
                <div className="stat-row"><span className="stat-label">Risk Score</span><span className="stat-value">{uvChecks.reduce((s, c) => s + c.riskContribution, 0)}</span></div>
              </div>

              <div className="overview-card">
                <h3>Cross-Integration</h3>
                <div className="stat-row"><span className="stat-label">Services</span><span className="stat-value">{CROSS_SERVICES.length}</span></div>
                <div className="stat-row"><span className="stat-label">Completed</span><span className="stat-value pass">{crossEvents.filter(e => e.status === 'completed').length}</span></div>
                <div className="stat-row"><span className="stat-label">Failed</span><span className="stat-value fail">{crossEvents.filter(e => e.status === 'failed').length}</span></div>
              </div>

              <div className="overview-card">
                <h3>Orchestration</h3>
                <div className="stat-row"><span className="stat-label">Total Steps</span><span className="stat-value">{ORCHESTRATION_STEPS.length}</span></div>
                <div className="stat-row"><span className="stat-label">Current Step</span><span className="stat-value info">{workflow?.currentStep || 'Not started'}</span></div>
                <div className="stat-row"><span className="stat-label">Progress</span><span className="stat-value">{workflow?.progressPercent || 0}%</span></div>
                <div className="stat-row"><span className="stat-label">Status</span><span className="stat-value">{workflow?.overallStatus || 'pending'}</span></div>
              </div>

              <div className="overview-card">
                <h3>Monitoring</h3>
                <div className="stat-row"><span className="stat-label">Active Alerts</span><span className="stat-value fail">{alerts.length}</span></div>
                <div className="stat-row"><span className="stat-label">Dashboard</span><span className="stat-value info">{dashboard ? 'Loaded' : 'Not loaded'}</span></div>
                <div className="stat-row"><span className="stat-label">Pipeline</span><span className="stat-value pass">Active</span></div>
              </div>

              <div className="overview-card">
                <h3>Validation Gate</h3>
                <div className="stat-row"><span className="stat-label">Status</span><span className={`stat-value ${validationGate?.passed ? 'pass' : 'warn'}`}>{validationGate?.overallResult || 'Not run'}</span></div>
                <div className="stat-row"><span className="stat-label">Passed</span><span className="stat-value">{validationGate?.passedChecks || 0}/{validationGate?.totalChecks || 0}</span></div>
              </div>
            </div>

            <div className="section-header">
              <h3>Quick Actions</h3>
            </div>
            <div className="btn-group">
              <button className="action-btn primary" disabled={!applicationId || loading} onClick={generateAllLick}>Generate All LICK</button>
              <button className="action-btn primary" disabled={!applicationId || loading} onClick={runAllUvChecks}>Run All UV Checks</button>
              <button className="action-btn primary" disabled={!applicationId || loading} onClick={runCrossIntegration}>Run Cross-Integration</button>
              <button className="action-btn primary" disabled={!applicationId || loading} onClick={initiateOrchestration}>Initiate Orchestration</button>
              <button className="action-btn success" disabled={!applicationId || loading} onClick={runValidationGate}>Run Validation Gate</button>
              <button className="action-btn secondary" onClick={() => { loadDashboard(); loadAlerts(); }}>Refresh Dashboard</button>
            </div>
          </div>
        )}

        {activeTab === 'lick' && (
          <div>
            <div className="section-header">
              <h3>LICK Signature Management ({LICK_VARIANTS.length} Variants)</h3>
              <div className="btn-group">
                <button className="action-btn primary" disabled={!applicationId || loading} onClick={generateAllLick}>Generate All Variants</button>
                <button className="action-btn secondary" disabled={!applicationId || loading} onClick={verifyAllLick}>Verify All</button>
                <button className="action-btn secondary" disabled={!applicationId || loading} onClick={loadLickSignatures}>Refresh</button>
              </div>
            </div>

            <div className="lick-variants-grid">
              {LICK_VARIANTS.map((variant) => {
                const sig = lickSignatures.find(s => s.lickVariant === variant);
                return (
                  <div key={variant} className={`lick-variant-card ${sig?.status || 'pending'}`}>
                    <div className="variant-name">{variant}</div>
                    <span className={`variant-status ${sig?.status || 'pending'}`}>
                      {sig?.status || 'Not Generated'}
                    </span>
                    {sig && (
                      <>
                        <div style={{ fontSize: '0.7rem', color: '#555', marginTop: 4 }}>
                          Domain: {sig.keyDomain}
                        </div>
                        <div style={{ fontSize: '0.7rem', color: '#555' }}>
                          Generated: {formatDate(sig.generatedAt)}
                        </div>
                        <div style={{ fontSize: '0.65rem', color: '#444', marginTop: 4, wordBreak: 'break-all' }}>
                          {sig.signature?.substring(0, 40)}...
                        </div>
                      </>
                    )}
                  </div>
                );
              })}
            </div>
          </div>
        )}

        {activeTab === 'uv' && (
          <div>
            <div className="section-header">
              <h3>Universal Verification ({UV_VARIANTS.length} Check Types)</h3>
              <div className="btn-group">
                <button className="action-btn primary" disabled={!applicationId || loading} onClick={runAllUvChecks}>Run All UV Checks</button>
                <button className="action-btn secondary" disabled={!applicationId || loading} onClick={loadUvChecks}>Refresh</button>
              </div>
            </div>

            <div className="uv-checks-grid">
              {UV_VARIANTS.map((variant) => {
                const check = uvChecks.find(c => c.uvVariant === variant);
                return (
                  <div key={variant} className={`uv-check-card ${check?.result || 'pending'}`}>
                    <div className="uv-variant-name">{variant}</div>
                    <span className={`uv-result ${check?.result || 'pending'}`}>
                      {check?.result || 'Not Run'}
                    </span>
                    {check && (
                      <>
                        <div className="uv-risk">Risk: +{check.riskContribution} pts</div>
                        <div style={{ fontSize: '0.75rem', color: '#666', marginTop: 4 }}>{check.details}</div>
                        <div style={{ fontSize: '0.7rem', color: '#555' }}>Source: {check.dataSource}</div>
                        <div style={{ fontSize: '0.7rem', color: '#555' }}>Checked: {formatDate(check.checkedAt)}</div>
                      </>
                    )}
                  </div>
                );
              })}
            </div>

            {uvChecks.length > 0 && (
              <div className="overview-card" style={{ marginTop: 16 }}>
                <h3>Compliance Summary</h3>
                <div className="stat-row">
                  <span className="stat-label">Overall</span>
                  <span className={`stat-value ${uvChecks.every(c => c.result === 'pass') ? 'pass' : uvChecks.some(c => c.result === 'reject') ? 'fail' : 'warn'}`}>
                    {uvChecks.every(c => c.result === 'pass') ? 'COMPLIANT' : uvChecks.some(c => c.result === 'reject') ? 'NON-COMPLIANT' : 'REVIEW REQUIRED'}
                  </span>
                </div>
                <div className="stat-row">
                  <span className="stat-label">Aggregate Risk</span>
                  <span className={`stat-value ${uvChecks.reduce((s, c) => s + c.riskContribution, 0) > 50 ? 'fail' : 'pass'}`}>
                    {uvChecks.reduce((s, c) => s + c.riskContribution, 0)} / 500
                  </span>
                </div>
              </div>
            )}
          </div>
        )}

        {activeTab === 'orchestration' && (
          <div>
            <div className="section-header">
              <h3>Orchestration Workflow ({ORCHESTRATION_STEPS.length} Steps)</h3>
              <div className="btn-group">
                <button className="action-btn primary" disabled={!applicationId || loading} onClick={initiateOrchestration}>Initiate Workflow</button>
                <button className="action-btn secondary" disabled={!applicationId || !workflow || loading} onClick={advanceOrchestration}>Advance Step</button>
                <button className="action-btn secondary" disabled={!applicationId || loading} onClick={loadOrchestration}>Refresh</button>
              </div>
            </div>

            {workflow && (
              <>
                <div className="overview-card" style={{ marginBottom: 16 }}>
                  <div className="stat-row"><span className="stat-label">Workflow ID</span><span className="stat-value">{workflow.workflowId}</span></div>
                  <div className="stat-row"><span className="stat-label">Status</span><span className="stat-value info">{workflow.overallStatus}</span></div>
                  <div className="stat-row"><span className="stat-label">Current Step</span><span className="stat-value">{workflow.currentStep}</span></div>
                  <div className="stat-row"><span className="stat-label">Progress</span><span className="stat-value">{workflow.completedSteps}/{workflow.totalSteps}</span></div>
                </div>

                <div className="progress-bar-container">
                  <div className="progress-bar-fill" style={{ width: `${workflow.progressPercent}%` }} />
                </div>
              </>
            )}

            <div className="section-header" style={{ marginTop: 20 }}>
              <h3>Cross-Integration ({CROSS_SERVICES.length} Services)</h3>
              <div className="btn-group">
                <button className="action-btn primary" disabled={!applicationId || loading} onClick={runCrossIntegration}>Run All Integrations</button>
                <button className="action-btn secondary" disabled={!applicationId || loading} onClick={loadCrossIntegration}>Refresh</button>
              </div>
            </div>

            <div className="integration-events">
              {CROSS_SERVICES.map((service) => {
                const evt = crossEvents.find(e => e.targetService === service);
                return (
                  <div key={service} className="integration-row">
                    <span className="integration-service">{service}</span>
                    <span className="integration-operation">{evt?.operation || 'Not executed'}</span>
                    <span className={`integration-status ${evt?.status || 'pending'}`}>
                      {evt?.status || 'Pending'}
                    </span>
                  </div>
                );
              })}
            </div>

            <div className="orchestration-timeline" style={{ marginTop: 20 }}>
              <h3 style={{ color: '#e0e0e0', marginBottom: 12 }}>Workflow Steps</h3>
              {(workflow?.steps || ORCHESTRATION_STEPS.map((name, i) => ({
                stepName: name, stepOrder: i + 1, status: 'pending', startedAt: null, completedAt: null
              }))).map((step) => (
                <div key={step.stepName} className={`orchestration-step ${step.status}`}>
                  <div className="step-info">
                    <div className="step-name">{step.stepOrder}. {step.stepName}</div>
                    <div className="step-status">{step.status}</div>
                    {step.startedAt && <div className="step-time">Started: {formatDate(step.startedAt)}</div>}
                    {step.completedAt && <div className="step-time">Completed: {formatDate(step.completedAt)}</div>}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {activeTab === 'monitoring' && (
          <div>
            <div className="section-header">
              <h3>Monitoring & Validation</h3>
              <div className="btn-group">
                <button className="action-btn primary" onClick={() => { loadDashboard(); loadAlerts(); }}>Load Dashboard</button>
                <button className="action-btn success" disabled={!applicationId || loading} onClick={runValidationGate}>Run Validation Gate</button>
              </div>
            </div>

            {dashboard && (
              <div className="monitoring-grid">
                <div className="monitoring-metric">
                  <div className="metric-number">{dashboard.totalApplications}</div>
                  <div className="metric-label">Total Applications</div>
                </div>
                <div className="monitoring-metric">
                  <div className="metric-number">{dashboard.uvChecksCompleted}</div>
                  <div className="metric-label">UV Checks Done</div>
                </div>
                <div className="monitoring-metric">
                  <div className="metric-number">{dashboard.lickSignaturesActive}</div>
                  <div className="metric-label">Active LICK Sigs</div>
                </div>
                <div className="monitoring-metric">
                  <div className="metric-number">{dashboard.crossIntegrationsCompleted}</div>
                  <div className="metric-label">Integrations OK</div>
                </div>
                <div className="monitoring-metric">
                  <div className="metric-number" style={{ color: dashboard.activeAlerts > 0 ? '#ef4444' : '#10b981' }}>{dashboard.activeAlerts}</div>
                  <div className="metric-label">Active Alerts</div>
                </div>
              </div>
            )}

            {alerts.length > 0 && (
              <>
                <h3 style={{ color: '#e0e0e0', marginTop: 24, marginBottom: 12 }}>Active Alerts</h3>
                <div className="alerts-list">
                  {alerts.map((alert) => (
                    <div key={alert.id} className={`alert-item ${alert.severity}`}>
                      <span className={`alert-severity ${alert.severity}`}>{alert.severity}</span>
                      <span className="alert-message">{alert.message}</span>
                      <span className="alert-time">{formatDate(alert.occurredAt)}</span>
                    </div>
                  ))}
                </div>
              </>
            )}

            {validationGate && (
              <>
                <h3 style={{ color: '#e0e0e0', marginTop: 24, marginBottom: 12 }}>
                  Validation Gate: <span style={{ color: validationGate.passed ? '#10b981' : '#ef4444' }}>{validationGate.overallResult}</span>
                </h3>
                <div className="validation-gate">
                  {validationGate.checks.map((check, i) => (
                    <div key={i} className="gate-check">
                      <div className={`gate-icon ${check.passed ? 'pass' : 'fail'}`}>
                        {check.passed ? 'P' : 'F'}
                      </div>
                      <span className="gate-name">{check.checkName}</span>
                      <span className={`gate-result ${check.passed ? 'pass' : 'fail'}`}>
                        {check.passed ? 'PASSED' : 'FAILED'}
                      </span>
                    </div>
                  ))}
                </div>
              </>
            )}

            {!dashboard && !validationGate && alerts.length === 0 && (
              <div className="empty-state">
                Click &quot;Load Dashboard&quot; to view monitoring metrics, or &quot;Run Validation Gate&quot; to check production readiness.
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
