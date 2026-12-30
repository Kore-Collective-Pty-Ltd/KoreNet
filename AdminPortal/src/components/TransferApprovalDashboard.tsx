import React, { useEffect, useMemo, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { approvalQueuePath, isExactQueueResponse, matchesHandoff, parseApprovalHandoff } from './approvalHandoff';

interface TransferApprovalDashboardProps {
  user: {
    username: string;
    role: string;
    koreId?: string;
  };
  token: string;
  onUserAction?: (action: string) => void;
}

type ApprovalStatus = 'PENDING_CHECKER' | 'BLOCKED' | 'APPROVED_FOR_RELEASE' | 'REJECTED' | 'CANCELLED' | 'EXPIRED';

interface ApprovalRequest {
  id: string;
  mode: 'Treasury to Nostro' | 'SWIFT Payment';
  source: string;
  destinationBic: string;
  beneficiary: string;
  beneficiaryAccount: string;
  amount: string;
  createdBy: string;
  createdAt: string;
  status: ApprovalStatus;
  blockers: string[];
  auditTrail: string[];
  complianceSummary: string;
}
interface ApprovalApiResponse {
  id: string;
  requestId: string;
  status: ApprovalStatus;
  requestedBy: string;
  approvedBy?: string;
  createdAt: string;
  expiresAt?: string;
  requestMode: string;
  source: string;
  destinationBic: string;
  beneficiary: string;
  beneficiaryAccount: string;
  amount: string;
  currency: string;
  complianceSummary: string;
  blockers: string[];
  auditTrail: string[];
}

export const TransferApprovalDashboard: React.FC<TransferApprovalDashboardProps> = ({ user, token, onUserAction }) => {
  const { search } = useLocation();
  const handoff = useMemo(() => parseApprovalHandoff(search), [search]);
  const exactRequestId = handoff.kind === 'exact' ? handoff.requestId : null;
  const [statusFilter, setStatusFilter] = useState<'ALL' | ApprovalStatus>('ALL');
  const [requests, setRequests] = useState<ApprovalRequest[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    let active = true;
    const loadQueue = async () => {
      setIsLoading(true);
      setError('');
      setRequests([]);
      setSelectedId(null);
      const apiBase = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

      try {
        const path = approvalQueuePath(handoff);
        const response = await fetch(apiBase + path, {
          signal: controller.signal,
          headers: {
            Authorization: `Bearer ${token}`,
          },
        });

        if (!response.ok) {
          throw new Error(exactRequestId !== null && response.status === 404
            ? 'This exact request is not currently assigned to your authenticated decision identity.'
            : 'Unable to load approval queue: HTTP ' + response.status);
        }

        const items = await response.json() as ApprovalApiResponse[];
        if (!isExactQueueResponse(items, handoff)) {
          throw new Error('The exact approval request could not be verified.');
        }
        const mapped = items.map(item => ({
          id: item.id,
          mode: item.requestMode === 'SWIFT Payment Request' ? 'SWIFT Payment' : 'Treasury to Nostro',
          source: item.source,
          destinationBic: item.destinationBic,
          beneficiary: item.beneficiary,
          beneficiaryAccount: item.beneficiaryAccount,
          amount: `${item.amount} ${item.currency}`.trim(),
          createdBy: item.requestedBy,
          createdAt: item.createdAt,
          status: item.status,
          blockers: item.blockers,
          auditTrail: item.auditTrail,
          complianceSummary: item.complianceSummary,
        } satisfies ApprovalRequest));

        if (!active) return;
        setRequests(mapped);
        setSelectedId(exactRequestId !== null ? exactRequestId : null);
      } catch (loadError) {
        if (active) setError(loadError instanceof Error ? loadError.message : 'Unable to load approval queue.');
      } finally {
        if (active) setIsLoading(false);
      }
    };

    void loadQueue();
    return () => {
      active = false;
      controller.abort();
    };
  }, [token, handoff, exactRequestId]);

  const visibleRequests = useMemo(() => requests.filter(request => matchesHandoff(request.id, handoff)), [requests, handoff]);
  const filteredRequests = useMemo(() => statusFilter === 'ALL'
    ? visibleRequests
    : visibleRequests.filter(request => request.status === statusFilter), [visibleRequests, statusFilter]);

  const selectedRequest = filteredRequests.find(request => request.id === selectedId &&
    (exactRequestId === null || request.id === exactRequestId)) ?? null;

  const metrics = useMemo(() => ({
    pending: visibleRequests.filter(request => request.status === 'PENDING_CHECKER').length,
    blocked: visibleRequests.filter(request => request.status === 'BLOCKED').length,
    approved: visibleRequests.filter(request => request.status === 'APPROVED_FOR_RELEASE').length,
    rejected: visibleRequests.filter(request => request.status === 'REJECTED').length,
  }), [visibleRequests]);

  const applyAction = async (requestId: string, action: 'approve' | 'reject') => {
    if (!matchesHandoff(requestId, handoff)) {
      setError('Exact request mismatch; no decision submitted.');
      return;
    }
    const apiBase = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

    try {
      const response = await fetch(`${apiBase}/api/v1/approvals/${encodeURIComponent(requestId)}/${action}`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({ actorName: user.username }),
      });

      if (!response.ok) {
        const failureText = await response.text();
        throw new Error(failureText || `Unable to ${action} request.`);
      }

      const updated = await response.json() as ApprovalApiResponse;
      setRequests(prev => prev.map(request => (
        request.id === requestId
          ? {
              id: updated.id,
              mode: updated.requestMode === 'SWIFT Payment Request' ? 'SWIFT Payment' : 'Treasury to Nostro',
              source: updated.source,
              destinationBic: updated.destinationBic,
              beneficiary: updated.beneficiary,
              beneficiaryAccount: updated.beneficiaryAccount,
              amount: `${updated.amount} ${updated.currency}`.trim(),
              createdBy: updated.requestedBy,
              createdAt: updated.createdAt,
              status: updated.status,
              blockers: updated.blockers,
              auditTrail: updated.auditTrail,
              complianceSummary: updated.complianceSummary,
            }
          : request
      )));
      onUserAction?.(`${action}d request ${requestId}`);
    } catch (actionError) {
      setError(actionError instanceof Error ? actionError.message : `Unable to ${action} request.`);
    }
  };

  const setFilter = (value: 'ALL' | ApprovalStatus) => {
    setStatusFilter(value);
    onUserAction?.(`Filtered approvals dashboard to ${value}`);
  };

  return (
    <div className="approval-console">
      <div className="approval-console__header">
        <div>
          <h1>Request Approvals Console</h1>
          {exactRequestId !== null && <p>Exact request handoff: {exactRequestId}. Decision policy is rechecked by the owning API.</p>}
          <p>Four-eyes review for treasury-to-nostro and SWIFT payment requests. This console does not execute transfers.</p>
        </div>
        <div className="approval-console__identity">
          <span className="approval-console__chip">Checker: {user.username}</span>
          <span className="approval-console__chip muted">Role: {user.role}</span>
        </div>
      </div>

      <div className="approval-console__metrics">
        <div className="approval-metric">
          <span className="approval-metric__label">Pending Checker</span>
          <strong>{metrics.pending}</strong>
        </div>
        <div className="approval-metric warning">
          <span className="approval-metric__label">Blocked</span>
          <strong>{metrics.blocked}</strong>
        </div>
        <div className="approval-metric success">
          <span className="approval-metric__label">Approved For Release</span>
          <strong>{metrics.approved}</strong>
        </div>
        <div className="approval-metric warning">
          <span className="approval-metric__label">Rejected</span>
          <strong>{metrics.rejected}</strong>
        </div>
      </div>

      <div className="approval-console__filters">
        <button className={statusFilter === 'ALL' ? 'active' : ''} onClick={() => setFilter('ALL')}>All</button>
        <button className={statusFilter === 'PENDING_CHECKER' ? 'active' : ''} onClick={() => setFilter('PENDING_CHECKER')}>Pending</button>
        <button className={statusFilter === 'BLOCKED' ? 'active' : ''} onClick={() => setFilter('BLOCKED')}>Blocked</button>
        <button className={statusFilter === 'APPROVED_FOR_RELEASE' ? 'active' : ''} onClick={() => setFilter('APPROVED_FOR_RELEASE')}>Approved</button>
        <button className={statusFilter === 'REJECTED' ? 'active' : ''} onClick={() => setFilter('REJECTED')}>Rejected</button>
      </div>

      {error && <div className="swift-error">{error}</div>}

      <div className="approval-console__grid">
        <section className="approval-console__queue">
          <h2>Approval Queue</h2>
          <div className="approval-queue-list">
            {isLoading && <div className="approval-detail-card empty">Loading queue...</div>}
            {filteredRequests.map(request => (
              <button
                key={request.id}
                className={`approval-queue-item ${selectedRequest?.id === request.id ? 'selected' : ''}`}
                onClick={() => {
                  setSelectedId(request.id);
                  onUserAction?.(`Viewed request ${request.id}`);
                }}
              >
                <div className="approval-queue-item__row">
                  <strong>{request.id}</strong>
                  <span className={`approval-status ${request.status.toLowerCase()}`}>{request.status.replace(/_/g, ' ')}</span>
                </div>
                <div className="approval-queue-item__meta">{request.mode} · {request.amount}</div>
                <div className="approval-queue-item__meta">{request.destinationBic} · {request.beneficiary}</div>
              </button>
            ))}
          </div>
        </section>

        <section className="approval-console__detail">
          {selectedRequest ? (
            <>
              <div className="approval-detail-card">
                <h2>Request Detail</h2>
                <div className="approval-detail-grid">
                  <div><span>ID</span><strong>{selectedRequest.id}</strong></div>
                  <div><span>Mode</span><strong>{selectedRequest.mode}</strong></div>
                  <div><span>Source</span><strong>{selectedRequest.source}</strong></div>
                  <div><span>Destination BIC</span><strong>{selectedRequest.destinationBic}</strong></div>
                  <div><span>Beneficiary</span><strong>{selectedRequest.beneficiary}</strong></div>
                  <div><span>Beneficiary Account</span><strong>{selectedRequest.beneficiaryAccount || 'MISSING'}</strong></div>
                  <div><span>Amount</span><strong>{selectedRequest.amount}</strong></div>
                  <div><span>Maker</span><strong>{selectedRequest.createdBy}</strong></div>
                  <div><span>Created</span><strong>{new Date(selectedRequest.createdAt).toLocaleString()}</strong></div>
                </div>
              </div>

              <div className="approval-detail-card">
                <h2>Policy Outcome</h2>
                {selectedRequest.blockers.length === 0 ? (
                  <div className="approval-banner success">No active blockers. Checker can approve for release routing.</div>
                ) : (
                  <div className="approval-banner warning">
                    <strong>Blocked by policy:</strong>
                    <ul>
                      {selectedRequest.blockers.map(blocker => <li key={blocker}>{blocker}</li>)}
                    </ul>
                  </div>
                )}
                <div className="approval-queue-item__meta">{selectedRequest.complianceSummary}</div>
                <div className="approval-actions-row">
                  <button
                    disabled={selectedRequest.status !== 'PENDING_CHECKER' || selectedRequest.blockers.length > 0 || selectedRequest.createdBy === user.username}
                    onClick={() => void applyAction(selectedRequest.id, 'approve')}
                  >
                    Approve For Release
                  </button>
                  <button className="secondary" disabled={selectedRequest.status !== 'PENDING_CHECKER' || selectedRequest.createdBy === user.username} onClick={() => void applyAction(selectedRequest.id, 'reject')}>Reject Request</button>
                </div>
                {selectedRequest.createdBy === user.username && (
                  <div className="approval-banner warning top-gap">Four-eyes control prevents the maker from approving their own request.</div>
                )}
              </div>

              <div className="approval-detail-card">
                <h2>Audit Trail</h2>
                <ol className="approval-audit-list">
                  {selectedRequest.auditTrail.map(entry => (
                    <li key={entry}>{entry}</li>
                  ))}
                </ol>
              </div>
            </>
          ) : (
            <div className="approval-detail-card empty">Select a request to review, or verify that the requested assignment remains available.</div>
          )}
        </section>
      </div>
    </div>
  );
};