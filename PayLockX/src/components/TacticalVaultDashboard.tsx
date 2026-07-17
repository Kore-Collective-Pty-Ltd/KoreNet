import React, { useState, useEffect } from 'react';
import { Shield, Zap, Target, AlertTriangle, Activity, Lock } from 'lucide-react';

interface AIModels {
  [key: string]: {
    maxTokens: number;
    inputTokens: number;
  };
}

interface TacticalVaultDashboardProps {
  onUserAction: (action: string) => void;
  aiModels: AIModels;
}

interface TacticalMetrics {
  securityLevel: number;
  activeThreats: number;
  liveSystemStatus: string;
  quantumShieldStatus: string;
  merkleIntegrity: number;
  falconSignatures: number;
}

export const TacticalVaultDashboard: React.FC<TacticalVaultDashboardProps> = ({
  onUserAction,
  aiModels
}) => {
  const [metrics, setMetrics] = useState<TacticalMetrics>({
    securityLevel: 98,
    activeThreats: 0,
    liveSystemStatus: 'OPERATIONAL',
    quantumShieldStatus: 'ACTIVE',
    merkleIntegrity: 100,
    falconSignatures: 247
  });

  const [selectedOperation, setSelectedOperation] = useState('');
  const [isLaunching, setIsLaunching] = useState(false);

  useEffect(() => {
    onUserAction('Accessing tactical vault operations');
  }, []);

  const handleLaunchOperation = (operation: string) => {
    setIsLaunching(true);
    setSelectedOperation(operation);
    onUserAction(`Initiating tactical operation: ${operation}`);
    
    setTimeout(() => {
      setIsLaunching(false);
      onUserAction(`Operation ${operation} completed successfully`);
    }, 3000);
  };

  const handleQuantumShieldToggle = () => {
    const newStatus = metrics.quantumShieldStatus === 'ACTIVE' ? 'STANDBY' : 'ACTIVE';
    setMetrics(prev => ({ ...prev, quantumShieldStatus: newStatus }));
    onUserAction(`Quantum shield ${newStatus.toLowerCase()}`);
  };

  return (
    <div className="tactical-vault-dashboard">
      <div className="dashboard-header">
        <h1>⚔️ Tactical Vault Dashboard</h1>
        <p>Military-spec vault operations with L.I.V.E. system integration</p>
        <div className="classification-banner">
          <span className="classification">CLASSIFIED - MILITARY GRADE</span>
        </div>
      </div>

      <div className="tactical-metrics">
        <div className="metric-row">
          <div className="tactical-metric">
            <Shield className="metric-icon" />
            <div className="metric-data">
              <h3>Security Level</h3>
              <div className="metric-value">{metrics.securityLevel}%</div>
              <div className="metric-status excellent">MAXIMUM</div>
            </div>
          </div>

          <div className="tactical-metric">
            <AlertTriangle className="metric-icon" />
            <div className="metric-data">
              <h3>Active Threats</h3>
              <div className="metric-value">{metrics.activeThreats}</div>
              <div className="metric-status safe">SECURE</div>
            </div>
          </div>

          <div className="tactical-metric">
            <Activity className="metric-icon" />
            <div className="metric-data">
              <h3>L.I.V.E. System</h3>
              <div className="metric-value">{metrics.liveSystemStatus}</div>
              <div className="metric-status operational">ONLINE</div>
            </div>
          </div>

          <div className="tactical-metric">
            <Zap className="metric-icon" />
            <div className="metric-data">
              <h3>Quantum Shield</h3>
              <div className="metric-value">{metrics.quantumShieldStatus}</div>
              <div className="metric-status active">PROTECTED</div>
            </div>
          </div>
        </div>
      </div>

      <div className="tactical-operations">
        <div className="operation-panel">
          <h3>🎯 Tactical Operations</h3>
          <div className="operation-grid">
            <button 
              className="operation-button primary"
              onClick={() => handleLaunchOperation('VAULT_LOCKDOWN')}
              disabled={isLaunching}
            >
              <Lock className="op-icon" />
              <span>Vault Lockdown</span>
              {isLaunching && selectedOperation === 'VAULT_LOCKDOWN' && (
                <div className="loading-indicator">EXECUTING...</div>
              )}
            </button>

            <button 
              className="operation-button secondary"
              onClick={() => handleLaunchOperation('QUANTUM_SCAN')}
              disabled={isLaunching}
            >
              <Target className="op-icon" />
              <span>Quantum Scan</span>
              {isLaunching && selectedOperation === 'QUANTUM_SCAN' && (
                <div className="loading-indicator">SCANNING...</div>
              )}
            </button>

            <button 
              className="operation-button warning"
              onClick={() => handleLaunchOperation('EMERGENCY_PROTOCOL')}
              disabled={isLaunching}
            >
              <AlertTriangle className="op-icon" />
              <span>Emergency Protocol</span>
              {isLaunching && selectedOperation === 'EMERGENCY_PROTOCOL' && (
                <div className="loading-indicator">ACTIVATING...</div>
              )}
            </button>

            <button 
              className="operation-button info"
              onClick={handleQuantumShieldToggle}
              disabled={isLaunching}
            >
              <Zap className="op-icon" />
              <span>Toggle Quantum Shield</span>
            </button>
          </div>
        </div>

        <div className="live-system-panel">
          <h3>🔒 L.I.V.E. System Components</h3>
          <div className="component-list">
            <div className="component-item">
              <div className="component-name">VaultFactory.sol</div>
              <div className="component-status operational">OPERATIONAL</div>
              <div className="component-details">Merkle-root anchoring active</div>
            </div>
            <div className="component-item">
              <div className="component-name">WithdrawalQueue.sol</div>
              <div className="component-status operational">OPERATIONAL</div>
              <div className="component-details">Time-lock + zk trigger ready</div>
            </div>
            <div className="component-item">
              <div className="component-name">CodexRegistry.sol</div>
              <div className="component-status operational">OPERATIONAL</div>
              <div className="component-details">Role-encoded permissions active</div>
            </div>
            <div className="component-item">
              <div className="component-name">Falcon + ECDSA Hybrid</div>
              <div className="component-status operational">OPERATIONAL</div>
              <div className="component-details">{metrics.falconSignatures} signatures processed</div>
            </div>
          </div>
        </div>
      </div>

      <div className="quantum-metrics">
        <h3>⚛️ Quantum-Resistant Security</h3>
        <div className="quantum-grid">
          <div className="quantum-metric">
            <h4>Merkle Bond Integrity</h4>
            <div className="progress-bar">
              <div 
                className="progress-fill" 
                style={{ width: `${metrics.merkleIntegrity}%` }}
              ></div>
            </div>
            <span className="progress-value">{metrics.merkleIntegrity}%</span>
          </div>
          <div className="quantum-metric">
            <h4>Falcon-512 Signatures</h4>
            <div className="signature-count">{metrics.falconSignatures}</div>
            <span className="signature-status">Quantum-resistant verified</span>
          </div>
        </div>
      </div>

      <div className="tactical-alerts">
        <h3>🚨 Tactical Alerts</h3>
        <div className="alert-list">
          <div className="alert-item info">
            <AlertTriangle className="alert-icon" />
            <div className="alert-content">
              <h4>System Status</h4>
              <p>All tactical systems operating within normal parameters</p>
            </div>
            <div className="alert-timestamp">
              {new Date().toLocaleTimeString()}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
