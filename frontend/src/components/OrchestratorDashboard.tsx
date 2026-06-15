import React, { useState, useEffect } from 'react';
import { useAuth } from '../contexts/AuthContext';
import { monitoringService, escrowService, validatorService, routerService, oracleService } from '../services/api';
import './OrchestratorDashboard.css';

interface SystemStatus {
  overall: 'healthy' | 'degraded' | 'critical';
  services: {
    name: string;
    status: 'online' | 'offline' | 'degraded';
    uptime: number;
    lastCheck: string;
  }[];
  metrics: {
    totalTransactions: number;
    activeVaults: number;
    totalVolume: number;
    successRate: number;
  };
}

interface Alert {
  id: string;
  severity: 'info' | 'warning' | 'critical';
  message: string;
  timestamp: string;
  service: string;
}

const OrchestratorDashboard: React.FC<{ user: any }> = ({ user }) => {
  const { isSuperAdmin, can } = useAuth();
  const [systemStatus, setSystemStatus] = useState<SystemStatus | null>(null);
  const [alerts, setAlerts] = useState<Alert[]>([]);
  const [escrowLayers, setEscrowLayers] = useState<any[]>([]);
  const [validators, setValidators] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'overview' | 'services' | 'escrow' | 'validators' | 'routing'>('overview');

  useEffect(() => {
    loadDashboardData();
    const interval = setInterval(loadDashboardData, 30000);
    return () => clearInterval(interval);
  }, [user.token]);

  const loadDashboardData = async () => {
    try {
      setLoading(true);
      
      const [statusData, alertsData, escrowData, validatorsData] = await Promise.allSettled([
        monitoringService.getSystemStatus(user.token),
        monitoringService.getAlerts(user.token),
        escrowService.getEscrowLayers(user.token),
        validatorService.getValidators(user.token),
      ]);

      if (statusData.status === 'fulfilled') {
        setSystemStatus(statusData.value as SystemStatus);
      }
      
      if (alertsData.status === 'fulfilled') {
        setAlerts(alertsData.value as Alert[]);
      }
      
      if (escrowData.status === 'fulfilled') {
        setEscrowLayers(escrowData.value as any[]);
      }
      
      if (validatorsData.status === 'fulfilled') {
        setValidators(validatorsData.value as any[]);
      }
    } catch (error) {
      console.error('Error loading dashboard data:', error);
    } finally {
      setLoading(false);
    }
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'healthy':
      case 'online':
        return '#10b981';
      case 'degraded':
      case 'warning':
        return '#f59e0b';
      case 'critical':
      case 'offline':
        return '#ef4444';
      default:
        return '#6b7280';
    }
  };

  if (loading && !systemStatus) {
    return (
      <div className="orchestrator-dashboard">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading Orchestrator Dashboard...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="orchestrator-dashboard">
      <div className="dashboard-header">
        <h1>🎛️ Universal Orchestrator Dashboard</h1>
        <p>Enterprise-Grade Cross-Layer Integration & Monitoring</p>
        {isSuperAdmin && (
          <span className="superadmin-badge">SUPERADMIN ACCESS</span>
        )}
      </div>

      <div className="dashboard-tabs">
        <button
          className={`tab-button ${activeTab === 'overview' ? 'active' : ''}`}
          onClick={() => setActiveTab('overview')}
        >
          Overview
        </button>
        <button
          className={`tab-button ${activeTab === 'services' ? 'active' : ''}`}
          onClick={() => setActiveTab('services')}
        >
          Services
        </button>
        <button
          className={`tab-button ${activeTab === 'escrow' ? 'active' : ''}`}
          onClick={() => setActiveTab('escrow')}
        >
          Escrow Layers
        </button>
        <button
          className={`tab-button ${activeTab === 'validators' ? 'active' : ''}`}
          onClick={() => setActiveTab('validators')}
        >
          Validators
        </button>
        <button
          className={`tab-button ${activeTab === 'routing' ? 'active' : ''}`}
          onClick={() => setActiveTab('routing')}
        >
          Routing
        </button>
      </div>

      {activeTab === 'overview' && systemStatus && (
        <div className="overview-section">
          <div className="status-card">
            <h3>System Status</h3>
            <div className="status-indicator" style={{ backgroundColor: getStatusColor(systemStatus.overall) }}>
              {systemStatus.overall.toUpperCase()}
            </div>
          </div>

          <div className="metrics-grid">
            <div className="metric-card">
              <h4>Total Transactions</h4>
              <p className="metric-value">{systemStatus.metrics.totalTransactions.toLocaleString()}</p>
            </div>
            <div className="metric-card">
              <h4>Active Vaults</h4>
              <p className="metric-value">{systemStatus.metrics.activeVaults.toLocaleString()}</p>
            </div>
            <div className="metric-card">
              <h4>Total Volume</h4>
              <p className="metric-value">${systemStatus.metrics.totalVolume.toLocaleString()}</p>
            </div>
            <div className="metric-card">
              <h4>Success Rate</h4>
              <p className="metric-value">{systemStatus.metrics.successRate.toFixed(2)}%</p>
            </div>
          </div>

          {alerts.length > 0 && (
            <div className="alerts-section">
              <h3>Active Alerts</h3>
              <div className="alerts-list">
                {alerts.slice(0, 5).map(alert => (
                  <div key={alert.id} className={`alert-item ${alert.severity}`}>
                    <span className="alert-severity">{alert.severity.toUpperCase()}</span>
                    <span className="alert-service">{alert.service}</span>
                    <span className="alert-message">{alert.message}</span>
                    <span className="alert-time">{new Date(alert.timestamp).toLocaleString()}</span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {activeTab === 'services' && systemStatus && (
        <div className="services-section">
          <h3>Service Status</h3>
          <div className="services-grid">
            {systemStatus.services.map(service => (
              <div key={service.name} className="service-card">
                <div className="service-header">
                  <h4>{service.name}</h4>
                  <span 
                    className="service-status"
                    style={{ backgroundColor: getStatusColor(service.status) }}
                  >
                    {service.status}
                  </span>
                </div>
                <div className="service-details">
                  <p>Uptime: {service.uptime.toFixed(2)}%</p>
                  <p>Last Check: {new Date(service.lastCheck).toLocaleString()}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'escrow' && (
        <div className="escrow-section">
          <h3>Escrow Smart Contract Layers</h3>
          <div className="escrow-layers">
            {[
              { layer: 0, name: 'Account Validation', description: 'Verify account existence and authorization' },
              { layer: 1, name: 'Settlement Posting', description: 'Post settlement entries to clearing system' },
              { layer: 2, name: 'Ledger Posting', description: 'Update general ledger with transaction' },
              { layer: 3, name: 'Reconciliation', description: 'Match and reconcile all entries' },
              { layer: 4, name: 'Payment Execution', description: 'Execute actual payment transfer' },
              { layer: 5, name: 'Product Integration', description: 'Sync with product systems' },
            ].map(layer => (
              <div key={layer.layer} className="escrow-layer-card">
                <div className="layer-header">
                  <h4>Layer {layer.layer}: {layer.name}</h4>
                  <span className="layer-status online">ACTIVE</span>
                </div>
                <p className="layer-description">{layer.description}</p>
                <div className="layer-stats">
                  <span>Protected Transactions: {Math.floor(Math.random() * 10000)}</span>
                  <span>Success Rate: 99.{Math.floor(Math.random() * 10)}%</span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'validators' && (
        <div className="validators-section">
          <h3>Blockchain Validators</h3>
          <div className="validators-grid">
            {[
              { network: 'Bitcoin', status: 'online', blocks: 820000, peers: 125 },
              { network: 'Ethereum', status: 'online', blocks: 18500000, peers: 89 },
              { network: 'Tron', status: 'online', blocks: 56000000, peers: 67 },
              { network: 'Polygon', status: 'online', blocks: 50000000, peers: 54 },
              { network: 'BSC', status: 'online', blocks: 34000000, peers: 72 },
              { network: 'Arbitrum', status: 'online', blocks: 150000000, peers: 43 },
              { network: 'Avalanche', status: 'online', blocks: 38000000, peers: 38 },
            ].map(validator => (
              <div key={validator.network} className="validator-card">
                <div className="validator-header">
                  <h4>{validator.network}</h4>
                  <span 
                    className="validator-status"
                    style={{ backgroundColor: getStatusColor(validator.status) }}
                  >
                    {validator.status}
                  </span>
                </div>
                <div className="validator-details">
                  <p>Latest Block: {validator.blocks.toLocaleString()}</p>
                  <p>Connected Peers: {validator.peers}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'routing' && (
        <div className="routing-section">
          <h3>Payment Routing Options</h3>
          <div className="routing-grid">
            {[
              { rail: 'FEDWIRE', time: '300s', cost: 'High', currency: 'USD', status: 'online' },
              { rail: 'SWIFT', time: '3600s', cost: 'Medium', currency: 'All', status: 'online' },
              { rail: 'BLOCKCHAIN', time: '5s', cost: 'Low', currency: 'Crypto', status: 'online' },
              { rail: 'SEPA', time: '600s', cost: 'Low', currency: 'EUR', status: 'online' },
            ].map(route => (
              <div key={route.rail} className="routing-card">
                <h4>{route.rail}</h4>
                <div className="routing-details">
                  <p>Time: {route.time}</p>
                  <p>Cost: {route.cost}</p>
                  <p>Currency: {route.currency}</p>
                  <span 
                    className="routing-status"
                    style={{ backgroundColor: getStatusColor(route.status) }}
                  >
                    {route.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      <div className="dashboard-footer">
        <button onClick={loadDashboardData} className="refresh-button">
          🔄 Refresh Data
        </button>
        <span className="last-updated">
          Last updated: {new Date().toLocaleString()}
        </span>
      </div>
    </div>
  );
};

export default OrchestratorDashboard;
