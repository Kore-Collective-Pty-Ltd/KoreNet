import React, { useState, useEffect, useCallback } from 'react';
import { partnerIntegrationService } from '../services/api';
import './PartnerIntegrationAdmin.css';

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
  const [activeTab, setActiveTab] = useState<'applications' | 'partners' | 'platform'>('applications');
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

  const fetchApplications = useCallback(async () => {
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

  useEffect(() => {
    if (activeTab === 'applications') fetchApplications();
    else if (activeTab === 'partners') fetchPartners();
    else if (activeTab === 'platform') fetchPlatformReport();
  }, [activeTab, fetchApplications, fetchPartners, fetchPlatformReport]);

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
          <button className={`tab-btn ${activeTab === 'platform' ? 'active' : ''}`} onClick={() => setActiveTab('platform')}>
            Platform Report
          </button>
        </div>
      </div>

      {activeTab === 'platform' && platformReport && (
        <div className="platform-report">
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
            <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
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
                      <td><button className="view-btn" onClick={() => viewApplicationDetail(app.applicationId)}>View</button></td>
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
            <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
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
    </div>
  );
}
