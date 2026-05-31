import React, { useState, useEffect, useCallback } from 'react';
import { entityIntegrationService } from '../services/api';
import './EntityIntegrationAdmin.css';
import SovereignBinderButton from './SovereignBinderButton';

interface EntityApplication {
  applicationId: string;
  entityName: string;
  entityClass: string;
  status: string;
  riskScore: number;
  createdAt: string;
  submittedAt: string;
}

interface EntityRecord {
  entityId: string;
  entityName: string;
  entityClass: string;
  status: string;
  riskLevel: string;
  primaryDomain: string;
  createdAt: string;
}

interface Props {
  user: { token: string; email: string; username: string; isVIP: boolean; permissions: string[] };
}

const STATUS_COLORS: Record<string, string> = {
  draft: '#6b7280',
  submitted: '#3b82f6',
  review: '#f59e0b',
  validated: '#10b981',
  provisioning: '#8b5cf6',
  active: '#059669',
  rejected: '#ef4444',
  suspended: '#dc2626',
  deactivated: '#9ca3af',
};

const ENTITY_CLASSES = [
  'core_entity',
  'financial_entity',
  'infrastructure_entity',
  'regulated_entity',
  'consortium_entity',
  'service_entity',
];

const RISK_COLOR = (score: number): string => {
  if (score >= 70) return '#ef4444';
  if (score >= 40) return '#f59e0b';
  return '#10b981';
};

