import React, { useState, useEffect } from 'react';
import './UserProfile.css';
import { api } from '../services/api';

interface UserProfileProps {
  user: {
    email: string;
    username: string;
    token: string;
    isVIP: boolean;
    permissions: string[];
  };
}

interface ProfileData {
  email: string;
  username: string;
  userType: string;
  vaultAccess: string[];
  createdAt?: string;
  lastLogin?: string;
  apiKey?: string;
  signingKeys: string[];
  authorizedOperations: string[];
}

interface LiveProfileResponse {
  email?: string;
  name?: string;
  objectId?: string;
  authenticationMethod?: string;
  roles?: string[];
  permissions?: {
    canStageTransfers?: boolean;
    canReleaseTransfers?: boolean;
    requiresApproval?: boolean;
    canViewPdfs?: boolean;
    canReadVault?: boolean;
    canWriteVault?: boolean;
    canReadTransfers?: boolean;
    canWriteTransfers?: boolean;
    isSuperAdmin?: boolean;
  };
}

const UserProfile: React.FC<UserProfileProps> = ({ user }) => {
  const [profileData, setProfileData] = useState<ProfileData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showApiKey, setShowApiKey] = useState(false);

  useEffect(() => {
    loadProfileData();
  }, [user.email]);

  const loadProfileData = async () => {
    try {
      setLoading(true);
      setError('');

      const response = await api.get<LiveProfileResponse>('/SsoAuth/profile', user.token);
      setProfileData(mapProfileData(response));
    } catch (error) {
      setError('Failed to load profile data');
      setProfileData(null);
      console.error('Error loading profile:', error);
    } finally {
      setLoading(false);
    }
  };

  const mapProfileData = (response: LiveProfileResponse): ProfileData => {
    const roles = response.roles || [];
    const permissions = response.permissions || {};
    const vaultAccess: string[] = [];
    const authorizedOperations: string[] = [];

    if (permissions.canReadVault) {
      vaultAccess.push('vault_read');
    }

    if (permissions.canWriteVault) {
      vaultAccess.push('vault_write');
    }

    if (permissions.canReadTransfers) {
      authorizedOperations.push('transfers_read');
    }

    if (permissions.canStageTransfers) {
      authorizedOperations.push('transfers_stage');
    }

    if (permissions.canReleaseTransfers) {
      authorizedOperations.push('transfers_release');
    }

    if (permissions.canViewPdfs) {
      authorizedOperations.push('pdf_view');
    }

    if (permissions.requiresApproval) {
      authorizedOperations.push('approval_required');
    }

    if (permissions.isSuperAdmin) {
      authorizedOperations.push('superadmin');
    }

    return {
      email: response.email || user.email,
      username: response.name || user.username,
      userType: permissions.isSuperAdmin ? 'Super Admin' : user.isVIP ? 'VIP' : roles.length > 0 ? 'Authenticated' : 'Standard',
      vaultAccess,
      createdAt: undefined,
      lastLogin: undefined,
      signingKeys: [],
      authorizedOperations,
    };
  };

  const generateNewApiKey = async () => {
    try {
      const result = await api.post<{ apiKey?: string; apiKeyId?: string; success?: boolean }>('/onboarding/generate-api-key', {
          email: user.email,
          permissions: user.permissions
        }, user.token);

      if (result.success && result.apiKey) {
        setProfileData(prev => prev ? { ...prev, apiKey: result.apiKey } : null);
      } else {
        setError('Failed to generate API key');
      }
    } catch (error) {
      setError('Failed to generate API key');
      console.error('Error generating API key:', error);
    }
  };

  if (loading) {
    return (
      <div className="loading-container">
        <div className="loading-spinner"></div>
        <p>Loading profile...</p>
      </div>
    );
  }

  if (!profileData) {
    return (
      <div className="error-container">
        <p>Failed to load profile data</p>
      </div>
    );
  }

  return (
    <div className="user-profile-container">
      <div className="profile-header">
        <h2>User Profile</h2>
        <div className="profile-status">
          <span className={`status-badge ${user.isVIP ? 'vip' : 'standard'}`}>
            {profileData.userType}
          </span>
        </div>
      </div>

      {error && (
        <div className="error-message">
          {error}
        </div>
      )}

      <div className="profile-sections">
        <div className="profile-section">
          <h3>Basic Information</h3>
          <div className="profile-grid">
            <div className="profile-item">
              <span className="label">Email:</span>
              <span className="value">{profileData.email}</span>
            </div>
            <div className="profile-item">
              <span className="label">Username:</span>
              <span className="value">{profileData.username}</span>
            </div>
            <div className="profile-item">
              <span className="label">User Type:</span>
              <span className="value">{profileData.userType}</span>
            </div>
            <div className="profile-item">
              <span className="label">Created:</span>
              <span className="value">{profileData.createdAt ? new Date(profileData.createdAt).toLocaleDateString() : 'Unavailable from live profile'}</span>
            </div>
            <div className="profile-item">
              <span className="label">Last Login:</span>
              <span className="value">{profileData.lastLogin ? new Date(profileData.lastLogin).toLocaleString() : 'Unavailable from live profile'}</span>
            </div>
          </div>
        </div>

        <div className="profile-section">
          <h3>Vault Access</h3>
          <div className="access-list">
            {profileData.vaultAccess.length > 0 ? profileData.vaultAccess.map((access, index) => (
              <div key={index} className="access-item">
                <span className="access-icon">✓</span>
                <span className="access-name">{access.replace('_', ' ').toUpperCase()}</span>
              </div>
            )) : (
              <div className="access-item">
                <span className="access-name">No live vault access entries were returned for this user.</span>
              </div>
            )}
          </div>
        </div>

        <div className="profile-section">
          <h3>Authorized Operations</h3>
          <div className="operations-list">
            {profileData.authorizedOperations.length > 0 ? profileData.authorizedOperations.map((operation, index) => (
              <div key={index} className="operation-item">
                <span className="operation-icon">🔐</span>
                <span className="operation-name">{operation.replace('_', ' ').toUpperCase()}</span>
              </div>
            )) : (
              <div className="operation-item">
                <span className="operation-name">No live operation permissions were returned for this user.</span>
              </div>
            )}
          </div>
        </div>

        <div className="profile-section">
          <h3>API Access & Authentication</h3>
          <div className="api-key-section">
            {profileData.apiKey ? (
              <div className="api-key-item">
                <span className="label">Current API Key:</span>
                <div className="api-key-value">
                  <span className="api-key-text">
                    {showApiKey ? profileData.apiKey : '••••••••••••••••••••••••••••••••••••••••••••••••••'}
                  </span>
                  <button 
                    onClick={() => setShowApiKey(!showApiKey)}
                    className="toggle-visibility-btn"
                  >
                    {showApiKey ? '👁️‍🗨️' : '👁️'}
                  </button>
                </div>
              </div>
            ) : (
              <div className="no-api-key">
                <p>No API key generated yet. Generate one to access KoreNet APIs programmatically.</p>
              </div>
            )}
            
            <div className="api-key-actions">
              <button 
                onClick={generateNewApiKey}
                className="generate-key-btn"
              >
                {profileData.apiKey ? 'Regenerate API Key' : 'Generate API Key'}
              </button>
            </div>

            <div className="api-usage-info">
              <h4>API Usage Information</h4>
              <div className="usage-grid">
                <div className="usage-item">
                  <span className="usage-label">Unified API Endpoint:</span>
                  <span className="usage-value">https://api.korenet.cloud</span>
                </div>
                <div className="usage-item">
                  <span className="usage-label">REST API Endpoint:</span>
                  <span className="usage-value">https://api.korenet.cloud/api</span>
                </div>
                <div className="usage-item">
                  <span className="usage-label">Authentication Method:</span>
                  <span className="usage-value">Bearer Token or API Key Header</span>
                </div>
                <div className="usage-item">
                  <span className="usage-label">Rate Limit:</span>
                  <span className="usage-value">100 requests/minute</span>
                </div>
              </div>
              
              <div className="api-examples">
                <h5>Usage Examples:</h5>
                <div className="code-example">
                  <strong>Bearer Token Authentication:</strong>
                  <code>Authorization: Bearer {user.token.substring(0, 20)}...</code>
                </div>
                <div className="code-example">
                  <strong>API Key Authentication:</strong>
                  <code>X-API-Key: {profileData.apiKey ? profileData.apiKey.substring(0, 20) + '...' : 'your-api-key'}</code>
                </div>
              </div>
            </div>
          </div>
        </div>

        <div className="profile-section">
          <h3>Signing Keys</h3>
          <div className="signing-keys-list">
            {profileData.signingKeys.length > 0 ? profileData.signingKeys.map((key, index) => (
              <div key={index} className="signing-key-item">
                <span className="key-icon">🔑</span>
                <span className="key-name">{key}</span>
                <span className="key-status active">Active</span>
              </div>
            )) : (
              <div className="signing-key-item">
                <span className="key-name">Signing key metadata is not exposed by the live profile endpoint.</span>
              </div>
            )}
          </div>
        </div>

        <div className="profile-section">
          <h3>Security Settings</h3>
          <div className="security-settings">
            <div className="security-item">
              <span className="security-label">Two-Factor Authentication:</span>
              <span className="security-status enabled">Enabled</span>
            </div>
            <div className="security-item">
              <span className="security-label">Multi-Signature Required:</span>
              <span className="security-status enabled">Enabled</span>
            </div>
            <div className="security-item">
              <span className="security-label">Session Timeout:</span>
              <span className="security-value">24 hours</span>
            </div>
          </div>
        </div>
      </div>

      <div className="profile-actions">
        <button className="action-btn primary">Update Profile</button>
        <button className="action-btn secondary">Change Password</button>
        <button className="action-btn secondary">Download Certificates</button>
      </div>
    </div>
  );
};

export default UserProfile;
