import React, { useState, useEffect } from 'react';
import { Layers, Shield, Zap, Globe, Cpu, Eye, Users, Infinity } from 'lucide-react';

interface AIModels {
  [key: string]: {
    maxTokens: number;
    inputTokens: number;
  };
}

interface AutoboxxDashboardProps {
  onUserAction: (action: string) => void;
  aiModels: AIModels;
}

interface ProtocolLayer {
  id: number;
  name: string;
  description: string;
  status: 'ACTIVE' | 'STANDBY' | 'MAINTENANCE';
  performance: number;
  icon: React.ReactNode;
}

export const AutoboxxDashboard: React.FC<AutoboxxDashboardProps> = ({
  onUserAction,
  aiModels
}) => {
  const [protocolLayers] = useState<ProtocolLayer[]>([
    {
      id: 0,
      name: 'Benjii Core',
      description: 'Quantum Command Nexus with Livinci Quantum Core and AutoSentinel AI',
      status: 'ACTIVE',
      performance: 98,
      icon: <Cpu className="layer-icon" />
    },
    {
      id: 1,
      name: 'AutoVault',
      description: 'Perpetual Asset Engine with RWA tokenization',
      status: 'ACTIVE',
      performance: 96,
      icon: <Shield className="layer-icon" />
    },
    {
      id: 2,
      name: 'EcoFortress',
      description: 'Environmental Cyber Grid with IoT sensors',
      status: 'ACTIVE',
      performance: 94,
      icon: <Globe className="layer-icon" />
    },
    {
      id: 3,
      name: 'AutoDeFi',
      description: 'Self-Optimizing Finance with NexusSwap X, AutoStake Pro, LendMatrix',
      status: 'ACTIVE',
      performance: 97,
      icon: <Zap className="layer-icon" />
    },
    {
      id: 4,
      name: 'CyberShield',
      description: 'Global Encryption Layer',
      status: 'ACTIVE',
      performance: 99,
      icon: <Shield className="layer-icon" />
    },
    {
      id: 5,
      name: 'MetaCommand',
      description: 'Entertainment & Governance with VR components',
      status: 'ACTIVE',
      performance: 92,
      icon: <Eye className="layer-icon" />
    },
    {
      id: 6,
      name: 'AutoChain',
      description: 'Scalability Core with 250,000 TPS',
      status: 'ACTIVE',
      performance: 95,
      icon: <Layers className="layer-icon" />
    },
    {
      id: 7,
      name: 'AutoLoop',
      description: 'Perpetual Sustainability with Infinity Engine',
      status: 'ACTIVE',
      performance: 93,
      icon: <Infinity className="layer-icon" />
    }
  ]);

  const [selectedLayer, setSelectedLayer] = useState<number | null>(null);
  const [systemMetrics, setSystemMetrics] = useState({
    totalTPS: 247832,
    sniffSniffAlerts: 0,
    frontlinersStatus: 'OPERATIONAL',
    hardkoreDefense: 'MAXIMUM'
  });

  useEffect(() => {
    onUserAction('Monitoring Autoboxx Protocol multi-system status');
  }, []);

  const handleLayerSelect = (layerId: number) => {
    setSelectedLayer(layerId);
    const layer = protocolLayers.find(l => l.id === layerId);
    onUserAction(`Inspecting Layer ${layerId}: ${layer?.name}`);
  };

  const handleSystemAction = (action: string) => {
    onUserAction(`Executing system action: ${action}`);
  };

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'ACTIVE': return 'status-active';
      case 'STANDBY': return 'status-standby';
      case 'MAINTENANCE': return 'status-maintenance';
      default: return 'status-unknown';
    }
  };

  return (
    <div className="autoboxx-dashboard">
      <div className="dashboard-header">
        <h1>🤖 Autoboxx Protocol Dashboard</h1>
        <p>Multi-system status monitoring with LICK engine and Frontliners integration</p>
        <div className="protocol-badge">
          <span className="badge-text">7-LAYER PROTOCOL ACTIVE</span>
        </div>
      </div>

      <div className="system-overview">
        <div className="overview-metrics">
          <div className="metric-card">
            <Zap className="metric-icon" />
            <div className="metric-content">
              <h3>Total TPS</h3>
              <div className="metric-value">{systemMetrics.totalTPS.toLocaleString()}</div>
              <span className="metric-label">Transactions per second</span>
            </div>
          </div>

          <div className="metric-card">
            <Eye className="metric-icon" />
            <div className="metric-content">
              <h3>SNIFF SNIFF AI</h3>
              <div className="metric-value">{systemMetrics.sniffSniffAlerts}</div>
              <span className="metric-label">Active threat alerts</span>
            </div>
          </div>

          <div className="metric-card">
            <Users className="metric-icon" />
            <div className="metric-content">
              <h3>FRONTLINERS</h3>
              <div className="metric-value">{systemMetrics.frontlinersStatus}</div>
              <span className="metric-label">A.R.T.O.O. units status</span>
            </div>
          </div>

          <div className="metric-card">
            <Shield className="metric-icon" />
            <div className="metric-content">
              <h3>HardKore Defense</h3>
              <div className="metric-value">{systemMetrics.hardkoreDefense}</div>
              <span className="metric-label">Security level</span>
            </div>
          </div>
        </div>
      </div>

      <div className="protocol-layers">
        <h3>🏗️ Protocol Layer Status</h3>
        <div className="layers-grid">
          {protocolLayers.map(layer => (
            <div 
              key={layer.id}
              className={`layer-card ${selectedLayer === layer.id ? 'selected' : ''}`}
              onClick={() => handleLayerSelect(layer.id)}
            >
              <div className="layer-header">
                {layer.icon}
                <div className="layer-info">
                  <h4>Layer {layer.id}: {layer.name}</h4>
                  <span className={`layer-status ${getStatusColor(layer.status)}`}>
                    {layer.status}
                  </span>
                </div>
              </div>
              <div className="layer-description">
                {layer.description}
              </div>
              <div className="layer-performance">
                <div className="performance-bar">
                  <div 
                    className="performance-fill"
                    style={{ width: `${layer.performance}%` }}
                  ></div>
                </div>
                <span className="performance-value">{layer.performance}%</span>
              </div>
            </div>
          ))}
        </div>
      </div>

      {selectedLayer !== null && (
        <div className="layer-details">
          <h3>🔍 Layer {selectedLayer} Details</h3>
          <div className="details-content">
            <div className="detail-section">
              <h4>Performance Metrics</h4>
              <div className="metrics-list">
                <div className="metric-item">
                  <span className="metric-name">Uptime</span>
                  <span className="metric-value">99.97%</span>
                </div>
                <div className="metric-item">
                  <span className="metric-name">Response Time</span>
                  <span className="metric-value">12ms</span>
                </div>
                <div className="metric-item">
                  <span className="metric-name">Throughput</span>
                  <span className="metric-value">31,247 ops/sec</span>
                </div>
              </div>
            </div>
            <div className="detail-actions">
              <button 
                className="action-button primary"
                onClick={() => handleSystemAction(`Optimize Layer ${selectedLayer}`)}
              >
                Optimize Layer
              </button>
              <button 
                className="action-button secondary"
                onClick={() => handleSystemAction(`Restart Layer ${selectedLayer}`)}
              >
                Restart Layer
              </button>
            </div>
          </div>
        </div>
      )}

      <div className="system-actions">
        <h3>⚡ System Actions</h3>
        <div className="actions-grid">
          <button 
            className="system-action-button"
            onClick={() => handleSystemAction('Full System Scan')}
          >
            <Eye className="action-icon" />
            Full System Scan
          </button>
          <button 
            className="system-action-button"
            onClick={() => handleSystemAction('Optimize All Layers')}
          >
            <Zap className="action-icon" />
            Optimize All Layers
          </button>
          <button 
            className="system-action-button"
            onClick={() => handleSystemAction('Generate System Report')}
          >
            <Layers className="action-icon" />
            Generate Report
          </button>
          <button 
            className="system-action-button"
            onClick={() => handleSystemAction('Emergency Protocols')}
          >
            <Shield className="action-icon" />
            Emergency Protocols
          </button>
        </div>
      </div>
    </div>
  );
};