export default function EntityIntegrationAdmin({ user }: Props) {
  const [activeTab, setActiveTab] = useState<'applications' | 'entities' | 'monitoring'>('applications');
  const [applications, setApplications] = useState<EntityApplication[]>([]);
  const [entities, setEntities] = useState<EntityRecord[]>([]);
  const [selectedApp, setSelectedApp] = useState<any>(null);
  const [selectedEntity, setSelectedEntity] = useState<any>(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [classFilter, setClassFilter] = useState('');
  const [page, setPage] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const [reviewNotes, setReviewNotes] = useState('');
  const [loading, setLoading] = useState(false);
  const [monitoringData, setMonitoringData] = useState<any>(null);
  const [reportData, setReportData] = useState<any>(null);

  const fetchApplications = useCallback(async () => {
    setLoading(true);
    try {
      const response = await entityIntegrationService.listApplications(
        user.token, statusFilter || undefined, classFilter || undefined, page
      );
      setApplications(response.applications || []);
      setTotalCount(response.totalCount || 0);
    } catch (err) {
      console.error('Failed to fetch entity applications', err);
    } finally {
      setLoading(false);
    }
  }, [user.token, statusFilter, classFilter, page]);

  const fetchEntities = useCallback(async () => {
    setLoading(true);
    try {
      const response = await entityIntegrationService.getDirectory(user.token);
      setEntities(response.entities || []);
      setTotalCount(response.totalCount || 0);
    } catch (err) {
      console.error('Failed to fetch entities', err);
    } finally {
      setLoading(false);
    }
  }, [user.token]);

  useEffect(() => {
    if (activeTab === 'applications') fetchApplications();
    else if (activeTab === 'entities') fetchEntities();
  }, [activeTab, fetchApplications, fetchEntities]);

  const handleReview = async (action: string) => {
    if (!selectedApp) return;
    try {
      await entityIntegrationService.reviewApplication(
        { applicationId: selectedApp.applicationId, action, notes: reviewNotes },
        user.token
      );
      setReviewNotes('');
      setSelectedApp(null);
      await fetchApplications();
    } catch (err) {
      console.error('Review failed', err);
    }
  };

  const handleOnboard = async (applicationId: string) => {
    try {
      await entityIntegrationService.onboard(applicationId, user.token);
      await fetchApplications();
    } catch (err) {
      console.error('Onboarding failed', err);
    }
  };

  const handleSuspend = async (entityId: string) => {
    try {
      await entityIntegrationService.suspendEntity(entityId, reviewNotes || 'Admin action', user.token);
      setReviewNotes('');
      await fetchEntities();
    } catch (err) {
      console.error('Suspend failed', err);
    }
  };

  const handleReactivate = async (entityId: string) => {
    try {
      await entityIntegrationService.reactivateEntity(entityId, user.token);
      await fetchEntities();
    } catch (err) {
      console.error('Reactivate failed', err);
    }
  };

  const handleViewMonitoring = async (entityId: string) => {
    try {
      const data = await entityIntegrationService.getMonitoring(entityId, user.token);
      setMonitoringData(data);
      setActiveTab('monitoring');
    } catch (err) {
      console.error('Failed to fetch monitoring', err);
    }
  };

  const handleAssessRisk = async (entityId: string) => {
    try {
      await entityIntegrationService.assessRisk(entityId, user.token);
      await fetchEntities();
    } catch (err) {
      console.error('Risk assessment failed', err);
    }
  };

  const handleGenerateReport = async (entityId: string, reportType: string) => {
    try {
      const data = await entityIntegrationService.generateReport({ entityId, reportType }, user.token);
      setReportData(data);
    } catch (err) {
      console.error('Report generation failed', err);
    }
  };

  const formatDate = (dateStr: string) => {
    if (!dateStr) return '-';
    return new Date(dateStr).toLocaleString();
  };

  return (
    <div className="entity-admin">
      <div className="admin-header">
        <h2>Entity Integration Platform</h2>
        <div className="tab-bar">
          <button className={`tab-btn ${activeTab === 'applications' ? 'active' : ''}`} onClick={() => setActiveTab('applications')}>
            Applications
          </button>
          <button className={`tab-btn ${activeTab === 'entities' ? 'active' : ''}`} onClick={() => setActiveTab('entities')}>
            Entities
          </button>
          <button className={`tab-btn ${activeTab === 'monitoring' ? 'active' : ''}`} onClick={() => setActiveTab('monitoring')}>
            Monitoring
          </button>
        </div>
      </div>

      {activeTab === 'monitoring' && monitoringData && (
        <div>
          <div className="metrics-grid">
            <div className="metric-card">
              <div className="metric-value">{monitoringData.latencyMs?.toFixed(0) || 0}ms</div>
              <div className="metric-label">Latency</div>
            </div>
            <div className="metric-card">
              <div className="metric-value">{monitoringData.throughputTps?.toFixed(1) || 0}</div>
              <div className="metric-label">Throughput (TPS)</div>
            </div>
            <div className={`metric-card ${(monitoringData.errorRate || 0) > 5 ? 'danger' : ''}`}>
              <div className="metric-value" style={{ color: (monitoringData.errorRate || 0) > 5 ? '#ef4444' : '#10b981' }}>
                {monitoringData.errorRate?.toFixed(2) || 0}%
              </div>
              <div className="metric-label">Error Rate</div>
            </div>
            <div className="metric-card">
              <div className="metric-value">{monitoringData.healthStatus || 'unknown'}</div>
              <div className="metric-label">Health</div>
            </div>
            <div className="metric-card">
              <div className="metric-value">{monitoringData.activeIntegrations || 0}</div>
              <div className="metric-label">Integrations</div>
            </div>
            <div className={`metric-card ${(monitoringData.anomalyCount || 0) > 0 ? 'warn' : ''}`}>
              <div className="metric-value">{monitoringData.anomalyCount || 0}</div>
              <div className="metric-label">Anomalies</div>
            </div>
          </div>
          {monitoringData.integrationStatuses && monitoringData.integrationStatuses.length > 0 && (
            <div className="detail-section" style={{ marginBottom: 16 }}>
              <h4>Integration Health</h4>
              {monitoringData.integrationStatuses.map((s: any, i: number) => (
                <div key={i} className="integration-card">
                  <span>{s.integrationName || s.integrationId} ({s.protocol})</span>
                  <span className="status-badge" style={{ backgroundColor: STATUS_COLORS[s.status] || '#6b7280' }}>{s.status}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {activeTab === 'applications' && (
        <>
          <div className="filters">
            <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }} title="Application status filter" aria-label="Application status filter">
              <option value="">All Statuses</option>
              <option value="submitted">Submitted</option>
              <option value="review">Under Review</option>
              <option value="validated">Validated</option>
              <option value="provisioning">Provisioning</option>
              <option value="active">Active</option>
              <option value="rejected">Rejected</option>
            </select>
            <select value={classFilter} onChange={(e) => { setClassFilter(e.target.value); setPage(1); }} title="Application class filter" aria-label="Application class filter">
              <option value="">All Classes</option>
              {ENTITY_CLASSES.map(c => (
                <option key={c} value={c}>{c.replace('_', ' ').toUpperCase()}</option>
              ))}
            </select>
            <button onClick={fetchApplications} className="refresh-btn">Refresh</button>
          </div>

          {loading ? <div className="loading">Loading...</div> : (
            <div className="data-table">
              <table>
                <thead>
                  <tr>
                    <th>ID</th><th>Entity Name</th><th>Class</th><th>Status</th><th>Risk</th><th>Submitted</th><th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {applications.map((app) => (
                    <tr key={app.applicationId}>
                      <td className="mono">{app.applicationId.substring(0, 12)}...</td>
                      <td>{app.entityName}</td>
                      <td><span className={`class-badge ${app.entityClass}`}>{app.entityClass.replace('_', ' ')}</span></td>
                      <td><span className="status-badge" style={{ backgroundColor: STATUS_COLORS[app.status] }}>{app.status}</span></td>
                      <td style={{ color: RISK_COLOR(app.riskScore), fontWeight: 'bold' }}>{app.riskScore?.toFixed(1)}</td>
                      <td>{formatDate(app.submittedAt)}</td>
                      <td>
                        <button className="view-btn" onClick={() => setSelectedApp(app)}>View</button>
                        {app.status === 'validated' && (
                          <button className="action-btn-sm activate" onClick={() => handleOnboard(app.applicationId)}>Onboard</button>
                        )}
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
                  <h3>{selectedApp.entityName}</h3>
                  <button className="close-btn" onClick={() => setSelectedApp(null)}>X</button>
                </div>
                <div className="detail-grid">
                  <div className="detail-section">
                    <h4>Application Details</h4>
                    <div className="detail-row"><span>ID:</span><span>{selectedApp.applicationId}</span></div>
                    <div className="detail-row"><span>Entity Name:</span><span>{selectedApp.entityName}</span></div>
                    <div className="detail-row"><span>Entity Class:</span><span className={`class-badge ${selectedApp.entityClass}`}>{selectedApp.entityClass.replace('_', ' ')}</span></div>
                    <div className="detail-row"><span>Status:</span><span className="status-badge" style={{ backgroundColor: STATUS_COLORS[selectedApp.status] }}>{selectedApp.status}</span></div>
                    <div className="detail-row"><span>Risk Score:</span><span style={{ color: RISK_COLOR(selectedApp.riskScore || 0), fontWeight: 'bold' }}>{selectedApp.riskScore?.toFixed(1)}</span></div>
                    <div className="detail-row"><span>Created:</span><span>{formatDate(selectedApp.createdAt)}</span></div>
                  </div>
                </div>
                <div className="review-actions">
                  <h4>Review Actions</h4>
                  <textarea placeholder="Review notes..." value={reviewNotes} onChange={(e) => setReviewNotes(e.target.value)} />
                  <div className="action-buttons">
                    {selectedApp.status === 'submitted' && (
                      <button className="action-btn review" onClick={() => handleReview('start_review')}>Start Review</button>
                    )}
                    {(selectedApp.status === 'review' || selectedApp.status === 'submitted') && (
                      <>
                        <button className="action-btn approve" onClick={() => handleReview('approve')}>Approve</button>
                        <button className="action-btn reject" onClick={() => handleReview('reject')}>Reject</button>
                        <button className="action-btn info" onClick={() => handleReview('request_info')}>Request Info</button>
                      </>
                    )}
                    {selectedApp.status === 'validated' && (
                      <button className="action-btn provision" onClick={() => handleOnboard(selectedApp.applicationId)}>Onboard Entity</button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </>
      )}

      {activeTab === 'entities' && (
        <>
          <div className="filters">
            <select value={classFilter} onChange={(e) => { setClassFilter(e.target.value); }} title="Entity class filter" aria-label="Entity class filter">
              <option value="">All Classes</option>
              {ENTITY_CLASSES.map(c => (
                <option key={c} value={c}>{c.replace('_', ' ').toUpperCase()}</option>
              ))}
            </select>
            <button onClick={fetchEntities} className="refresh-btn">Refresh</button>
          </div>

          {loading ? <div className="loading">Loading...</div> : (
            <div className="data-table">
              <table>
                <thead>
                  <tr>
                    <th>Entity ID</th><th>Name</th><th>Class</th><th>Status</th><th>Risk</th><th>Domain</th><th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {entities
                    .filter(e => !classFilter || e.entityClass === classFilter)
                    .map((entity) => (
                    <tr key={entity.entityId}>
                      <td className="mono">{entity.entityId.substring(0, 12)}...</td>
                      <td>{entity.entityName}</td>
                      <td><span className={`class-badge ${entity.entityClass}`}>{entity.entityClass.replace('_', ' ')}</span></td>
                      <td><span className="status-badge" style={{ backgroundColor: STATUS_COLORS[entity.status] }}>{entity.status}</span></td>
                      <td>{entity.riskLevel}</td>
                      <td className="mono">{entity.primaryDomain}</td>
                      <td>
                        <button className="action-btn-sm report" onClick={() => handleViewMonitoring(entity.entityId)}>Monitor</button>
                        <button className="action-btn-sm risk" onClick={() => handleAssessRisk(entity.entityId)}>Risk</button>
                        <SovereignBinderButton
                          binderType="record"
                          title={`${entity.entityName} entity binder`}
                          primaryId={entity.entityId}
                          subtitle={`Entity directory binder for ${entity.primaryDomain}`}
                          badges={['ENTITY', entity.status.toUpperCase(), entity.entityClass.toUpperCase()]}
                          data={entity}
                          className="action-btn-sm report"
                          label="Binder"
                        />
                        {entity.status === 'active' && (
                          <button className="action-btn-sm suspend" onClick={() => handleSuspend(entity.entityId)}>Suspend</button>
                        )}
                        {entity.status === 'suspended' && (
                          <button className="action-btn-sm activate" onClick={() => handleReactivate(entity.entityId)}>Reactivate</button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}

          {selectedEntity && (
            <div className="detail-modal-overlay" onClick={() => setSelectedEntity(null)}>
              <div className="detail-modal" onClick={(e) => e.stopPropagation()}>
                <div className="modal-header">
                  <h3>{selectedEntity.entityName}</h3>
                  <button className="close-btn" onClick={() => setSelectedEntity(null)}>X</button>
                </div>
                <div className="detail-grid">
                  <div className="detail-section">
                    <h4>Entity Details</h4>
                    <div className="detail-row"><span>Entity ID:</span><span>{selectedEntity.entityId}</span></div>
                    <div className="detail-row"><span>Name:</span><span>{selectedEntity.entityName}</span></div>
                    <div className="detail-row"><span>Class:</span><span className={`class-badge ${selectedEntity.entityClass}`}>{selectedEntity.entityClass.replace('_', ' ')}</span></div>
                    <div className="detail-row"><span>Status:</span><span className="status-badge" style={{ backgroundColor: STATUS_COLORS[selectedEntity.status] }}>{selectedEntity.status}</span></div>
                    <div className="detail-row"><span>Domain:</span><span>{selectedEntity.primaryDomain}</span></div>
                  </div>
                </div>
                <div className="action-buttons" style={{ marginTop: 16 }}>
                  <button className="action-btn monitor" onClick={() => handleViewMonitoring(selectedEntity.entityId)}>View Monitoring</button>
                  <button className="action-btn review" onClick={() => handleGenerateReport(selectedEntity.entityId, 'health')}>Health Report</button>
                  <button className="action-btn info" onClick={() => handleGenerateReport(selectedEntity.entityId, 'risk_posture')}>Risk Report</button>
                  <button className="action-btn approve" onClick={() => handleGenerateReport(selectedEntity.entityId, 'compliance')}>Compliance Report</button>
                </div>
              </div>
            </div>
          )}

          {reportData && (
            <div className="report-section">
              <div className="report-section-header">
                <h4>Generated Report</h4>
                <div className="report-section-actions">
                  <SovereignBinderButton
                    binderType="report"
                    title="Entity integration report binder"
                    primaryId={selectedEntity?.entityId || selectedApp?.applicationId || 'entity-report'}
                    subtitle="Generated entity integration report binder"
                    badges={['REPORT', 'ENTITY_INTEGRATION', 'LIVE']}
                    data={reportData}
                    className="action-btn-sm report"
                  />
                  <button className="close-btn" onClick={() => setReportData(null)}>X</button>
                </div>
              </div>
              <pre>{JSON.stringify(reportData, null, 2)}</pre>
            </div>
          )}
        </>
      )}
    </div>
  );
}
