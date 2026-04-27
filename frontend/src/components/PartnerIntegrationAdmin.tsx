import React, { useState, useEffect, useCallback } from 'react';
import { partnerIntegrationService } from '../services/api';
import './PartnerIntegrationAdmin.css';
import SovereignBinderButton from './SovereignBinderButton';

interface PartnerApplication {
  applicationId: string;
  organizationName: string;
  integrationType: string;
  status: string;
  riskScore: number;
  createdAt: string;
  submittedAt: string;
  targetPlatforms: string[];
}

interface Partner {
  partnerId: string;
  organizationName: string;
  integrationType: string;
  status: string;
  tier: string;
  maturityScore: number;
  riskScore: number;
  sandboxEnabled: boolean;
  createdAt: string;
  activatedAt: string;
  targetPlatforms: string[];
}

interface PlatformReport {
  totalPartners: number;
  activePartners: number;
  pendingApplications: number;
  totalIntegrations: number;
  avgMaturityScore: number;
  avgRiskScore: number;
  platformUptime: number;
  generatedAt: string;
}

interface Props {
  user: { token: string; email: string; username: string; isVIP: boolean; permissions: string[] };
}

const STATUS_COLORS: Record<string, string> = {
  draft: '#6b7280',
  submitted: '#3b82f6',
  under_review: '#f59e0b',
  validated: '#10b981',
  provisioning: '#8b5cf6',
  activated: '#059669',
  active: '#059669',
  rejected: '#ef4444',
  suspended: '#dc2626',
  deactivated: '#9ca3af',
};

const RISK_COLOR = (score: number): string => {
  if (score >= 70) return '#ef4444';
  if (score >= 40) return '#f59e0b';
  return '#10b981';
};

