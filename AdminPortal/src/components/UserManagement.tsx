import React, { useState, useEffect, useCallback } from 'react';
import { Users, Plus, Edit, Trash2, Shield, Search } from 'lucide-react';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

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
  user,
  onUserAction
}) => {
  const [users, setUsers] = useState<ManagedUser[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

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

  const reloadUsers = useCallback(async () => {
    const token = localStorage.getItem('korenet_admin_token') || user.id;
    setIsLoading(true);
    setLoadError('');

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/usermanagement/users`, {
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      });

      if (!response.ok) {
        throw new Error('Live user directory is not available from the API');
      }

      const payload = await response.json();
      const liveUsers = Array.isArray(payload) ? payload : payload.users;

      if (!Array.isArray(liveUsers)) {
        throw new Error('Live user directory returned an invalid payload');
      }

      setUsers(liveUsers.map((entry: any) => ({
        id: String(entry.id ?? entry.email ?? entry.username ?? crypto.randomUUID()),
        username: entry.username ?? entry.email ?? 'unknown',
        email: entry.email ?? '',
        role: entry.role ?? 'Unknown',
        status: (entry.status ?? 'inactive') as ManagedUser['status'],
        lastLogin: entry.lastLogin ? new Date(entry.lastLogin) : new Date(0),
        koreId: entry.koreId ?? '',
        vipAddress: entry.vipAddress ?? '',
        permissions: Array.isArray(entry.permissions) ? entry.permissions : [],
        mfaEnabled: Boolean(entry.mfaEnabled),
      })));
    } catch (error) {
      console.error('Failed to load live user directory:', error);
      setUsers([]);
      setLoadError(error instanceof Error ? error.message : 'Failed to load live user directory');
    } finally {
      setIsLoading(false);
    }
  }, [user.id]);

  useEffect(() => {
    reloadUsers();
  }, [reloadUsers]);

  const filteredUsers = users.filter(u => {
    const matchesSearch = u.username.toLowerCase().includes(searchTerm.toLowerCase()) ||
                         u.email.toLowerCase().includes(searchTerm.toLowerCase());
    const matchesRole = selectedRole === 'all' || u.role === selectedRole;
    return matchesSearch && matchesRole;
  });

  const handleCreateUser = () => {
    setLoadError('');
    setIsCreatingUser(true);
    onUserAction('Opening create user form');
  };

  const handleSubmitNewUser = useCallback(async () => {
    const token = localStorage.getItem('korenet_admin_token') || user.id;
    setLoadError('');

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/usermanagement/users`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify({
          username: newUsername.trim(),
          email: newEmail.trim(),
          role: newRole,
          mfaEnabled: newMfa,
        }),
      });

      if (!response.ok) {
        throw new Error('Failed to create user in live directory');
      }

      setNewUsername('');
      setNewEmail('');
      setNewRole('Operator');
      setNewMfa(false);
      setIsCreatingUser(false);
      onUserAction(`Created user: ${newEmail.trim()}`);
      await reloadUsers();
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : 'Failed to create user');
    }
  }, [newUsername, newEmail, newRole, newMfa, onUserAction, reloadUsers, user.id]);

  const handleEditUser = (userId: string) => {
    onUserAction(`Editing user: ${userId}`);
  };

  const handleDeleteUser = async (userId: string) => {
    const token = localStorage.getItem('korenet_admin_token') || user.id;
    setLoadError('');

    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/usermanagement/users/${encodeURIComponent(userId)}`, {
        method: 'DELETE',
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      });

      if (!response.ok) {
        throw new Error('Failed to deactivate user in live directory');
      }

      onUserAction(`Deactivated user: ${userId}`);
      await reloadUsers();
    } catch (error) {
      setLoadError(error instanceof Error ? error.message : 'Failed to deactivate user');
    }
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

        {isLoading && (
          <div className="table-row">
            <div className="cell live-data-message">Loading live user directory...</div>
          </div>
        )}

        {!isLoading && filteredUsers.map(managedUser => (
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

        {!isLoading && filteredUsers.length === 0 && (
          <div className="table-row">
            <div className="cell live-data-message">
              {loadError || 'No live user directory data is available for this screen.'}
            </div>
          </div>
        )}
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

      {loadError && (
        <div className="error-banner">{loadError}</div>
      )}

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
