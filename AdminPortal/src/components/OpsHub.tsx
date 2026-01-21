import React, { useState, useEffect } from 'react';
import { Activity, AlertTriangle, BarChart3, Database, GitBranch, Server, Shield, Terminal, TrendingUp, Zap, Brain, Cpu } from 'lucide-react';
import { DashboardHealthMonitor } from './DashboardHealthMonitor';
import { InsightsPanel } from './InsightsPanel';
import { mlApiClient, AITriage } from '../services/mlApiClient';
import { configService } from '../services/configService';

interface OpsHubProps {
  user: {
    username: string;
    role: string;
    koreId?: string;
  };
}

export const OpsHub: React.FC<OpsHubProps> = () => {
  const [activeTab, setActiveTab] = useState('overview');
  const [showInsights, setShowInsights] = useState(false);
  const [aiTriage, setAiTriage] = useState<AITriage | null>(null);
  const [nvidiaStatus, setNvidiaStatus] = useState<'online' | 'offline'>('offline');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [runbookStatus, setRunbookStatus] = useState<string | null>(null);

  useEffect(() => {
    let interval: NodeJS.Timeout | null = null;
    
    const initializeAITriage = async () => {
      try {
        await loadAITriage();
        const config = await configService.loadConfig();
        interval = setInterval(loadAITriage, config.healthCheckInterval || 30000);
      } catch (err) {
        console.error('Failed to initialize AI triage:', err);
      }
    };
    
    initializeAITriage();
    
    return () => {
      if (interval) {
        clearInterval(interval);
      }
    };
  }, []);

  const loadAITriage = async () => {
    setIsLoading(true);
    setError(null);
    
    try {
      const triage = await mlApiClient.getAITriage();
      setAiTriage(triage);
      setNvidiaStatus('online');
    } catch (error: any) {
      console.error('Failed to load AI triage:', error);
      setError(error.message || 'Failed to load AI triage');
      setNvidiaStatus('offline');
      
      if (!aiTriage) {
        setAiTriage(null);
      }
    } finally {
      setIsLoading(false);
    }
  };

  const handleRunbook = async (action: string) => {
    setRunbookStatus(`Executing ${action}...`);
    try {
      const result = await mlApiClient.executeRunbook(action);
      setRunbookStatus(result.success ? `✓ ${result.message}` : `✗ ${result.message}`);
      setTimeout(() => setRunbookStatus(null), 5000);
    } catch (error: any) {
      setRunbookStatus(`✗ Failed: ${error.message}`);
      setTimeout(() => setRunbookStatus(null), 5000);
    }
  };

  const tabs = [
    { id: 'overview', label: 'Overview', icon: Activity, url: 'https://ops.korenet.cloud' },
    { id: 'incidents', label: 'Incidents', icon: AlertTriangle, url: 'https://ops.korenet.cloud/incidents' },
    { id: 'monitoring', label: 'Monitoring', icon: BarChart3, url: 'https://monitoring.korenet.cloud' },
    { id: 'slo', label: 'SLO/SLA', icon: TrendingUp, url: 'https://ops.korenet.cloud/slo' },
    { id: 'alerts', label: 'Alerts', icon: Zap, url: 'https://ops.korenet.cloud/alerts' },
    { id: 'logs', label: 'Logs', icon: Terminal, url: 'https://ops.korenet.cloud/logs' },
    { id: 'deployments', label: 'Deployments', icon: GitBranch, url: 'https://ops.korenet.cloud/deployments' },
    { id: 'ingress', label: 'Ingress', icon: Server, url: 'https://ops.korenet.cloud/ingress' },
    { id: 'databases', label: 'Databases', icon: Database, url: 'https://ops.korenet.cloud/databases' },
    { id: 'security', label: 'Security', icon: Shield, url: 'https://security.korenet.cloud' }
  ];

  const activeTabData = tabs.find(t => t.id === activeTab) || tabs[0];

  const orchestrationLinks = [
    { id: 'korehq', label: 'KoreHQ', url: '/dash/korehq' },
    { id: 'orchestration', label: 'Orchestration', url: '/dash/orchestration' },
    { id: 'korenow', label: 'KoreNow', url: '/dash/korenow' },
    { id: 'korepulse', label: 'KorePulse', url: '/dash/korepulse' },
    { id: 'sentinel', label: 'Sentinel', url: '/dash/sentinel' },
    { id: 'benjii', label: 'Benjii', url: '/dash/benjii' },
    { id: 'koreup', label: 'KoreUp', url: '/dash/koreup' },
    { id: 'onekore', label: 'OneKore', url: '/dash/onekore' }
  ];

  const runbooks = [
    { id: 'pod-restart', label: 'Pod Restart', action: 'kubectl rollout restart' },
    { id: 'scale-up', label: 'Scale Up', action: 'kubectl scale --replicas' },
    { id: 'cert-renewal', label: 'Cert Renewal', action: 'cert-manager renew' },
    { id: 'cache-clear', label: 'Clear Cache', action: 'redis-cli FLUSHALL' },
    { id: 'db-backup', label: 'DB Backup', action: 'pg_dump backup' },
    { id: 'log-rotate', label: 'Log Rotate', action: 'logrotate force' }
  ];

  return (
    <div className="ops-hub">
      <div className="ops-hub-header">
        <div className="header-content">
          <h1>⚙️ KoreOps Command Center</h1>
          <p>Military-Grade Operations with AI Triage & Automated Remediation</p>
          <div className="header-badges">
            <span className="badge sovereign">⚡ Sovereign</span>
            <span className="badge universal">🌐 Universal</span>
            <span className="badge symbolic">🧠 Symbolic AI</span>
            <span className={`badge nvidia ${nvidiaStatus}`}>
              <Cpu size={14} /> NVIDIA Foundry {nvidiaStatus === 'online' ? '✓' : '✗'}
            </span>
          </div>
        </div>
        <div className="header-actions">
          <button onClick={() => setShowInsights(!showInsights)} className="insights-toggle">
            <Brain size={16} /> AI Triage
          </button>
          <button onClick={loadAITriage} className="refresh-btn">
            <Zap size={16} /> Refresh AI
          </button>
        </div>
      </div>

      {error && (
        <div className="ai-triage-bar error">
          <div className="triage-item">
            <span className="triage-label">⚠️ AI Service Status:</span>
            <span className="triage-value error">{error}</span>
          </div>
        </div>
      )}

      {runbookStatus && (
        <div className="ai-triage-bar runbook-status">
          <div className="triage-item">
            <span className="triage-label">Runbook Status:</span>
            <span className="triage-value">{runbookStatus}</span>
          </div>
        </div>
      )}

      {aiTriage && (
        <div className="ai-triage-bar">
          <div className="triage-item">
            <span className="triage-label">Incident Prediction (1h):</span>
            <span className="triage-value">{aiTriage.incidentPrediction.next1h}</span>
            <span className="triage-confidence">{aiTriage.incidentPrediction.confidence}%</span>
          </div>
          <div className="triage-item">
            <span className="triage-label">Anomalies:</span>
            <span className="triage-value">{aiTriage.anomalyDetection.detected} detected</span>
            <span className="triage-confidence">{aiTriage.anomalyDetection.confidence}%</span>
          </div>
          <div className="triage-item">
            <span className="triage-label">Capacity:</span>
            <span className="triage-value">{aiTriage.capacityForecast.status}</span>
            <span className="triage-confidence">{aiTriage.capacityForecast.confidence}%</span>
          </div>
          <div className="triage-item">
            <span className="triage-label">Auto-Remediation:</span>
            <span className="triage-value">{aiTriage.autoRemediation.enabled ? 'Enabled' : 'Disabled'}</span>
            <span className="triage-confidence">{aiTriage.autoRemediation.actionsAvailable} actions</span>
          </div>
        </div>
      )}

      {isLoading && !aiTriage && (
        <div className="ai-triage-bar loading">
          <div className="triage-item">
            <span className="triage-label">Loading AI triage...</span>
          </div>
        </div>
      )}

      <div className="ops-hub-tabs">
        {tabs.map(tab => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              className={`ops-tab ${activeTab === tab.id ? 'active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              <Icon size={16} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      <div className="ops-content">
        <div className="ops-main">
          <DashboardHealthMonitor dashboardId={activeTab} url={activeTabData.url} />
          <iframe
            src={activeTabData.url}
            title={`${activeTabData.label} Dashboard`}
            className="ops-iframe"
            sandbox="allow-same-origin allow-scripts allow-forms allow-popups"
          />
        </div>

        {showInsights && (
          <InsightsPanel
            dashboardId={activeTab}
            dashboardLabel={`KoreOps - ${activeTabData.label}`}
            pageContext={`ops-${activeTab}`}
          />
        )}
      </div>

      <div className="ops-runbooks">
        <h3>📖 AI-Powered Runbooks</h3>
        <div className="runbook-links">
          {runbooks.map(runbook => (
            <button 
              key={runbook.id} 
              className="runbook-btn" 
              title={runbook.action}
              onClick={() => handleRunbook(runbook.id)}
            >
              {runbook.label}
            </button>
          ))}
        </div>
      </div>

      <div className="ops-orchestration">
        <h3>🔗 Orchestration Links</h3>
        <div className="orchestration-links">
          {orchestrationLinks.map(link => (
            <a key={link.id} href={link.url} className="orchestration-link">
              {link.label}
            </a>
          ))}
        </div>
      </div>

      <div className="ops-footer">
        <div className="footer-info">
          <span>🤖 AI Triage Enabled</span>
          <span>🔐 Military-Grade Security</span>
          <span>🌍 Global Orchestration</span>
          <span>⚡ Ultra Performance</span>
          <span>🎯 World Expert</span>
          <span>♾️ Omniversal Omega777</span>
        </div>
      </div>
    </div>
  );
};
