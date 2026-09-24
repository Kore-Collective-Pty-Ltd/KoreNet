import React, { useState, useEffect, useCallback } from 'react';
import { Shield, Lock, Key, Users, AlertTriangle, CheckCircle, Brain, Eye, Activity } from 'lucide-react';
import { InsightsPanel } from './InsightsPanel';
import { aiClient } from '../services/aiClient';

interface User {
  id: string;
  username: string;
  email: string;
  role: string;
  permissions: string[];
  koreId?: string;
  vipAddress?: string;
}

interface SecurityRightsProps {
  user: User;
  onUserAction: (action: string) => void;
}

interface Permission {
  id: string;
  name: string;
  description: string;
  category: string;
  riskLevel: 'low' | 'medium' | 'high' | 'critical';
}

interface Role {
  id: string;
  name: string;
  description: string;
  permissions: string[];
  userCount: number;
}

interface AuditEvent {
  id: string;
  timestamp: Date;
  actor: string;
  action: string;
  target: string;
  outcome: 'success' | 'failure' | 'warning';
}

export const SecurityRights: React.FC<SecurityRightsProps> = ({
  onUserAction
}) => {
  const [permissions] = useState<Permission[]>([
    { id: 'user_management', name: 'User Management', description: 'Create, edit, and delete users', category: 'Administration', riskLevel: 'high' },
    { id: 'vault_management', name: 'Vault Management', description: 'Access and manage secure vaults', category: 'Financial', riskLevel: 'critical' },
    { id: 'payment_approval', name: 'Payment Approval', description: 'Approve financial transactions', category: 'Financial', riskLevel: 'critical' },
    { id: 'security_monitoring', name: 'Security Monitoring', description: 'View security logs and alerts', category: 'Security', riskLevel: 'medium' },
    { id: 'audit_logs', name: 'Audit Logs', description: 'Access system audit trails', category: 'Compliance', riskLevel: 'medium' },
    { id: 'system_configuration', name: 'System Configuration', description: 'Modify system settings', category: 'Administration', riskLevel: 'high' },
    { id: 'api_access', name: 'API Access', description: 'Access to system APIs', category: 'Integration', riskLevel: 'medium' },
    { id: 'backup_restore', name: 'Backup & Restore', description: 'Perform system backups and restores', category: 'Operations', riskLevel: 'high' },
    { id: 'ledger_read', name: 'Ledger Read', description: 'Read-only access to ledger entries', category: 'Financial', riskLevel: 'medium' },
    { id: 'settlement_execute', name: 'Settlement Execute', description: 'Execute settlement instructions', category: 'Financial', riskLevel: 'critical' },
    { id: 'key_management', name: 'Key Management', description: 'Manage cryptographic keys and certificates', category: 'Security', riskLevel: 'critical' },
    { id: 'compliance_report', name: 'Compliance Reporting', description: 'Generate and export compliance reports', category: 'Compliance', riskLevel: 'low' }
  ]);

  const [roles] = useState<Role[]>([
    {
      id: 'admin',
      name: 'Administrator',
      description: 'Full system access with all permissions',
      permissions: ['user_management', 'vault_management', 'payment_approval', 'security_monitoring', 'audit_logs', 'system_configuration', 'api_access', 'backup_restore', 'ledger_read', 'settlement_execute', 'key_management', 'compliance_report'],
      userCount: 2
    },
    {
      id: 'vault_manager',
      name: 'Vault Manager',
      description: 'Manages vaults and approves payments',
      permissions: ['vault_management', 'payment_approval', 'audit_logs', 'ledger_read', 'settlement_execute'],
      userCount: 5
    },
    {
      id: 'security_analyst',
      name: 'Security Analyst',
      description: 'Monitors security and reviews audit logs',
      permissions: ['security_monitoring', 'audit_logs', 'compliance_report'],
      userCount: 8
    },
    {
      id: 'operator',
      name: 'Operator',
      description: 'Basic operational access',
      permissions: ['api_access', 'ledger_read'],
      userCount: 15
    },
    {
      id: 'compliance_officer',
      name: 'Compliance Officer',
      description: 'Regulatory and audit compliance oversight',
      permissions: ['audit_logs', 'compliance_report', 'security_monitoring'],
      userCount: 3
    },
    {
      id: 'settlement_desk',
      name: 'Settlement Desk',
      description: 'Executes and manages settlement operations',
      permissions: ['settlement_execute', 'ledger_read', 'payment_approval'],
      userCount: 6
    }
  ]);

  const AUDIT_EVENTS: AuditEvent[] = [
    { id: '1', timestamp: new Date(Date.now() - 2 * 60000), actor: 'bryan.maiden', action: 'LOGIN', target: 'AdminPortal', outcome: 'success' },
    { id: '2', timestamp: new Date(Date.now() - 7 * 60000), actor: 'vault.manager', action: 'PERMISSION_GRANT', target: 'settlement_execute → user:hal.hirsch', outcome: 'success' },
    { id: '3', timestamp: new Date(Date.now() - 15 * 60000), actor: 'sentinel.api', action: 'AUTH_FAILURE', target: 'API /v1/transfer', outcome: 'failure' },
    { id: '4', timestamp: new Date(Date.now() - 23 * 60000), actor: 'security.analyst', action: 'AUDIT_EXPORT', target: 'compliance_report Q4', outcome: 'success' },
    { id: '5', timestamp: new Date(Date.now() - 31 * 60000), actor: 'admin', action: 'ROLE_CHANGE', target: 'user:k.jones → Vault Manager', outcome: 'success' },
    { id: '6', timestamp: new Date(Date.now() - 45 * 60000), actor: 'autoboxx.protocol', action: 'KEY_ROTATION', target: 'koreencrypt-2025-Q1', outcome: 'success' },
    { id: '7', timestamp: new Date(Date.now() - 60 * 60000), actor: 'unknown', action: 'BRUTE_FORCE_ATTEMPT', target: 'API /auth/login', outcome: 'failure' },
    { id: '8', timestamp: new Date(Date.now() - 72 * 60000), actor: 'bryan.maiden', action: 'MFA_ENROLLED', target: 'user:bryan.maiden', outcome: 'success' },
    { id: '9', timestamp: new Date(Date.now() - 90 * 60000), actor: 'compliance.officer', action: 'REPORT_GENERATED', target: 'FIPS-140-3 Compliance Report', outcome: 'success' },
    { id: '10', timestamp: new Date(Date.now() - 110 * 60000), actor: 'admin', action: 'PERMISSION_REVOKE', target: 'vault_management → user:legacy.ops', outcome: 'warning' },
    { id: '11', timestamp: new Date(Date.now() - 130 * 60000), actor: 'system', action: 'CERT_RENEWAL', target: 'korenet-tls-2025', outcome: 'success' },
    { id: '12', timestamp: new Date(Date.now() - 150 * 60000), actor: 'settlement.desk', action: 'SETTLEMENT_APPROVED', target: 'TXN-20260322-4471', outcome: 'success' }
  ];

  const [selectedTab, setSelectedTab] = useState('permissions');
  const [selectedCategory, setSelectedCategory] = useState('all');
  const [searchTerm, setSearchTerm] = useState('');
  const [showInsights, setShowInsights] = useState(false);
  const [aiRiskInsights, setAiRiskInsights] = useState<string | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [aiError, setAiError] = useState<string | null>(null);

  useEffect(() => {
    onUserAction('Viewing security rights and permissions');
  }, [onUserAction]);

  const runAIRiskAnalysis = useCallback(async () => {
    setIsAnalyzing(true);
    setAiError(null);
    try {
      const criticalPerms = permissions.filter(p => p.riskLevel === 'critical').map(p => p.name).join(', ');
      const result = await aiClient.sendMessage({
        model: 'gpt-4',
        messages: [{ role: 'user', content: `Analyze security risk for KoreNet permissions. Critical permissions: ${criticalPerms}. Recent failures: ${AUDIT_EVENTS.filter(e => e.outcome === 'failure').length}. Provide a concise risk assessment.` }],
        context: {
          pageContext: 'security-rights-audit',
          user: {
            username: 'admin',
            role: 'administrator'
          },
          dashboards: ['security-rights'],
          services: ['Sentinel API', 'Authentication Service', 'Audit Logging']
        }
      });
      setAiRiskInsights(result.response);
    } catch (err: any) {
      setAiError(err.message || 'AI analysis failed');
    } finally {
      setIsAnalyzing(false);
    }
  }, [permissions]);

  const filteredPermissions = permissions.filter(permission =>
    (selectedCategory === 'all' || permission.category === selectedCategory) &&
    (searchTerm === '' || permission.name.toLowerCase().includes(searchTerm.toLowerCase()) || permission.description.toLowerCase().includes(searchTerm.toLowerCase()))
  );

  const filteredRoles = roles.filter(role =>
    searchTerm === '' || role.name.toLowerCase().includes(searchTerm.toLowerCase()) || role.description.toLowerCase().includes(searchTerm.toLowerCase())
  );

  const categories = ['all', ...Array.from(new Set(permissions.map(p => p.category)))];

  const getRiskLevelColor = (riskLevel: string) => {
    switch (riskLevel) {
      case 'low': return 'risk-low';
      case 'medium': return 'risk-medium';
      case 'high': return 'risk-high';
      case 'critical': return 'risk-critical';
      default: return 'risk-unknown';
    }
  };

  return (
    <div className="security-rights">
      <div className="page-header">
        <div className="header-main">
          <h1>🔒 Security Rights & Permissions</h1>
          <p>Manage roles, permissions, and access control across the KoreNet ecosystem</p>
        </div>
        <div className="header-actions">
          <button onClick={() => setShowInsights(!showInsights)} className={`btn-insights ${showInsights ? 'active' : ''}`}>
            <Brain size={16} /> AI Insights
          </button>
        </div>
      </div>

      {showInsights && (
        <InsightsPanel
          dashboardId="security-rights"
          dashboardLabel="Security Rights"
          pageContext="permissions, roles, and access control analysis"
        />
      )}

      <div className="search-bar">
        <input
          type="text"
          placeholder="Search permissions, roles..."
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
          className="search-input"
        />
      </div>

      <div className="security-tabs">
        <button
          className={`tab-button ${selectedTab === 'permissions' ? 'active' : ''}`}
          onClick={() => setSelectedTab('permissions')}
        >
          <Key size={20} />
          Permissions
        </button>
        <button
          className={`tab-button ${selectedTab === 'roles' ? 'active' : ''}`}
          onClick={() => setSelectedTab('roles')}
        >
          <Users size={20} />
          Roles
        </button>
        <button
          className={`tab-button ${selectedTab === 'audit' ? 'active' : ''}`}
          onClick={() => setSelectedTab('audit')}
        >
          <Shield size={20} />
          Security Audit
        </button>
      </div>

      {selectedTab === 'permissions' && (
        <div className="permissions-section">
          <div className="section-controls">
            <select
              title="Filter by category"
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              className="category-filter"
            >
              {categories.map(category => (
                <option key={category} value={category}>
                  {category === 'all' ? 'All Categories' : category}
                </option>
              ))}
            </select>
            <span className="results-count">{filteredPermissions.length} of {permissions.length} permissions</span>
          </div>

          <div className="permissions-grid">
            {filteredPermissions.map(permission => (
              <div key={permission.id} className="permission-card">
                <div className="permission-header">
                  <h3>{permission.name}</h3>
                  <span className={`risk-badge ${getRiskLevelColor(permission.riskLevel)}`}>
                    {permission.riskLevel}
                  </span>
                </div>
                <p className="permission-description">{permission.description}</p>
                <div className="permission-category">
                  <span className="category-badge">{permission.category}</span>
                </div>
                <div className="permission-roles">
                  <h4>Assigned to Roles:</h4>
                  {roles.filter(role => role.permissions.includes(permission.id)).map(role => (
                    <span key={role.id} className="role-tag">{role.name}</span>
                  ))}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {selectedTab === 'roles' && (
        <div className="roles-section">
          <div className="section-controls">
            <span className="results-count">{filteredRoles.length} of {roles.length} roles</span>
          </div>
          <div className="roles-grid">
            {filteredRoles.map(role => (
              <div key={role.id} className="role-card">
                <div className="role-header">
                  <h3>{role.name}</h3>
                  <span className="user-count">{role.userCount} users</span>
                </div>
                <p className="role-description">{role.description}</p>
                
                <div className="role-permissions">
                  <h4>Permissions ({role.permissions.length}):</h4>
                  <div className="permissions-list">
                    {role.permissions.map(permissionId => {
                      const permission = permissions.find(p => p.id === permissionId);
                      return permission ? (
                        <div key={permissionId} className="permission-item">
                          <CheckCircle className="permission-icon" size={16} />
                          <span>{permission.name}</span>
                          <span className={`risk-indicator ${getRiskLevelColor(permission.riskLevel)}`}>
                            {permission.riskLevel}
                          </span>
                        </div>
                      ) : null;
                    })}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {selectedTab === 'audit' && (
        <div className="audit-section">
          <div className="audit-overview">
            <div className="audit-metric">
              <Shield className="metric-icon" />
              <div className="metric-content">
                <h3>Security Score</h3>
                <div className="metric-value">98%</div>
              </div>
            </div>
            <div className="audit-metric">
              <Lock className="metric-icon" />
              <div className="metric-content">
                <h3>Compliance Level</h3>
                <div className="metric-value">FIPS 140-3</div>
              </div>
            </div>
            <div className="audit-metric">
              <AlertTriangle className="metric-icon" />
              <div className="metric-content">
                <h3>Security Alerts</h3>
                <div className="metric-value">{AUDIT_EVENTS.filter(e => e.outcome === 'failure').length}</div>
              </div>
            </div>
            <div className="audit-metric">
              <Activity className="metric-icon" />
              <div className="metric-content">
                <h3>Audit Events (24h)</h3>
                <div className="metric-value">{AUDIT_EVENTS.length}</div>
              </div>
            </div>
          </div>

          <div className="audit-log">
            <div className="audit-log-header">
              <h3>📜 Audit Event Log</h3>
              <button onClick={runAIRiskAnalysis} className="btn-insights" disabled={isAnalyzing}>
                <Brain size={14} /> {isAnalyzing ? 'Analyzing...' : 'AI Risk Analysis'}
              </button>
            </div>
            {aiError && <div className="error-banner"><AlertTriangle size={14} /> {aiError}</div>}
            {aiRiskInsights && (
              <div className="ai-risk-insights">
                <h4><Brain size={14} /> AI Risk Assessment</h4>
                <p>{aiRiskInsights}</p>
              </div>
            )}
            <div className="audit-events-list">
              {AUDIT_EVENTS.map(event => (
                <div key={event.id} className={`audit-event ${event.outcome}`}>
                  <div className="audit-event-icon">
                    {event.outcome === 'success' && <CheckCircle size={16} />}
                    {event.outcome === 'failure' && <AlertTriangle size={16} />}
                    {event.outcome === 'warning' && <Eye size={16} />}
                  </div>
                  <div className="audit-event-content">
                    <span className="audit-actor">{event.actor}</span>
                    <span className="audit-action">{event.action}</span>
                    <span className="audit-target">{event.target}</span>
                  </div>
                  <div className="audit-time">
                    {event.timestamp.toLocaleTimeString()}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="security-recommendations">
            <h3>🔍 Security Recommendations</h3>
            <div className="recommendations-list">
              <div className="recommendation-item">
                <AlertTriangle className="recommendation-icon warning" />
                <div className="recommendation-content">
                  <h4>Review High-Risk Permissions</h4>
                  <p>Consider implementing additional approval workflows for critical permissions</p>
                </div>
              </div>
              <div className="recommendation-item">
                <CheckCircle className="recommendation-icon success" />
                <div className="recommendation-content">
                  <h4>Multi-Factor Authentication</h4>
                  <p>MFA is properly configured for all administrative accounts</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