export default function PartnerIntegrationAdmin({ user }: Props) {
  const [activeTab, setActiveTab] = useState<'applications' | 'partners' | 'platform' | 'lick' | 'uv' | 'monitoring'>('applications');
  const [applications, setApplications] = useState<PartnerApplication[]>([]);
  const [partners, setPartners] = useState<Partner[]>([]);
  const [platformReport, setPlatformReport] = useState<PlatformReport | null>(null);
  const [selectedApp, setSelectedApp] = useState<any>(null);
  const [selectedPartner, setSelectedPartner] = useState<any>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [page, setPage] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const [reviewNotes, setReviewNotes] = useState('');
  const [loading, setLoading] = useState(false);
  const [lickSignatures, setLickSignatures] = useState<any[]>([]);
  const [uvResults, setUvResults] = useState<any[]>([]);
  const [uvCompliance, setUvCompliance] = useState<any>(null);
  const [monitoringDashboard, setMonitoringDashboard] = useState<any>(null);
  const [monitoringAlerts, setMonitoringAlerts] = useState<any[]>([]);
  const [monitoringPipeline, setMonitoringPipeline] = useState<any>(null);
  const [selectedPartnerId, setSelectedPartnerId] = useState('');
  const [crossIntegrationEvents, setCrossIntegrationEvents] = useState<any[]>([]);
  const [orchestrationStatus, setOrchestrationStatus] = useState<any>(null);

  const fetchApplications= useCallback(async () => {
    setLoading(true);
    try {
      const response = await partnerIntegrationService.listApplications(user.token, statusFilter || undefined, page);
      setApplications(response.applications || []);
      setTotalCount(response.totalCount || 0);
    } catch (err) {
      console.error('Failed to fetch partner applications', err);
    } finally {
      setLoading(false);
    }
  }, [user.token, statusFilter, page]);

  const fetchPartners = useCallback(async () => {
    setLoading(true);
    try {
      const response = await partnerIntegrationService.listPartners(user.token, statusFilter || undefined, page);
      setPartners(response.partners || []);
      setTotalCount(response.totalCount || 0);
    } catch (err) {
      console.error('Failed to fetch partners', err);
    } finally {
      setLoading(false);
    }
  }, [user.token, statusFilter, page]);

  const fetchPlatformReport = useCallback(async () => {
    try {
      const response = await partnerIntegrationService.getPlatformReport(user.token);
      setPlatformReport(response.report);
    } catch (err) {
      console.error('Failed to fetch platform report', err);
    }
  }, [user.token]);

  const fetchMonitoringDashboard = useCallback(async () => {
    setLoading(true);
    try {
      const [dashRes, alertsRes, pipelineRes] = await Promise.all([
        partnerIntegrationService.getMonitoringDashboard(user.token),
        partnerIntegrationService.getMonitoringAlerts(user.token),
        partnerIntegrationService.getMonitoringPipeline(user.token),
      ]);
      setMonitoringDashboard(dashRes.dashboard);
      setMonitoringAlerts(alertsRes.alerts || []);
      setMonitoringPipeline(pipelineRes.pipeline);
    } catch (err) {
      console.error('Failed to fetch monitoring data', err);
    } finally {
      setLoading(false);
    }
  }, [user.token]);

  useEffect(() => {
    if (activeTab === 'applications') fetchApplications();
    else if (activeTab === 'partners') fetchPartners();
    else if (activeTab === 'platform') fetchPlatformReport();
    else if (activeTab === 'monitoring') fetchMonitoringDashboard();
  }, [activeTab, fetchApplications, fetchPartners, fetchPlatformReport, fetchMonitoringDashboard]);

  const viewApplicationDetail = async (applicationId: string) => {
    try {
      const detail = await partnerIntegrationService.getApplication(applicationId, user.token);
      setSelectedApp(detail);
    } catch (err) {
      console.error('Failed to fetch application detail', err);
    }
  };

  const viewPartnerDetail = async (partnerId: string) => {
    try {
      const detail = await partnerIntegrationService.getPartner(partnerId, user.token);
      setSelectedPartner(detail);
    } catch (err) {
      console.error('Failed to fetch partner detail', err);
    }
  };

  const handleReview = async (action: string) => {
    if (!selectedApp) return;
    try {
      await partnerIntegrationService.reviewApplication(
        selectedApp.application.applicationId,
        { action, notes: reviewNotes },
        user.token
      );
      setReviewNotes('');
      await viewApplicationDetail(selectedApp.application.applicationId);
      await fetchApplications();
    } catch (err) {
      console.error('Review failed', err);
    }
  };

  const handleProvision = async (applicationId: string) => {
    try {
      await partnerIntegrationService.provisionPartner(applicationId, user.token);
      await fetchApplications();
    } catch (err) {
      console.error('Provisioning failed', err);
    }
  };

  const handleSuspend = async (partnerId: string) => {
    try {
      await partnerIntegrationService.suspendPartner(partnerId, reviewNotes || 'Admin action', user.token);
      setReviewNotes('');
      await fetchPartners();
    } catch (err) {
      console.error('Suspend failed', err);
    }
  };

  const handleReactivate = async (partnerId: string) => {
    try {
      await partnerIntegrationService.reactivatePartner(partnerId, user.token);
      await fetchPartners();
    } catch (err) {
      console.error('Reactivate failed', err);
    }
  };

  const loadLickData = async (partnerId: string) => {
    setSelectedPartnerId(partnerId);
    setActiveTab('lick');
    try {
      const res = await partnerIntegrationService.getLickSignatures(partnerId, user.token);
      setLickSignatures(res.signatures || []);
    } catch (err) {
      console.error('Failed to load LICK signatures', err);
    }
  };

  const handleGenerateBatchLick = async () => {
    if (!selectedPartnerId) return;
    setLoading(true);
    try {
      await partnerIntegrationService.generateBatchLick(selectedPartnerId, {}, user.token);
      const res = await partnerIntegrationService.getLickSignatures(selectedPartnerId, user.token);
      setLickSignatures(res.signatures || []);
    } catch (err) {
      console.error('Batch LICK generation failed', err);
    } finally {
      setLoading(false);
    }
  };

  const loadUvData = async (partnerId: string) => {
    setSelectedPartnerId(partnerId);
    setActiveTab('uv');
    try {
      const [resultsRes, complianceRes] = await Promise.all([
        partnerIntegrationService.getUvResults(partnerId, user.token),
        partnerIntegrationService.getUvCompliance(partnerId, user.token),
      ]);
      setUvResults(resultsRes.results || []);
      setUvCompliance(complianceRes.summary);
    } catch (err) {
      console.error('Failed to load UV data', err);
    }
  };

  const handleRunAllUv = async () => {
    if (!selectedPartnerId) return;
    setLoading(true);
    try {
      await partnerIntegrationService.runAllUvChecks(selectedPartnerId, user.token);
      const [resultsRes, complianceRes] = await Promise.all([
        partnerIntegrationService.getUvResults(selectedPartnerId, user.token),
        partnerIntegrationService.getUvCompliance(selectedPartnerId, user.token),
      ]);
      setUvResults(resultsRes.results || []);
      setUvCompliance(complianceRes.summary);
    } catch (err) {
      console.error('UV checks failed', err);
    } finally {
      setLoading(false);
    }
  };

  const loadCrossIntegration = async (partnerId: string) => {
    try {
      const res = await partnerIntegrationService.getCrossIntegrationEvents(partnerId, user.token);
      setCrossIntegrationEvents(res.events || []);
    } catch (err) {
      console.error('Failed to load cross-integration events', err);
    }
  };

  const loadOrchestrationStatus = async (partnerId: string) => {
    try {
      const res = await partnerIntegrationService.getOrchestrationStatus(partnerId, user.token);
      setOrchestrationStatus(res.result);
    } catch (err) {
      console.error('Failed to load orchestration status', err);
    }
  };

  const formatDate = (dateStr: string) => {
    if (!dateStr) return '-';
    return new Date(dateStr).toLocaleString();
  };

  return (
    <div className="partner-admin">
      <div className="admin-header">
        <h2>Partner Integration Platform</h2>
        <div className="tab-bar">
          <button className={`tab-btn ${activeTab === 'applications' ? 'active' : ''}`} onClick={() => setActiveTab('applications')}>
            Applications
          </button>
          <button className={`tab-btn ${activeTab === 'partners' ? 'active' : ''}`} onClick={() => setActiveTab('partners')}>
            Partners
          </button>
          <button className={`tab-btn ${activeTab === 'lick' ? 'active' : ''}`} onClick={() => setActiveTab('lick')}>
            LICK Signatures
          </button>
          <button className={`tab-btn ${activeTab === 'uv' ? 'active' : ''}`} onClick={() => setActiveTab('uv')}>
            UV Checks
          </button>
          <button className={`tab-btn ${activeTab === 'monitoring' ? 'active' : ''}`} onClick={() => setActiveTab('monitoring')}>
            Monitoring
          </button>
          <button className={`tab-btn ${activeTab === 'platform' ? 'active' : ''}`} onClick={() => setActiveTab('platform')}>
            Platform Report
          </button>
        </div>
      </div>

      {activeTab === 'platform' && platformReport && (
        <div className="platform-report">
          <div className="platform-report-actions">
            <SovereignBinderButton
              binderType="report"
              title="Partner platform report binder"
              primaryId="partner-platform-report"
              subtitle="Partner integration platform report binder"
              badges={['REPORT', 'PARTNER_INTEGRATION', 'LIVE']}
              data={platformReport}
            />
          </div>
          <div className="metrics-grid">
            <div className="metric-card"><div className="metric-value">{platformReport.totalPartners}</div><div className="metric-label">Total Partners</div></div>
            <div className="metric-card"><div className="metric-value">{platformReport.activePartners}</div><div className="metric-label">Active Partners</div></div>
            <div className="metric-card warn"><div className="metric-value">{platformReport.pendingApplications}</div><div className="metric-label">Pending Applications</div></div>
            <div className="metric-card"><div className="metric-value">{platformReport.totalIntegrations}</div><div className="metric-label">Total Integrations</div></div>
            <div className="metric-card"><div className="metric-value">{platformReport.avgMaturityScore.toFixed(1)}</div><div className="metric-label">Avg Maturity</div></div>
            <div className="metric-card"><div className="metric-value" style={{ color: RISK_COLOR(platformReport.avgRiskScore) }}>{platformReport.avgRiskScore.toFixed(1)}</div><div className="metric-label">Avg Risk</div></div>
            <div className="metric-card"><div className="metric-value">{platformReport.platformUptime}%</div><div className="metric-label">Platform Uptime</div></div>
          </div>
        </div>
      )}

      {activeTab === 'applications' && (
        <>
          <div className="filters">
            <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} title="Application status filter" aria-label="Application status filter">
              <option value="">All Statuses</option>
              <option value="submitted">Submitted</option>
              <option value="under_review">Under Review</option>
              <option value="validated">Validated</option>
              <option value="provisioning">Provisioning</option>
              <option value="activated">Activated</option>
              <option value="rejected">Rejected</option>
            </select>
            <button onClick={fetchApplications} className="refresh-btn">Refresh</button>
          </div>

          {loading ? <div className="loading">Loading...</div> : (
            <div className="data-table">
              <table>
                <thead>
                  <tr>
                    <th>ID</th><th>Organization</th><th>Type</th><th>Platforms</th><th>Status</th><th>Risk</th><th>Submitted</th><th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {applications.map((app) => (
                    <tr key={app.applicationId}>
                      <td className="mono">{app.applicationId.substring(0, 12)}...</td>
                      <td>{app.organizationName}</td>
                      <td>{app.integrationType}</td>
                      <td><div className="platform-tags">{(app.targetPlatforms || []).map((p: string) => (<span key={p} className={`platform-tag ${p.toLowerCase()}`}>{p}</span>))}</div></td>
                      <td><span className="status-badge" style={{ backgroundColor: STATUS_COLORS[app.status] }}>{app.status}</span></td>
                      <td style={{ color: RISK_COLOR(app.riskScore), fontWeight: 'bold' }}>{app.riskScore?.toFixed(1)}</td>
                      <td>{formatDate(app.submittedAt)}</td>
                      <td>
                        <button className="view-btn" onClick={() => viewApplicationDetail(app.applicationId)}>View</button>
                        <SovereignBinderButton
                          binderType="record"
                          title={`${app.organizationName} application binder`}
                          primaryId={app.applicationId}
                          subtitle={`Partner application binder for ${app.integrationType}`}
                          badges={['APPLICATION', app.status.toUpperCase(), 'PARTNER']}
                          data={app}
                          className="action-btn-sm report"
                          label="Binder"
                        />
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="pagination">
                <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Prev</button>
                <span>Page {page} ({totalCount} total)</span>
                <button disabled={applications.length < 20} onClick={() => setPage(page + 1)}>Next</button>
              </div>
            </div>
          )}

          {selectedApp && (
            <div className="detail-modal-overlay" onClick={() => setSelectedApp(null)}>
              <div className="detail-modal" onClick={(e) => e.stopPropagation()}>
                <div className="modal-header">
                  <h3>{selectedApp.application?.organizationName}</h3>
                  <button className="close-btn" onClick={() => setSelectedApp(null)}>X</button>
                </div>
                <div className="detail-grid">
                  <div className="detail-section">
                    <h4>Application Details</h4>
                    <div className="detail-row"><span>ID:</span><span>{selectedApp.application?.applicationId}</span></div>
                    <div className="detail-row"><span>Organization:</span><span>{selectedApp.application?.organizationName}</span></div>
                    <div className="detail-row"><span>Integration Type:</span><span>{selectedApp.application?.integrationType}</span></div>
                    <div className="detail-row"><span>Status:</span><span className="status-badge" style={{ backgroundColor: STATUS_COLORS[selectedApp.application?.status] }}>{selectedApp.application?.status}</span></div>
                    <div className="detail-row"><span>Risk Score:</span><span style={{ color: RISK_COLOR(selectedApp.application?.riskScore || 0), fontWeight: 'bold' }}>{selectedApp.application?.riskScore?.toFixed(1)}</span></div>
                    <div className="detail-row"><span>Target Platforms:</span><span><div className="platform-tags">{(selectedApp.application?.targetPlatforms ? (typeof selectedApp.application.targetPlatforms === 'string' ? JSON.parse(selectedApp.application.targetPlatforms) : selectedApp.application.targetPlatforms) : []).map((p: string) => (<span key={p} className={`platform-tag ${p.toLowerCase()}`}>{p}</span>))}</div></span></div>
                  </div>
                  {selectedApp.verifications?.length > 0 && (
                    <div className="detail-section">
                      <h4>Verification Results</h4>
                      {selectedApp.verifications.map((v: any, i: number) => (
                        <div key={i} className="detail-row">
                          <span>{v.checkType}:</span>
                          <span className={`verification-${v.result}`}>{v.result} ({v.confidenceScore?.toFixed(1)}%)</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
                <div className="review-actions">
                  <h4>Review Actions</h4>
                  <textarea placeholder="Review notes..." value={reviewNotes} onChange={(e) => setReviewNotes(e.target.value)} />
                  <div className="action-buttons">
                    {selectedApp.application?.status === 'submitted' && (
                      <button className="action-btn review" onClick={() => handleReview('start_review')}>Start Review</button>
                    )}
                    {(selectedApp.application?.status === 'under_review' || selectedApp.application?.status === 'submitted') && (
                      <>
                        <button className="action-btn approve" onClick={() => handleReview('approve')}>Approve</button>
                        <button className="action-btn reject" onClick={() => handleReview('reject')}>Reject</button>
                        <button className="action-btn info" onClick={() => handleReview('request_info')}>Request Info</button>
                      </>
                    )}
                    {selectedApp.application?.status === 'validated' && (
                      <button className="action-btn provision" onClick={() => handleProvision(selectedApp.application.applicationId)}>Provision Partner</button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </>
      )}

      {activeTab === 'partners' && (
        <>
          <div className="filters">
            <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} title="Partner status filter" aria-label="Partner status filter">
              <option value="">All Statuses</option>
              <option value="active">Active</option>
              <option value="suspended">Suspended</option>
            </select>
            <button onClick={fetchPartners} className="refresh-btn">Refresh</button>
          </div>

          {loading ? <div className="loading">Loading...</div> : (
            <div className="data-table">
              <table>
                <thead>
                  <tr>
                    <th>Partner ID</th><th>Organization</th><th>Type</th><th>Platforms</th><th>Tier</th><th>Status</th><th>Maturity</th><th>Risk</th><th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {partners.map((p) => (
                    <tr key={p.partnerId}>
                      <td className="mono">{p.partnerId.substring(0, 12)}...</td>
                      <td>{p.organizationName}</td>
                      <td>{p.integrationType}</td>
                      <td><div className="platform-tags">{(p.targetPlatforms || []).map((pl: string) => (<span key={pl} className={`platform-tag ${pl.toLowerCase()}`}>{pl}</span>))}</div></td>
                      <td>{p.tier}</td>
                      <td><span className="status-badge" style={{ backgroundColor: STATUS_COLORS[p.status] }}>{p.status}</span></td>
                      <td>{p.maturityScore?.toFixed(1)}</td>
                      <td style={{ color: RISK_COLOR(p.riskScore), fontWeight: 'bold' }}>{p.riskScore?.toFixed(1)}</td>
                      <td>
                        <button className="view-btn" onClick={() => viewPartnerDetail(p.partnerId)}>View</button>
                        <button className="action-btn-sm lick" onClick={() => loadLickData(p.partnerId)}>LICK</button>
                        <button className="action-btn-sm uv" onClick={() => loadUvData(p.partnerId)}>UV</button>
                        <SovereignBinderButton
                          binderType="record"
                          title={`${p.organizationName} partner binder`}
                          primaryId={p.partnerId}
                          subtitle={`Partner record binder for ${p.integrationType}`}
                          badges={['PARTNER', p.status.toUpperCase(), p.tier.toUpperCase()]}
                          data={p}
                          className="action-btn-sm report"
                          label="Binder"
                        />
                        {p.status === 'active' && <button className="action-btn-sm suspend" onClick={() => handleSuspend(p.partnerId)}>Suspend</button>}
                        {p.status === 'suspended' && <button className="action-btn-sm activate" onClick={() => handleReactivate(p.partnerId)}>Reactivate</button>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {selectedPartner && (
            <div className="detail-modal-overlay" onClick={() => setSelectedPartner(null)}>
              <div className="detail-modal" onClick={(e) => e.stopPropagation()}>
                <div className="modal-header">
                  <h3>{selectedPartner.partner?.organizationName}</h3>
                  <button className="close-btn" onClick={() => setSelectedPartner(null)}>X</button>
                </div>
                <div className="detail-grid">
                  <div className="detail-section">
                    <h4>Partner Details</h4>
                    <div className="detail-row"><span>Partner ID:</span><span>{selectedPartner.partner?.partnerId}</span></div>
                    <div className="detail-row"><span>Organization:</span><span>{selectedPartner.partner?.organizationName}</span></div>
                    <div className="detail-row"><span>Type:</span><span>{selectedPartner.partner?.integrationType}</span></div>
                    <div className="detail-row"><span>Status:</span><span className="status-badge" style={{ backgroundColor: STATUS_COLORS[selectedPartner.partner?.status] }}>{selectedPartner.partner?.status}</span></div>
                    <div className="detail-row"><span>Tier:</span><span>{selectedPartner.partner?.tier}</span></div>
                    <div className="detail-row"><span>Maturity:</span><span>{selectedPartner.partner?.maturityScore?.toFixed(1)}</span></div>
                    <div className="detail-row"><span>Risk:</span><span style={{ color: RISK_COLOR(selectedPartner.partner?.riskScore || 0) }}>{selectedPartner.partner?.riskScore?.toFixed(1)}</span></div>
                    <div className="detail-row"><span>Sandbox:</span><span>{selectedPartner.partner?.sandboxEnabled ? 'Enabled' : 'Disabled'}</span></div>
                    <div className="detail-row"><span>Target Platforms:</span><span><div className="platform-tags">{(selectedPartner.partner?.targetPlatforms || []).map((pl: string) => (<span key={pl} className={`platform-tag ${pl.toLowerCase()}`}>{pl}</span>))}</div></span></div>
                    {selectedPartner.partner?.platformEndpoints && Object.keys(selectedPartner.partner.platformEndpoints).length > 0 && (
                      <>
                        <h4 style={{ color: '#00d4ff', marginTop: '12px' }}>Platform Endpoints</h4>
                        {Object.entries(selectedPartner.partner.platformEndpoints).map(([platform, endpoint]: [string, any]) => (
                          <div key={platform} className="detail-row"><span>{platform}:</span><span className="mono">{String(endpoint)}</span></div>
                        ))}
                      </>
                    )}
                  </div>
                  {selectedPartner.integrations?.length > 0 && (
                    <div className="detail-section">
                      <h4>Integrations ({selectedPartner.integrations.length})</h4>
                      {selectedPartner.integrations.map((i: any) => (
                        <div key={i.integrationId} className="integration-card">
                          <span>{i.integrationType} / {i.protocol}</span>
                          <span className="status-badge" style={{ backgroundColor: STATUS_COLORS[i.status] }}>{i.status}</span>
                        </div>
                      ))}
                    </div>
                  )}
                  {selectedPartner.credentials?.length > 0 && (
                    <div className="detail-section">
                      <h4>Credentials ({selectedPartner.credentials.length})</h4>
                      {selectedPartner.credentials.map((c: any) => (
                        <div key={c.credentialId} className="detail-row">
                          <span>{c.credentialType}:</span>
                          <span>{c.status} (expires: {formatDate(c.expiresAt)})</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </>
      )}

      {activeTab === 'lick' && (
        <div className="enhanced-section">
          <div className="section-header">
            <h3>LICK Authentication Signatures {selectedPartnerId && <span className="mono">({selectedPartnerId.substring(0, 16)}...)</span>}</h3>
            <div className="action-buttons">
              <button className="action-btn lick" onClick={handleGenerateBatchLick} disabled={!selectedPartnerId || loading}>
                {loading ? 'Generating...' : 'Generate All 21 Variants'}
              </button>
              <button className="action-btn" onClick={() => setActiveTab('partners')}>Back to Partners</button>
            </div>
          </div>
          {!selectedPartnerId && <div className="empty-state">Select a partner from the Partners tab to view LICK signatures</div>}
          {lickSignatures.length > 0 && (
            <div className="data-table">
              <table>
                <thead>
                  <tr>
                    <th>Variant</th><th>Signature</th><th>Key Domain</th><th>Status</th><th>Platform</th><th>Generated</th>
                  </tr>
                </thead>
                <tbody>
                  {lickSignatures.map((sig: any) => (
                    <tr key={sig.id}>
                      <td><span className="lick-variant-badge">{sig.lickVariant}</span></td>
                      <td className="mono" style={{ maxWidth: '200px', overflow: 'hidden', textOverflow: 'ellipsis' }}>{sig.signature?.substring(0, 40)}...</td>
                      <td className="mono">{sig.keyDomain}</td>
                      <td><span className="status-badge" style={{ backgroundColor: sig.status === 'active' ? '#10b981' : sig.status === 'revoked' ? '#ef4444' : '#6b7280' }}>{sig.status}</span></td>
                      <td>{sig.platform || '-'}</td>
                      <td>{formatDate(sig.generatedAt)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {selectedPartnerId && lickSignatures.length === 0 && !loading && (
            <div className="empty-state">No LICK signatures found. Click &quot;Generate All 21 Variants&quot; to create them.</div>
          )}
          <div className="lick-variants-info">
            <h4>All 21 LICK Variants</h4>
            <div className="variant-grid">
              {['universal', 'sovereign', 'omega-ultra', 'celestial', 'genesis', 'transcendental', 'passport', 'symbolic', 'world', 'expert', 'military', 'primeval-grandmaster', 'omega-celestial-sovereign-quantum', 'omega-ultra-prime-infinity', 'celestial-sovereign-quantum', 'totality-imax-global-audit', 'omega-ultra-sovereign-universal', 'omega-celestial', 'novision', 'uv', 'omni-view'].map((v) => (
                <span key={v} className="lick-variant-badge">{v}</span>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'uv' && (
        <div className="enhanced-section">
          <div className="section-header">
            <h3>Universal Verification (UV) {selectedPartnerId && <span className="mono">({selectedPartnerId.substring(0, 16)}...)</span>}</h3>
            <div className="action-buttons">
              <button className="action-btn uv" onClick={handleRunAllUv} disabled={!selectedPartnerId || loading}>
                {loading ? 'Running...' : 'Run All 10 UV Checks'}
              </button>
              <button className="action-btn" onClick={() => setActiveTab('partners')}>Back to Partners</button>
            </div>
          </div>
          {!selectedPartnerId && <div className="empty-state">Select a partner from the Partners tab to view UV checks</div>}
          {uvCompliance && (
            <div className="uv-compliance-summary">
              <h4>Compliance Summary</h4>
              <div className="metrics-grid">
                <div className={`metric-card ${uvCompliance.kycComplete ? '' : 'warn'}`}><div className="metric-value">{uvCompliance.kycComplete ? 'PASS' : 'FAIL'}</div><div className="metric-label">KYC</div></div>
                <div className={`metric-card ${uvCompliance.amlClear ? '' : 'warn'}`}><div className="metric-value">{uvCompliance.amlClear ? 'PASS' : 'FAIL'}</div><div className="metric-label">AML</div></div>
                <div className={`metric-card ${uvCompliance.fatfCompliant ? '' : 'warn'}`}><div className="metric-value">{uvCompliance.fatfCompliant ? 'PASS' : 'FAIL'}</div><div className="metric-label">FATF</div></div>
                <div className={`metric-card ${uvCompliance.sanctionsClear ? '' : 'warn'}`}><div className="metric-value">{uvCompliance.sanctionsClear ? 'PASS' : 'FAIL'}</div><div className="metric-label">Sanctions</div></div>
                <div className={`metric-card ${uvCompliance.pepClear ? '' : 'warn'}`}><div className="metric-value">{uvCompliance.pepClear ? 'PASS' : 'FAIL'}</div><div className="metric-label">PEP</div></div>
                <div className={`metric-card ${uvCompliance.registryVerified ? '' : 'warn'}`}><div className="metric-value">{uvCompliance.registryVerified ? 'PASS' : 'FAIL'}</div><div className="metric-label">Registry</div></div>
                <div className={`metric-card ${uvCompliance.dnsVerified ? '' : 'warn'}`}><div className="metric-value">{uvCompliance.dnsVerified ? 'PASS' : 'FAIL'}</div><div className="metric-label">DNS</div></div>
                <div className={`metric-card ${uvCompliance.ipClean ? '' : 'warn'}`}><div className="metric-value">{uvCompliance.ipClean ? 'PASS' : 'FAIL'}</div><div className="metric-label">IP</div></div>
                <div className={`metric-card ${uvCompliance.documentsAuthentic ? '' : 'warn'}`}><div className="metric-value">{uvCompliance.documentsAuthentic ? 'PASS' : 'FAIL'}</div><div className="metric-label">Documents</div></div>
                <div className={`metric-card ${uvCompliance.financialHealthy ? '' : 'warn'}`}><div className="metric-value">{uvCompliance.financialHealthy ? 'PASS' : 'FAIL'}</div><div className="metric-label">Financial</div></div>
              </div>
              <div className="uv-overall">
                <span>Overall Score: <strong style={{ color: uvCompliance.overallScore >= 80 ? '#10b981' : uvCompliance.overallScore >= 50 ? '#f59e0b' : '#ef4444' }}>{uvCompliance.overallScore?.toFixed(1)}%</strong></span>
                <span className="status-badge" style={{ backgroundColor: uvCompliance.readinessStatus === 'ready' ? '#10b981' : uvCompliance.readinessStatus === 'conditional' ? '#f59e0b' : '#ef4444' }}>{uvCompliance.readinessStatus}</span>
              </div>
            </div>
          )}
          {uvResults.length > 0 && (
            <div className="data-table">
              <table>
                <thead>
                  <tr>
                    <th>UV Variant</th><th>Result</th><th>Details</th><th>Risk</th><th>Source</th><th>Checked</th>
                  </tr>
                </thead>
                <tbody>
                  {uvResults.map((check: any) => (
                    <tr key={check.id}>
                      <td><span className="uv-variant-badge">{check.uvVariant}</span></td>
                      <td><span className="status-badge" style={{ backgroundColor: check.result === 'pass' ? '#10b981' : check.result === 'reject' ? '#ef4444' : '#f59e0b' }}>{check.result}</span></td>
                      <td style={{ maxWidth: '300px', overflow: 'hidden', textOverflow: 'ellipsis' }}>{check.details}</td>
                      <td style={{ color: RISK_COLOR(check.riskContribution * 2) }}>{check.riskContribution?.toFixed(1)}</td>
                      <td className="mono" style={{ fontSize: '11px' }}>{check.dataSource}</td>
                      <td>{formatDate(check.checkedAt)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}

      {activeTab === 'monitoring' && (
        <div className="enhanced-section">
          <div className="section-header">
            <h3>Partner Onboarding Monitoring</h3>
            <button className="refresh-btn" onClick={fetchMonitoringDashboard}>Refresh</button>
          </div>
          {loading ? <div className="loading">Loading monitoring data...</div> : monitoringDashboard && (
            <>
              <div className="metrics-grid">
                <div className="metric-card"><div className="metric-value">{monitoringDashboard.totalApplications}</div><div className="metric-label">Total Applications</div></div>
                <div className="metric-card"><div className="metric-value">{monitoringDashboard.pendingApplications}</div><div className="metric-label">Pending</div></div>
                <div className="metric-card"><div className="metric-value">{monitoringDashboard.approvedApplications}</div><div className="metric-label">Approved</div></div>
                <div className="metric-card warn"><div className="metric-value">{monitoringDashboard.rejectedApplications}</div><div className="metric-label">Rejected</div></div>
                <div className="metric-card"><div className="metric-value">{monitoringDashboard.activeWorkflows}</div><div className="metric-label">Active Workflows</div></div>
                <div className="metric-card"><div className="metric-value" style={{ color: RISK_COLOR(monitoringDashboard.averageRiskScore) }}>{monitoringDashboard.averageRiskScore?.toFixed(1)}</div><div className="metric-label">Avg Risk Score</div></div>
              </div>
              <div className="monitoring-panels">
                <div className="monitoring-panel">
                  <h4>LICK Operations</h4>
                  <div className="detail-row"><span>Total Signatures:</span><span>{monitoringDashboard.totalLickSignatures}</span></div>
                  <div className="detail-row"><span>Active Signatures:</span><span style={{ color: '#10b981' }}>{monitoringDashboard.activeLickSignatures}</span></div>
                </div>
                <div className="monitoring-panel">
                  <h4>UV Verification</h4>
                  <div className="detail-row"><span>Total Checks:</span><span>{monitoringDashboard.totalUvChecks}</span></div>
                  <div className="detail-row"><span>Passed:</span><span style={{ color: '#10b981' }}>{monitoringDashboard.passedUvChecks}</span></div>
                </div>
                <div className="monitoring-panel">
                  <h4>Cross-Integrations</h4>
                  <div className="detail-row"><span>Total:</span><span>{monitoringDashboard.totalCrossIntegrations}</span></div>
                  <div className="detail-row"><span>Successful:</span><span style={{ color: '#10b981' }}>{monitoringDashboard.successfulIntegrations}</span></div>
                </div>
                <div className="monitoring-panel">
                  <h4>Platform Distribution</h4>
                  <div className="detail-row"><span>KoreNet:</span><span>{monitoringDashboard.koreNetPartners}</span></div>
                  <div className="detail-row"><span>KoreNation:</span><span>{monitoringDashboard.koreNationPartners}</span></div>
                  <div className="detail-row"><span>Both:</span><span>{monitoringDashboard.dualPlatformPartners}</span></div>
                </div>
              </div>
              {monitoringPipeline && (
                <div className="pipeline-section">
                  <h4>Pipeline Health: <span className="status-badge" style={{ backgroundColor: '#10b981' }}>{monitoringPipeline.status}</span></h4>
                  <div className="metrics-grid">
                    <div className="metric-card"><div className="metric-value">{monitoringPipeline.approvalRate}%</div><div className="metric-label">Approval Rate</div></div>
                    <div className="metric-card"><div className="metric-value">{monitoringPipeline.queueDepth}</div><div className="metric-label">Queue Depth</div></div>
                  </div>
                  <div className="pipeline-stages">
                    {(monitoringPipeline.stages || []).map((stage: any) => (
                      <div key={stage.stageName} className="pipeline-stage">
                        <span className="stage-name">{stage.stageName}</span>
                        <span className="stage-count">{stage.count}</span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
              {monitoringAlerts.length > 0 && (
                <div className="alerts-section">
                  <h4>Active Alerts ({monitoringAlerts.length})</h4>
                  <div className="data-table">
                    <table>
                      <thead>
                        <tr><th>Type</th><th>Severity</th><th>Message</th><th>Platform</th><th>Time</th></tr>
                      </thead>
                      <tbody>
                        {monitoringAlerts.map((alert: any) => (
                          <tr key={alert.id}>
                            <td>{alert.eventType}</td>
                            <td><span className="status-badge" style={{ backgroundColor: alert.severity === 'critical' ? '#ef4444' : '#f59e0b' }}>{alert.severity}</span></td>
                            <td>{alert.message}</td>
                            <td>{alert.platform || '-'}</td>
                            <td>{formatDate(alert.occurredAt)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </>
          )}
        </div>
      )}
    </div>
  );
}
