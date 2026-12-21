import React, { useState, useEffect, useCallback } from 'react';
import { bankOnboardingService } from '../services/api';
import './BankOnboardingAdmin.css';

interface BankApplication {
  applicationId: string;
  institutionName: string;
  institutionType: string;
  jurisdictionCountry: string;
  status: string;
  riskScore: number;
  validationResult: string;
  createdAt: string;
  submittedAt: string;
  submittedByEmail: string;
}

interface ApplicationDetail {
  applicationId: string;
  institutionName: string;
  institutionType: string;
  swiftBic: string;
  legalEntityIdentifier: string;
  registrationNumber: string;
  jurisdictionCountry: string;
  headquartersAddress: string;
  website: string;
  status: string;
  riskScore: number;
  validationResult: string;
  validationDetails: string;
  railsCapabilities: string;
  contactMatrix: string;
  complianceStack: string;
  ipRanges: string;
  requestedModules: string;
  submittedByEmail: string;
  submittedByName: string;
  createdAt: string;
  submittedAt: string;
  reviewedAt: string;
  reviewedBy: string;
  reviewNotes: string;
  documents: Array<{
    documentId: string;
    fileName: string;
    contentType: string;
    fileSizeBytes: number;
    scanStatus: string;
    documentType: string;
    uploadedAt: string;
  }>;
  auditTrail: Array<{
    eventType: string;
    actor: string;
    eventData: string;
    occurredAt: string;
  }>;
}

interface OnboardingMetrics {
  telemetry: {
    totalSubmissions: number;
    submissionsLastHour: number;
    submissionsLastDay: number;
    invalidPayloads: number;
    fraudIndicators: number;
    passedValidation: number;
    manualReview: number;
    rejected: number;
    documentUploads: number;
    averageRiskScore: number;
  };
  applicationsByStatus: Array<{ status: string; count: number }>;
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
  rejected: '#ef4444',
};

const RISK_COLORS = (score: number): string => {
  if (score >= 70) return '#ef4444';
  if (score >= 40) return '#f59e0b';
  return '#10b981';
};

