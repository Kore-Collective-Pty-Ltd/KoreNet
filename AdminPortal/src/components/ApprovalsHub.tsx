import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AlertTriangle, CheckCircle, Cloud, RefreshCw, Shield } from 'lucide-react';
import { TransferApprovalDashboard } from './TransferApprovalDashboard';
import { EscrowSignOffPanel } from './EscrowSignOffPanel';
import { SovereignTierBadge } from './SovereignTierBadge';
import { SOVEREIGN_TIER_LABEL } from '../constants/sovereignProfile';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

interface ApprovalsHubProps {
  user: {
    id: string;
    username: string;
    role: string;
    koreId?: string;
  };
  token: string;
}

interface PlatformError {
  id: string;
  severity: string;
  module: string;
  message: string;
  source: string;
  timestamp: string;
  status: string;
  category: string;
}

interface M365Integration {
  integrationEnabled: boolean;
  teamsApprovalRouting: boolean;
  graphApiConfigured: boolean;
  entraDeclared: boolean;
  copilotEnabled: boolean;
  agents365Enabled: boolean;
  certifiedAgents: number;
  totalAgents: number;
  certificationScore: number;
  status: string;
}

export const ApprovalsHub: React.FC<ApprovalsHubProps> = ({ user, token }) => {
  const [errors, setErrors] = useState<PlatformError[]>([]);
  const [m365, setM365] = useState<M365Integration | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [activeTab, setActiveTab] = useState<'transactions' | 'escrow' | 'errors' | 'm365'>('transactions');

  const loadHubData = useCallback(async () => {
    setIsLoading(true);
    setLoadError('');

    try {
      const [errorsResponse, m365Response] = await Promise.all([
        fetch(`${API_BASE_URL}/api/v1/approvals/errors?limit=100`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
        fetch(`${API_BASE_URL}/api/v1/approvals/m365`, {
          headers: { Authorization: `Bearer ${token}` },
        }),
      ]);

      if (errorsResponse.ok) {
        const payload = await errorsResponse.json();
        setErrors(Array.isArray(payload.errors) ? payload.errors : []);
      }

      if (m365Response.ok) {
        setM365(await m365Response.json());
      }
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : 'Unable to load approvals hub data');
    } finally {
      setIsLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadHubData();
  }, [loadHubData]);

  const errorMetrics = useMemo(() => ({
    critical: errors.filter(e => e.severity === 'critical' || e.severity === 'error').length,
    warning: errors.filter(e => e.severity === 'warning').length,
    open: errors.filter(e => e.status === 'open').length,
  }), [errors]);

  return (
    <div className="approvals-hub">
      <div className="hub-header">
        <div>
          <h1>Approvals &amp; Error Command - approvals.korenet.cloud</h1>
          <p>{SOVEREIGN_TIER_LABEL}</p>
        </div>
        <div className="hub-header-actions">
          <SovereignTierBadge />
          <button className="refresh-btn" onClick={() => void loadHubData()} disabled={isLoading}>
            <RefreshCw size={16} className={isLoading ? 'spinning' : ''} />
            Refresh
          </button>
        </div>
      </div>

      <div className="approval-console__metrics">
        <div className="approval-metric warning">
          <span className="approval-metric__label">Open Errors</span>
          <strong>{errorMetrics.open}</strong>
        </div>
        <div className="approval-metric">
          <span className="approval-metric__label">Critical / Error</span>
          <strong>{errorMetrics.critical}</strong>
        </div>
        <div className="approval-metric success">
          <span className="approval-metric__label">M365 Certified Agents</span>
          <strong>{m365 ? `${m365.certifiedAgents}/${m365.totalAgents}` : '-'}</strong>
        </div>
        <div className="approval-metric">
          <span className="approval-metric__label">M365 Score</span>
          <strong>{m365 ? `${Math.round(m365.certificationScore)}%` : '-'}</strong>
        </div>
      </div>

      <div className="approval-console__filters">
        <button className={activeTab === 'transactions' ? 'active' : ''} onClick={() => setActiveTab('transactions')}>
          <CheckCircle size={14} /> Transaction Approvals
        </button>
        <button className={activeTab === 'escrow' ? 'active' : ''} onClick={() => setActiveTab('escrow')}>
          <Shield size={14} /> Escrow Sign-off
        </button>
        <button className={activeTab === 'errors' ? 'active' : ''} onClick={() => setActiveTab('errors')}>
          <AlertTriangle size={14} /> Platform Errors
        </button>
        <button className={activeTab === 'm365' ? 'active' : ''} onClick={() => setActiveTab('m365')}>
          <Cloud size={14} /> M365 Integration
        </button>
      </div>

      {loadError && <div className="swift-error">{loadError}</div>}

      {activeTab === 'transactions' && (
        <TransferApprovalDashboard user={user} token={token} />
      )}

      {activeTab === 'escrow' && (
        <EscrowSignOffPanel user={user} token={token} />
      )}

      {activeTab === 'errors' && (
        <section className="approval-console__queue">
          <h2>Live Platform Errors &amp; Alerts</h2>
          <div className="approval-queue-list">
            {errors.length === 0 && !isLoading && (
              <div className="approval-detail-card empty">No active platform errors reported.</div>
            )}
            {errors.map(error => (
              <div key={error.id} className="approval-queue-item">
                <div className="approval-queue-item__row">
                  <strong>{error.module || error.source}</strong>
                  <span className={`approval-status ${error.severity}`}>{error.severity}</span>
                </div>
                <div className="approval-queue-item__meta">{error.message}</div>
                <div className="approval-queue-item__meta">{new Date(error.timestamp).toLocaleString()}</div>
              </div>
            ))}
          </div>
        </section>
      )}

      {activeTab === 'm365' && m365 && (
        <section className="approval-detail-card">
          <h2><Shield size={18} /> Microsoft 365 Approval Integration</h2>
          <div className="approval-detail-grid">
            <div><span>Status</span><strong>{m365.status}</strong></div>
            <div><span>Teams Routing</span><strong>{m365.teamsApprovalRouting ? 'Enabled' : 'Disabled'}</strong></div>
            <div><span>Graph API</span><strong>{m365.graphApiConfigured ? 'Configured' : 'Pending'}</strong></div>
            <div><span>Entra ID</span><strong>{m365.entraDeclared ? 'Declared' : 'Pending'}</strong></div>
            <div><span>Copilot</span><strong>{m365.copilotEnabled ? 'Enabled' : 'Disabled'}</strong></div>
            <div><span>Agents 365</span><strong>{m365.agents365Enabled ? 'Enabled' : 'Disabled'}</strong></div>
            <div><span>Certification</span><strong>{m365.certifiedAgents} / {m365.totalAgents}</strong></div>
            <div><span>Score</span><strong>{Math.round(m365.certificationScore)}%</strong></div>
          </div>
        </section>
      )}
    </div>
  );
};
