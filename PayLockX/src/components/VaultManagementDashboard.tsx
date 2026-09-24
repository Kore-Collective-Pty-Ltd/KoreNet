import React, { useState, useEffect } from 'react';
import { Shield, DollarSign, Users, AlertTriangle, TrendingUp, Lock } from 'lucide-react';

interface AIModels {
  [key: string]: {
    maxTokens: number;
    inputTokens: number;
  };
}

interface VaultManagementDashboardProps {
  onUserAction: (action: string) => void;
  aiModels: AIModels;
}

interface VaultMetrics {
  totalValue: number;
  activeVaults: number;
  pendingApprovals: number;
  complianceScore: number;
  monthlyGrowth: number;
  securityLevel: string;
}

export const VaultManagementDashboard: React.FC<VaultManagementDashboardProps> = ({
  onUserAction,
  aiModels
}) => {
  const [metrics, setMetrics] = useState<VaultMetrics>({
    totalValue: 2847392847,
    activeVaults: 247,
    pendingApprovals: 12,
    complianceScore: 98.7,
    monthlyGrowth: 12.4,
    securityLevel: 'Military Grade'
  });

  const [selectedVault, setSelectedVault] = useState('');
  const [isCreatingVault, setIsCreatingVault] = useState(false);

  useEffect(() => {
    onUserAction('Viewing vault management dashboard');
  }, []);

  const handleCreateVault = () => {
    setIsCreatingVault(true);
    onUserAction('Initiating new vault creation');
  };

  const handleVaultSelection = (vaultId: string) => {
    setSelectedVault(vaultId);
    onUserAction(`Selected vault: ${vaultId}`);
  };

  const handleApprovalAction = (approvalId: string, action: 'approve' | 'reject') => {
    onUserAction(`${action} approval ${approvalId}`);
  };

  return (
    <div className="vault-management-dashboard">
      <div className="dashboard-header">
        <h1>🏦 KoreVault Management Interface</h1>
        <p>Comprehensive vault creation and treasury dashboard with AI-powered insights</p>
      </div>

      <div className="metrics-grid">
        <div className="metric-card">
          <div className="metric-icon">
            <DollarSign className="icon" />
          </div>
          <div className="metric-content">
            <h3>Total Vault Value</h3>
            <p className="metric-value">${metrics.totalValue.toLocaleString()}</p>
            <span className="metric-change positive">+{metrics.monthlyGrowth}%</span>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-icon">
            <Shield className="icon" />
          </div>
          <div className="metric-content">
            <h3>Active Vaults</h3>
            <p className="metric-value">{metrics.activeVaults}</p>
            <span className="security-level">{metrics.securityLevel}</span>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-icon">
            <Users className="icon" />
          </div>
          <div className="metric-content">
            <h3>Pending Approvals</h3>
            <p className="metric-value">{metrics.pendingApprovals}</p>
            <span className="metric-status">Requires attention</span>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-icon">
            <TrendingUp className="icon" />
          </div>
          <div className="metric-content">
            <h3>Compliance Score</h3>
            <p className="metric-value">{metrics.complianceScore}%</p>
            <span className="compliance-status excellent">Excellent</span>
          </div>
        </div>
      </div>

      <div className="dashboard-actions">
        <button 
          className="primary-action"
          onClick={handleCreateVault}
          disabled={isCreatingVault}
        >
          <Lock className="button-icon" />
          {isCreatingVault ? 'Creating Vault...' : 'Create New Vault'}
        </button>

        <button 
          className="secondary-action"
          onClick={() => onUserAction('Reviewing vault configurations')}
        >
          <Shield className="button-icon" />
          Review Security Settings
        </button>

        <button 
          className="secondary-action"
          onClick={() => onUserAction('Generating compliance report')}
        >
          <TrendingUp className="button-icon" />
          Generate Compliance Report
        </button>
      </div>

      <div className="vault-operations">
        <div className="operation-section">
          <h3>🔐 Vault Operations</h3>
          <div className="vault-list">
            {['VAULT-001-TREASURY', 'VAULT-002-OPERATIONS', 'VAULT-003-RESERVES'].map(vault => (
              <div 
                key={vault}
                className={`vault-item ${selectedVault === vault ? 'selected' : ''}`}
                onClick={() => handleVaultSelection(vault)}
              >
                <div className="vault-info">
                  <h4>{vault}</h4>
                  <p>Multi-signature • Quantum-resistant • FIPS 140-3</p>
                </div>
                <div className="vault-status">
                  <span className="status-indicator active">Active</span>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="operation-section">
          <h3>⚡ Pending Approvals</h3>
          <div className="approval-list">
            {[
              { id: 'APR-001', type: 'Transfer', amount: '$2,500,000', requester: 'Treasury Dept' },
              { id: 'APR-002', type: 'Withdrawal', amount: '$750,000', requester: 'Operations' },
              { id: 'APR-003', type: 'Investment', amount: '$5,000,000', requester: 'Investment Team' }
            ].map(approval => (
              <div key={approval.id} className="approval-item">
                <div className="approval-info">
                  <h4>{approval.type} - {approval.amount}</h4>
                  <p>Requested by: {approval.requester}</p>
                </div>
                <div className="approval-actions">
                  <button 
                    className="approve-btn"
                    onClick={() => handleApprovalAction(approval.id, 'approve')}
                  >
                    Approve
                  </button>
                  <button 
                    className="reject-btn"
                    onClick={() => handleApprovalAction(approval.id, 'reject')}
                  >
                    Reject
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="ai-insights">
        <h3>🤖 AI-Powered Insights</h3>
        <div className="insights-grid">
          <div className="insight-card">
            <AlertTriangle className="insight-icon warning" />
            <div className="insight-content">
              <h4>Security Recommendation</h4>
              <p>Consider rotating LICK keys for vaults older than 90 days</p>
            </div>
          </div>
          <div className="insight-card">
            <TrendingUp className="insight-icon positive" />
            <div className="insight-content">
              <h4>Performance Optimization</h4>
              <p>Vault consolidation could reduce operational costs by 15%</p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