export default function BankOnboardingAdmin({ user }: Props) {
  const [applications, setApplications] = useState<BankApplication[]>([]);
  const [selectedApp, setSelectedApp] = useState<ApplicationDetail | null>(null);
  const [metrics, setMetrics] = useState<OnboardingMetrics | null>(null);
  const [statusFilter, setStatusFilter] = useState<string>('');
  const [searchQuery, setSearchQuery] = useState<string>('');
  const [page, setPage] = useState(1);
  const [totalCount, setTotalCount] = useState(0);
  const [reviewNotes, setReviewNotes] = useState('');
  const [activeTab, setActiveTab] = useState<'applications' | 'metrics'>('applications');
  const [loading, setLoading] = useState(false);

  const fetchApplications = useCallback(async () => {
    setLoading(true);
    try {
      const response = await bankOnboardingService.listApplications(
        user.token, statusFilter, searchQuery, page
      );
      setApplications(response.applications || []);
      setTotalCount(response.totalCount || 0);
    } catch (err) {
      console.error('Failed to fetch applications', err);
    } finally {
      setLoading(false);
    }
  }, [user.token, statusFilter, searchQuery, page]);

  const fetchMetrics = useCallback(async () => {
    try {
      const response = await bankOnboardingService.getMetrics(user.token);
      setMetrics(response);
    } catch (err) {
      console.error('Failed to fetch metrics', err);
    }
  }, [user.token]);

  useEffect(() => {
    fetchApplications();
    fetchMetrics();
  }, [fetchApplications, fetchMetrics]);

  const viewDetail = async (applicationId: string) => {
    try {
      const detail = await bankOnboardingService.getApplicationDetail(applicationId, user.token);
      setSelectedApp(detail);
    } catch (err) {
      console.error('Failed to fetch detail', err);
    }
  };

  const handleReview = async (action: string) => {
    if (!selectedApp) return;
    try {
      await bankOnboardingService.reviewApplication(
        selectedApp.applicationId, { action, notes: reviewNotes }, user.token
      );
      setReviewNotes('');
      await viewDetail(selectedApp.applicationId);
      await fetchApplications();
    } catch (err) {
      console.error('Review failed', err);
    }
  };

  const formatDate = (dateStr: string) => {
    if (!dateStr) return '-';
    return new Date(dateStr).toLocaleString();
  };

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1048576) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / 1048576).toFixed(1)} MB`;
  };

  return (
    <div className="bank-onboarding-admin">
      <div className="admin-header">
        <h2>Bank Onboarding Administration</h2>
        <div className="tab-bar">
          <button
            className={`tab-btn ${activeTab === 'applications' ? 'active' : ''}`}
            onClick={() => setActiveTab('applications')}
          >
            Applications
          </button>
          <button
            className={`tab-btn ${activeTab === 'metrics' ? 'active' : ''}`}
            onClick={() => setActiveTab('metrics')}
          >
            Metrics
          </button>
        </div>
      </div>

      {activeTab === 'metrics' && metrics && (
        <div className="metrics-panel">
          <div className="metrics-grid">
            <div className="metric-card">
              <div className="metric-value">{metrics.telemetry.totalSubmissions}</div>
              <div className="metric-label">Total Submissions</div>
            </div>
            <div className="metric-card">
              <div className="metric-value">{metrics.telemetry.submissionsLastHour}</div>
              <div className="metric-label">Last Hour</div>
            </div>
            <div className="metric-card">
              <div className="metric-value">{metrics.telemetry.submissionsLastDay}</div>
              <div className="metric-label">Last 24h</div>
            </div>
            <div className="metric-card warn">
              <div className="metric-value">{metrics.telemetry.invalidPayloads}</div>
              <div className="metric-label">Invalid Payloads</div>
            </div>
            <div className="metric-card danger">
              <div className="metric-value">{metrics.telemetry.fraudIndicators}</div>
              <div className="metric-label">Fraud Indicators</div>
            </div>
            <div className="metric-card">
              <div className="metric-value">{metrics.telemetry.averageRiskScore.toFixed(1)}</div>
              <div className="metric-label">Avg Risk Score</div>
            </div>
          </div>
          <div className="status-breakdown">
            <h3>Applications by Status</h3>
            <div className="status-bars">
              {metrics.applicationsByStatus.map((s) => (
                <div key={s.status} className="status-bar-row">
                  <span className="status-label" style={{ color: STATUS_COLORS[s.status] || '#6b7280' }}>
                    {s.status}
                  </span>
                  <div className="status-bar">
                    <div
                      className="status-bar-fill"
                      style={{
                        width: `${Math.min((s.count / Math.max(totalCount, 1)) * 100, 100)}%`,
                        backgroundColor: STATUS_COLORS[s.status] || '#6b7280',
                      }}
                    />
                  </div>
                  <span className="status-count">{s.count}</span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}

      {activeTab === 'applications' && (
        <>
          <div className="filters">
            <select value={statusFilter} onChange={(e) => { setStatusFilter(e.target.value); setPage(1); }}>
              <option value="">All Statuses</option>
              <option value="draft">Draft</option>
              <option value="submitted">Submitted</option>
              <option value="under_review">Under Review</option>
              <option value="validated">Validated</option>
              <option value="provisioning">Provisioning</option>
              <option value="activated">Activated</option>
              <option value="rejected">Rejected</option>
            </select>
            <input
              type="text"
              placeholder="Search institution or email..."
              value={searchQuery}
              onChange={(e) => { setSearchQuery(e.target.value); setPage(1); }}
            />
            <button onClick={fetchApplications} className="refresh-btn">Refresh</button>
          </div>

          {loading ? (
            <div className="loading">Loading applications...</div>
          ) : (
            <div className="applications-table">
              <table>
                <thead>
                  <tr>
                    <th>Application ID</th>
                    <th>Institution</th>
                    <th>Country</th>
                    <th>Status</th>
                    <th>Risk Score</th>
                    <th>Validation</th>
                    <th>Submitted</th>
                    <th>Actions</th>
                  </tr>
                </thead>
                <tbody>
                  {applications.map((app) => (
                    <tr key={app.applicationId} onClick={() => viewDetail(app.applicationId)}>
                      <td className="app-id">{app.applicationId.substring(0, 16)}...</td>
                      <td>{app.institutionName}</td>
                      <td>{app.jurisdictionCountry}</td>
                      <td>
                        <span className="status-badge" style={{ backgroundColor: STATUS_COLORS[app.status] }}>
                          {app.status}
                        </span>
                      </td>
                      <td>
                        <span style={{ color: RISK_COLORS(app.riskScore), fontWeight: 'bold' }}>
                          {app.riskScore?.toFixed(1)}
                        </span>
                      </td>
                      <td>{app.validationResult || '-'}</td>
                      <td>{formatDate(app.submittedAt)}</td>
                      <td>
                        <button className="view-btn" onClick={(e) => { e.stopPropagation(); viewDetail(app.applicationId); }}>
                          View
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
              <div className="pagination">
                <button disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</button>
                <span>Page {page} ({totalCount} total)</span>
                <button disabled={applications.length < 20} onClick={() => setPage(page + 1)}>Next</button>
              </div>
            </div>
          )}

          {selectedApp && (
            <div className="detail-modal-overlay" onClick={() => setSelectedApp(null)}>
              <div className="detail-modal" onClick={(e) => e.stopPropagation()}>
                <div className="modal-header">
                  <h3>{selectedApp.institutionName}</h3>
                  <button className="close-btn" onClick={() => setSelectedApp(null)}>X</button>
                </div>

                <div className="detail-grid">
                  <div className="detail-section">
                    <h4>Institution Details</h4>
                    <div className="detail-row"><span>ID:</span><span>{selectedApp.applicationId}</span></div>
                    <div className="detail-row"><span>Type:</span><span>{selectedApp.institutionType}</span></div>
                    <div className="detail-row"><span>SWIFT/BIC:</span><span>{selectedApp.swiftBic}</span></div>
                    <div className="detail-row"><span>LEI:</span><span>{selectedApp.legalEntityIdentifier}</span></div>
                    <div className="detail-row"><span>Registration:</span><span>{selectedApp.registrationNumber}</span></div>
                    <div className="detail-row"><span>Country:</span><span>{selectedApp.jurisdictionCountry}</span></div>
                    <div className="detail-row"><span>Address:</span><span>{selectedApp.headquartersAddress}</span></div>
                    <div className="detail-row"><span>Website:</span><span>{selectedApp.website}</span></div>
                  </div>

                  <div className="detail-section">
                    <h4>Status & Risk</h4>
                    <div className="detail-row">
                      <span>Status:</span>
                      <span className="status-badge" style={{ backgroundColor: STATUS_COLORS[selectedApp.status] }}>
                        {selectedApp.status}
                      </span>
                    </div>
                    <div className="detail-row">
                      <span>Risk Score:</span>
                      <span style={{ color: RISK_COLORS(selectedApp.riskScore), fontWeight: 'bold', fontSize: '1.2em' }}>
                        {selectedApp.riskScore?.toFixed(1)}
                      </span>
                    </div>
                    <div className="detail-row"><span>Validation:</span><span>{selectedApp.validationResult}</span></div>
                    <div className="detail-row"><span>Submitted By:</span><span>{selectedApp.submittedByName} ({selectedApp.submittedByEmail})</span></div>
                    <div className="detail-row"><span>Submitted:</span><span>{formatDate(selectedApp.submittedAt)}</span></div>
                    {selectedApp.reviewedBy && (
                      <>
                        <div className="detail-row"><span>Reviewed By:</span><span>{selectedApp.reviewedBy}</span></div>
                        <div className="detail-row"><span>Reviewed:</span><span>{formatDate(selectedApp.reviewedAt)}</span></div>
                        <div className="detail-row"><span>Notes:</span><span>{selectedApp.reviewNotes}</span></div>
                      </>
                    )}
                  </div>
                </div>

                {selectedApp.documents && selectedApp.documents.length > 0 && (
                  <div className="detail-section">
                    <h4>Documents ({selectedApp.documents.length})</h4>
                    <table className="docs-table">
                      <thead>
                        <tr><th>File</th><th>Type</th><th>Size</th><th>Scan</th><th>Uploaded</th></tr>
                      </thead>
                      <tbody>
                        {selectedApp.documents.map((doc) => (
                          <tr key={doc.documentId}>
                            <td>{doc.fileName}</td>
                            <td>{doc.documentType}</td>
                            <td>{formatBytes(doc.fileSizeBytes)}</td>
                            <td className={`scan-${doc.scanStatus}`}>{doc.scanStatus}</td>
                            <td>{formatDate(doc.uploadedAt)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {selectedApp.auditTrail && selectedApp.auditTrail.length > 0 && (
                  <div className="detail-section">
                    <h4>Audit Trail</h4>
                    <div className="audit-trail">
                      {selectedApp.auditTrail.map((evt, i) => (
                        <div key={i} className="audit-event">
                          <span className="audit-time">{formatDate(evt.occurredAt)}</span>
                          <span className="audit-type">{evt.eventType}</span>
                          <span className="audit-actor">{evt.actor}</span>
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div className="review-actions">
                  <h4>Review Actions</h4>
                  <textarea
                    placeholder="Review notes..."
                    value={reviewNotes}
                    onChange={(e) => setReviewNotes(e.target.value)}
                  />
                  <div className="action-buttons">
                    {selectedApp.status === 'submitted' && (
                      <button className="action-btn review" onClick={() => handleReview('begin_review')}>
                        Begin Review
                      </button>
                    )}
                    {(selectedApp.status === 'under_review' || selectedApp.status === 'submitted') && (
                      <>
                        <button className="action-btn approve" onClick={() => handleReview('approve')}>
                          Approve
                        </button>
                        <button className="action-btn reject" onClick={() => handleReview('reject')}>
                          Reject
                        </button>
                        <button className="action-btn info" onClick={() => handleReview('request_info')}>
                          Request Info
                        </button>
                      </>
                    )}
                    {selectedApp.status === 'validated' && (
                      <button className="action-btn provision" onClick={() => handleReview('provision')}>
                        Begin Provisioning
                      </button>
                    )}
                    {selectedApp.status === 'provisioning' && (
                      <button className="action-btn activate" onClick={() => handleReview('activate')}>
                        Activate
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
