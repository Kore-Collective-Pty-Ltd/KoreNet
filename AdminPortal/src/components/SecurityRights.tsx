import React, { useState, useEffect } from 'react';
import { Shield, Lock, Key, Users, AlertTriangle, CheckCircle } from 'lucide-react';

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
    { id: 'backup_restore', name: 'Backup & Restore', description: 'Perform system backups and restores', category: 'Operations', riskLevel: 'high' }
  ]);

  const [roles] = useState<Role[]>([
    {
      id: 'admin',
      name: 'Administrator',
      description: 'Full system access with all permissions',
      permissions: ['user_management', 'vault_management', 'payment_approval', 'security_monitoring', 'audit_logs', 'system_configuration', 'api_access', 'backup_restore'],
      userCount: 2
    },
    {
      id: 'vault_manager',
      name: 'Vault Manager',
      description: 'Manages vaults and approves payments',
      permissions: ['vault_management', 'payment_approval', 'audit_logs'],
      userCount: 5
    },
    {
      id: 'security_analyst',
      name: 'Security Analyst',
      description: 'Monitors security and reviews audit logs',
      permissions: ['security_monitoring', 'audit_logs'],
      userCount: 8
    },
    {
      id: 'operator',
      name: 'Operator',
      description: 'Basic operational access',
      permissions: ['api_access'],
      userCount: 15
    }
  ]);

  const [selectedTab, setSelectedTab] = useState('permissions');
  const [selectedCategory, setSelectedCategory] = useState('all');

  useEffect(() => {
    onUserAction('Viewing security rights and permissions');
  }, []);

  const filteredPermissions = permissions.filter(permission => 
    selectedCategory === 'all' || permission.category === selectedCategory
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
        <h1>🔒 Security Rights & Permissions</h1>
        <p>Manage roles, permissions, and access control across the KoreNet ecosystem</p>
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
          <div className="roles-grid">
            {roles.map(role => (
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
                <div className="metric-value">2</div>
              </div>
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
