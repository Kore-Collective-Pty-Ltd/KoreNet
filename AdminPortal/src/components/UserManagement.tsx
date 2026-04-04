import React, { useState, useEffect, useCallback } from 'react';
import { Users, Plus, Edit, Trash2, Shield, Search, Brain, UserCheck, AlertTriangle } from 'lucide-react';

interface User {
  id: string;
  username: string;
  email: string;
  role: string;
  permissions: string[];
  koreId?: string;
  vipAddress?: string;
}

interface UserManagementProps {
  user: User;
  onUserAction: (action: string) => void;
}

interface ManagedUser {
  id: string;
  username: string;
  email: string;
  role: string;
  status: 'active' | 'inactive' | 'suspended';
  lastLogin: Date;
  koreId: string;
  vipAddress: string;
  permissions: string[];
  mfaEnabled: boolean;
}

export const UserManagement: React.FC<UserManagementProps> = ({
  onUserAction
}) => {
  const [users, setUsers] = useState<ManagedUser[]>([
    {
      id: '1', username: 'bryan.maiden', email: 'bryan.maiden@korenet.cloud',
      role: 'Administrator', status: 'active', lastLogin: new Date(),
      koreId: 'KORE-ADMIN-001', vipAddress: 'admin.korenet.vip',
      permissions: ['all'], mfaEnabled: true
    },
    {
      id: '2', username: 'vault.manager', email: 'vault.manager@korenet.cloud',
      role: 'Vault Manager', status: 'active', lastLogin: new Date(Date.now() - 3600000),
      koreId: 'KORE-VAULT-001', vipAddress: 'vault.manager.korenet.vip',
      permissions: ['vault_management', 'payment_approval'], mfaEnabled: true
    },
    {
      id: '3', username: 'security.analyst', email: 'security.analyst@korenet.cloud',
      role: 'Security Analyst', status: 'active', lastLogin: new Date(Date.now() - 7200000),
      koreId: 'KORE-SEC-001', vipAddress: 'security.analyst.korenet.vip',
      permissions: ['security_monitoring', 'audit_logs'], mfaEnabled: true
    },
    {
      id: '4', username: 'settlement.desk', email: 'settlement.desk@korenet.cloud',
      role: 'Settlement Desk', status: 'active', lastLogin: new Date(Date.now() - 14400000),
      koreId: 'KORE-SETL-001', vipAddress: 'settlement.korenet.vip',
      permissions: ['settlement_execute', 'ledger_read', 'payment_approval'], mfaEnabled: true
    },
    {
      id: '5', username: 'compliance.officer', email: 'compliance.officer@korenet.cloud',
      role: 'Compliance Officer', status: 'active', lastLogin: new Date(Date.now() - 28800000),
      koreId: 'KORE-COMP-001', vipAddress: 'compliance.korenet.vip',
      permissions: ['audit_logs', 'compliance_report', 'security_monitoring'], mfaEnabled: true
    },
    {
      id: '6', username: 'api.operator', email: 'api.operator@korenet.cloud',
      role: 'Operator', status: 'active', lastLogin: new Date(Date.now() - 43200000),
      koreId: 'KORE-OPS-002', vipAddress: 'api.ops.korenet.vip',
      permissions: ['api_access', 'ledger_read'], mfaEnabled: false
    },
    {
      id: '7', username: 'legacy.ops', email: 'legacy.ops@korenet.cloud',
      role: 'Operator', status: 'suspended', lastLogin: new Date(Date.now() - 259200000),
      koreId: 'KORE-OPS-001', vipAddress: 'legacy.ops.korenet.vip',
      permissions: [], mfaEnabled: false
    }
  ]);

  const [searchTerm, setSearchTerm] = useState('');
  const [selectedRole, setSelectedRole] = useState('all');
  const [isCreatingUser, setIsCreatingUser] = useState(false);
  const [newUsername, setNewUsername] = useState('');
  const [newEmail, setNewEmail] = useState('');
  const [newRole, setNewRole] = useState('Operator');
  const [newMfa, setNewMfa] = useState(false);

  useEffect(() => {
    onUserAction('Viewing user management');
  }, [onUserAction]);

  const filteredUsers = users.filter(u => {
    const matchesSearch = u.username.toLowerCase().includes(searchTerm.toLowerCase()) ||
                         u.email.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesRole = selectedRole === 'all' || u.role === selectedRole;
    return matchesSearch && matchesRole;
  });

  const handleCreateUser = () => {
    setIsCreatingUser(true);
    onUserAction('Creating new user');
  };

  const handleSubmitNewUser = useCallback(() => {
    if (!newUsername.trim() || !newEmail.trim()) return;
    const id = String(Date.now());
    const roleTag = newRole.toUpperCase().replace(/\s+/g, '-').slice(0, 4);
    setUsers(prev => [
      ...prev,
      {
        id,
        username: newUsername.trim(),
        email: newEmail.trim(),
        role: newRole,
        status: 'active',
        lastLogin: new Date(),
        koreId: `KORE-${roleTag}-${id.slice(-3)}`,
        vipAddress: `${newUsername.trim().toLowerCase().replace(/\s+/g, '.')}.korenet.vip`,
        permissions: [],
        mfaEnabled: newMfa
      }
    ]);
    onUserAction(`Created user: ${newUsername}`);
    setIsCreatingUser(false);
    setNewUsername('');
    setNewEmail('');
    setNewRole('Operator');
    setNewMfa(false);
  }, [newUsername, newEmail, newRole, newMfa, onUserAction]);

  const handleEditUser = (userId: string) => {
    onUserAction(`Editing user: ${userId}`);
  };

  const handleDeleteUser = (userId: string) => {
    setUsers(prev => prev.filter(u => u.id !== userId));
    onUserAction(`Deleted user: ${userId}`);
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'active': return 'status-active';
      case 'inactive': return 'status-inactive';
      case 'suspended': return 'status-suspended';
      default: return 'status-unknown';
    }
  };

  return (
    <div className="user-management">
      <div className="page-header">
        <h1>👥 User Management</h1>
        <p>Manage users, roles, and permissions across the KoreNet ecosystem</p>
      </div>

      <div className="management-controls">
        <div className="search-filters">
          <div className="search-box">
            <Search className="search-icon" size={20} />
            <input
              type="text"
              placeholder="Search users..."
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              className="search-input"
            />
          </div>
          
          <select
            title="Filter by role"
            value={selectedRole}
            onChange={(e) => setSelectedRole(e.target.value)}
            className="role-filter"
          >
            <option value="all">All Roles</option>
            <option value="Administrator">Administrator</option>
            <option value="Vault Manager">Vault Manager</option>
            <option value="Security Analyst">Security Analyst</option>
            <option value="Settlement Desk">Settlement Desk</option>
            <option value="Compliance Officer">Compliance Officer</option>
            <option value="Operator">Operator</option>
          </select>
        </div>

        <button
          className="create-user-button"
          onClick={handleCreateUser}
        >
          <Plus size={20} />
          Create User
        </button>
      </div>

      <div className="users-table">
        <div className="table-header">
          <div className="header-cell">User</div>
          <div className="header-cell">Role</div>
          <div className="header-cell">Status</div>
          <div className="header-cell">KoreID</div>
          <div className="header-cell">VIP Address</div>
          <div className="header-cell">Last Login</div>
          <div className="header-cell">Actions</div>
        </div>

        {filteredUsers.map(managedUser => (
          <div key={managedUser.id} className="table-row">
            <div className="cell user-cell">
              <div className="user-info">
                <h4>{managedUser.username}</h4>
                <p>{managedUser.email}</p>
              </div>
            </div>
            <div className="cell">
              <span className="role-badge">{managedUser.role}</span>
            </div>
            <div className="cell">
              <span className={`status-badge ${getStatusColor(managedUser.status)}`}>
                {managedUser.status}
              </span>
            </div>
            <div className="cell">
              <code className="kore-id">{managedUser.koreId}</code>
            </div>
            <div className="cell">
              <code className="vip-address">{managedUser.vipAddress}</code>
            </div>
            <div className="cell">
              {managedUser.lastLogin.toLocaleDateString()}
            </div>
            <div className="cell actions-cell">
              <button
                title="Edit user"
                className="action-btn edit-btn"
                onClick={() => handleEditUser(managedUser.id)}
              >
                <Edit size={16} />
              </button>
              <button
                title="Delete user"
                className="action-btn delete-btn"
                onClick={() => handleDeleteUser(managedUser.id)}
              >
                <Trash2 size={16} />
              </button>
            </div>
          </div>
        ))}
      </div>

      <div className="user-stats">
        <div className="stat-item">
          <Users className="stat-icon" />
          <div className="stat-content">
            <h3>Total Users</h3>
            <div className="stat-value">{users.length}</div>
          </div>
        </div>
        <div className="stat-item">
          <Shield className="stat-icon" />
          <div className="stat-content">
            <h3>Active Users</h3>
            <div className="stat-value">{users.filter(u => u.status === 'active').length}</div>
          </div>
        </div>
      </div>

      {isCreatingUser && (
        <div className="modal-overlay">
          <div className="modal-content">
            <h3>Create New User</h3>
            <div className="form-group">
              <label>Username</label>
              <input
                type="text"
                placeholder="Enter username"
                value={newUsername}
                onChange={(e) => setNewUsername(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>Email</label>
              <input
                type="email"
                placeholder="Enter email"
                value={newEmail}
                onChange={(e) => setNewEmail(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label>Role</label>
              <select
                title="Select role"
                value={newRole}
                onChange={(e) => setNewRole(e.target.value)}
              >
                <option value="Operator">Operator</option>
                <option value="Security Analyst">Security Analyst</option>
                <option value="Vault Manager">Vault Manager</option>
                <option value="Settlement Desk">Settlement Desk</option>
                <option value="Compliance Officer">Compliance Officer</option>
                <option value="Administrator">Administrator</option>
              </select>
            </div>
            <div className="form-group">
              <label>
                <input
                  type="checkbox"
                  checked={newMfa}
                  onChange={(e) => setNewMfa(e.target.checked)}
                />
                {' '}Enable MFA
              </label>
            </div>
            <div className="modal-actions">
              <button onClick={() => setIsCreatingUser(false)}>Cancel</button>
              <button
                className="primary"
                onClick={handleSubmitNewUser}
                disabled={!newUsername.trim() || !newEmail.trim()}
              >Create User</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
