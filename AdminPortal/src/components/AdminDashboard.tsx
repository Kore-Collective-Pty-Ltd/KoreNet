import React, { useState, useEffect } from 'react';
import { Users, Shield, Activity, AlertTriangle, TrendingUp, Database } from 'lucide-react';

interface User {
  id: string;
  username: string;
  email: string;
  role: string;
  permissions: string[];
  koreId?: string;
  vipAddress?: string;
}

interface AdminDashboardProps {
  user: User;
  onUserAction: (action: string) => void;
}

interface SystemMetrics {
  totalUsers: number;
  activeUsers: number;
  securityAlerts: number;
  systemHealth: number;
  dataIntegrity: number;
  complianceScore: number;
}

export const AdminDashboard: React.FC<AdminDashboardProps> = ({
  user,
  onUserAction
}) => {
  const [metrics] = useState<SystemMetrics>({
    totalUsers: 1247,
    activeUsers: 892,
    securityAlerts: 3,
    systemHealth: 98,
    dataIntegrity: 99,
    complianceScore: 97
  });

  const [recentActivities] = useState([
    { id: 1, action: 'User Login', user: 'admin@korenet.cloud', timestamp: new Date(Date.now() - 300000) },
    { id: 2, action: 'Security Scan', user: 'system', timestamp: new Date(Date.now() - 600000) },
    { id: 3, action: 'Vault Access', user: 'vault.manager@korenet.cloud', timestamp: new Date(Date.now() - 900000) }
  ]);

  useEffect(() => {
    onUserAction('Viewing admin dashboard');
  }, []);

  const handleQuickAction = (action: string) => {
    onUserAction(`Quick action: ${action}`);
  };

  return (
    <div className="admin-dashboard">
      <div className="dashboard-header">
        <h1>🛡️ Admin Dashboard</h1>
        <p>Welcome back, {user.username}! Here's your system overview.</p>
        <div className="user-info">
          <span className="kore-id">KoreID: {user.koreId}</span>
          <span className="vip-address">VIP: {user.vipAddress}</span>
        </div>
      </div>

      <div className="metrics-overview">
        <div className="metric-card">
          <div className="metric-icon">
            <Users className="icon" />
          </div>
          <div className="metric-content">
            <h3>Total Users</h3>
            <div className="metric-value">{metrics.totalUsers.toLocaleString()}</div>
            <span className="metric-subtitle">{metrics.activeUsers} active</span>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-icon">
            <Shield className="icon" />
          </div>
          <div className="metric-content">
            <h3>Security Status</h3>
            <div className="metric-value">{metrics.securityAlerts}</div>
            <span className="metric-subtitle">Active alerts</span>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-icon">
            <Activity className="icon" />
          </div>
          <div className="metric-content">
            <h3>System Health</h3>
            <div className="metric-value">{metrics.systemHealth}%</div>
            <span className="metric-subtitle">Operational</span>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-icon">
            <Database className="icon" />
          </div>
          <div className="metric-content">
            <h3>Data Integrity</h3>
            <div className="metric-value">{metrics.dataIntegrity}%</div>
            <span className="metric-subtitle">Verified</span>
          </div>
        </div>
      </div>

      <div className="dashboard-content">
        <div className="content-section">
          <h3>🚀 Quick Actions</h3>
          <div className="quick-actions">
            <button 
              className="action-button"
              onClick={() => handleQuickAction('Create User')}
            >
              <Users size={20} />
              Create User
            </button>
            <button 
              className="action-button"
              onClick={() => handleQuickAction('Security Scan')}
            >
              <Shield size={20} />
              Security Scan
            </button>
            <button 
              className="action-button"
              onClick={() => handleQuickAction('System Report')}
            >
              <TrendingUp size={20} />
              Generate Report
            </button>
            <button 
              className="action-button"
              onClick={() => handleQuickAction('Audit Logs')}
            >
              <Database size={20} />
              View Audit Logs
            </button>
          </div>
        </div>

        <div className="content-section">
          <h3>📊 Recent Activity</h3>
          <div className="activity-list">
            {recentActivities.map(activity => (
              <div key={activity.id} className="activity-item">
                <div className="activity-info">
                  <h4>{activity.action}</h4>
                  <p>by {activity.user}</p>
                </div>
                <div className="activity-timestamp">
                  {activity.timestamp.toLocaleTimeString()}
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="content-section">
          <h3>⚠️ System Alerts</h3>
          <div className="alerts-list">
            <div className="alert-item warning">
              <AlertTriangle className="alert-icon" />
              <div className="alert-content">
                <h4>Security Update Available</h4>
                <p>New security patches are available for deployment</p>
              </div>
            </div>
            <div className="alert-item info">
              <Activity className="alert-icon" />
              <div className="alert-content">
                <h4>Scheduled Maintenance</h4>
                <p>System maintenance scheduled for tonight at 2:00 AM UTC</p>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
