import React, { useState, useEffect, useCallback } from 'react';
import { useNavigate } from 'react-router-dom';
import { Activity, AlertTriangle, BarChart3, Database, GitBranch, Server, Shield, Terminal, TrendingUp, Zap, Brain, Cpu, Globe, CheckCircle, XCircle, RefreshCw, Layers, Network } from 'lucide-react';
import { DashboardHealthMonitor } from './DashboardHealthMonitor';
import { InsightsPanel } from './InsightsPanel';
import { mlApiClient, AITriage } from '../services/mlApiClient';
import { configService } from '../services/configService';
import { SovereignTierBadge } from './SovereignTierBadge';

interface OpsHubProps {
  user: {
    username: string;
    role: string;
    koreId?: string;
  };
}

interface ClusterRegion {
  name: string;
  label: string;
  pods: number;
  healthy: number;
  status: 'healthy' | 'degraded' | 'offline' | 'loading';
  latency: number;
}

interface RunbookEntry {
  id: string;
  label: string;
  action: string;
}

interface RunbookCategory {
  category: string;
  runbooks: RunbookEntry[];
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

export const OpsHub: React.FC<OpsHubProps> = () => {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('overview');
  const [showInsights, setShowInsights] = useState(false);
  const [aiTriage, setAiTriage] = useState<AITriage | null>(null);
  const [nvidiaStatus, setNvidiaStatus] = useState<'online' | 'offline'>('offline');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [runbookStatus, setRunbookStatus] = useState<Record<string, 'idle' | 'running' | 'success' | 'error'>>({});
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [clusters, setClusters] = useState<ClusterRegion[]>([
    { name: 'WE', label: 'West Europe', pods: 0, healthy: 0, status: 'loading', latency: 0 },
    { name: 'EUS', label: 'East US', pods: 0, healthy: 0, status: 'loading', latency: 0 },
    { name: 'AUS', label: 'Australia', pods: 0, healthy: 0, status: 'loading', latency: 0 },
  ]);

  const loadAITriage = useCallback(async () => {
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
    } finally {
      setIsLoading(false);
    }
  }, []);

  const loadClusters = useCallback(async () => {
    try {
      const token = localStorage.getItem('korenet_admin_token');
      const apiBase = API_BASE_URL;
      const res = await fetch(`${apiBase}/api/v1/admin/clusters`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setClusters(data);
      }
    } catch {
      // keep defaults
    }
  }, []);

  const refreshAll = useCallback(async () => {
    setIsRefreshing(true);
    await Promise.all([loadAITriage(), loadClusters()]);
    setIsRefreshing(false);
  }, [loadAITriage, loadClusters]);

  useEffect(() => {
    let interval: ReturnType<typeof setInterval> | null = null;
    const init = async () => {
      await refreshAll();
      const config = await configService.loadConfig();
      interval = setInterval(refreshAll, config.healthCheckInterval || 30000);
    };
    init();
    return () => { if (interval) clearInterval(interval); };
  }, [refreshAll]);

  const handleRunbook = async (runbook: RunbookEntry) => {
    setRunbookStatus(prev => ({ ...prev, [runbook.id]: 'running' }));
    setError(null);
    try {
      const result = await mlApiClient.executeRunbook(runbook.action);
      setRunbookStatus(prev => ({ ...prev, [runbook.id]: result.success ? 'success' : 'error' }));
      if (!result.success) setError(`${runbook.label}: ${result.message}`);
      setTimeout(() => setRunbookStatus(prev => ({ ...prev, [runbook.id]: 'idle' })), 4000);
    } catch (e: any) {
      setRunbookStatus(prev => ({ ...prev, [runbook.id]: 'error' }));
      setError(`Runbook '${runbook.label}' failed: ${e.message}`);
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

  const orchestrationLinks: { id: string; label: string; category: string }[] = [
    // Finance
    { id: 'treasury', label: 'Treasury', category: 'Finance' },
    { id: 'payments', label: 'Payments', category: 'Finance' },
    { id: 'settlement', label: 'Settlement', category: 'Finance' },
    { id: 'ledger', label: 'Ledger', category: 'Finance' },
    { id: 'bonds', label: 'Bonds', category: 'Finance' },
    { id: 'vaults', label: 'Vaults', category: 'Finance' },
    { id: 'escrow', label: 'Escrow', category: 'Finance' },
    { id: 'stripe', label: 'Stripe', category: 'Finance' },
    { id: 'wise', label: 'Wise', category: 'Finance' },
    { id: 'paylockx', label: 'PayLockX', category: 'Finance' },
    { id: 'korepayx', label: 'KorePayX', category: 'Finance' },
    { id: 'koreexchange', label: 'KoreExchange', category: 'Finance' },
    { id: 'korevalues', label: 'KoreValues', category: 'Finance' },
    { id: 'korecard', label: 'KoreCard', category: 'Finance' },
    { id: 'swift', label: 'SWIFT', category: 'Finance' },
    // Blockchain
    { id: 'crypto', label: 'Crypto', category: 'Blockchain' },
    { id: 'payblockx', label: 'PayBlockX', category: 'Blockchain' },
    { id: 'korechain', label: 'KoreChain', category: 'Blockchain' },
    { id: 'krpt', label: 'KRPT', category: 'Blockchain' },
    { id: 'koredex', label: 'KoreDEX', category: 'Blockchain' },
    // Security
    { id: 'security', label: 'Security', category: 'Security' },
    { id: 'keys', label: 'Keys', category: 'Security' },
    { id: 'verify', label: 'Verify', category: 'Security' },
    { id: 'lick', label: 'LICK', category: 'Security' },
    { id: 'certification', label: 'Certification', category: 'Security' },
    { id: 'm365-certification', label: 'M365 Certification', category: 'Security' },
    { id: 'sentinel', label: 'Sentinel', category: 'Security' },
    { id: 'koreid', label: 'KoreID', category: 'Security' },
    // Operations
    { id: 'orchestration', label: 'Orchestration', category: 'Operations' },
    { id: 'ops', label: 'OpsHub', category: 'Operations' },
    { id: 'monitoring', label: 'Monitoring', category: 'Operations' },
    { id: 'korehq', label: 'KoreHQ', category: 'Operations' },
    { id: 'korenow', label: 'KoreNow', category: 'Operations' },
    { id: 'korerouter', label: 'KoreRouter', category: 'Operations' },
    { id: 'koreoracle', label: 'KoreOracle', category: 'Operations' },
    { id: 'quest', label: 'Quest', category: 'Operations' },
    { id: 'config', label: 'Config', category: 'Operations' },
    { id: 'benjii', label: 'Benjii', category: 'Operations' },
    { id: 'koreup', label: 'KoreUp', category: 'Operations' },
    { id: 'korepulse', label: 'KorePulse', category: 'Operations' },
    { id: 'onekore', label: 'OneKore', category: 'Operations' },
    { id: 'approvals', label: 'Approvals', category: 'Operations' },
    // Data / Infra
    { id: 'remember', label: 'Remember', category: 'Data / Infra' },
    { id: 'globalmesh', label: 'GlobalMesh', category: 'Data / Infra' },
    { id: 'korenation', label: 'KoreNation', category: 'Data / Infra' },
    { id: 'docs', label: 'Docs', category: 'Data / Infra' },
    { id: 'charts', label: 'Charts', category: 'Data / Infra' },
    { id: 'rrr', label: 'RRR', category: 'Data / Infra' },
    { id: 'saharasands', label: 'SaharaSands', category: 'Data / Infra' },
  ];

  const runbookCategories: RunbookCategory[] = [
    {
      category: 'Kubernetes',
      runbooks: [
        { id: 'pod-restart', label: 'Pod Restart', action: 'kubectl rollout restart' },
        { id: 'scale-up', label: 'Scale Up', action: 'kubectl scale --replicas=+1' },
        { id: 'scale-down', label: 'Scale Down', action: 'kubectl scale --replicas=-1' },
        { id: 'rollback', label: 'Rollback Deploy', action: 'kubectl rollout undo' },
        { id: 'drain-node', label: 'Drain Node', action: 'kubectl drain --ignore-daemonsets' },
        { id: 'exec-shell', label: 'Exec Shell', action: 'kubectl exec -it' },
      ],
    },
    {
      category: 'Database',
      runbooks: [
        { id: 'db-backup', label: 'DB Backup', action: 'pg_dump backup' },
        { id: 'db-restore', label: 'DB Restore', action: 'pg_restore' },
        { id: 'db-vacuum', label: 'DB Vacuum', action: 'VACUUM ANALYZE' },
        { id: 'connection-pool-reset', label: 'Pool Reset', action: 'pgbouncer reload' },
      ],
    },
    {
      category: 'Security',
      runbooks: [
        { id: 'cert-renewal', label: 'Cert Renewal', action: 'cert-manager renew' },
        { id: 'secret-rotation', label: 'Secret Rotation', action: 'vault secret rotate' },
        { id: 'access-audit', label: 'Access Audit', action: 'audit access logs' },
        { id: 'incident-lockdown', label: 'Incident Lockdown', action: 'isolate-namespace' },
      ],
    },
    {
      category: 'Cache',
      runbooks: [
        { id: 'cache-clear', label: 'Clear Cache', action: 'redis-cli FLUSHALL' },
        { id: 'cache-warm', label: 'Warm Cache', action: 'cache-prewarm' },
        { id: 'cache-stats', label: 'Cache Stats', action: 'redis-cli INFO' },
      ],
    },
    {
      category: 'Network',
      runbooks: [
        { id: 'ingress-reload', label: 'Ingress Reload', action: 'nginx -s reload' },
        { id: 'dns-flush', label: 'DNS Flush', action: 'dns cache flush' },
        { id: 'lb-failover', label: 'LB Failover', action: 'lb failover trigger' },
      ],
    },
    {
      category: 'Deployment',
      runbooks: [
        { id: 'canary-deploy', label: 'Canary Deploy', action: 'deploy canary 10%' },
        { id: 'blue-green-switch', label: 'Blue/Green', action: 'switch active slot' },
        { id: 'log-rotate', label: 'Log Rotate', action: 'logrotate force' },
      ],
    },
  ];

  const groupedOrch = orchestrationLinks.reduce((acc, link) => {
    if (!acc[link.category]) acc[link.category] = [];
    acc[link.category].push(link);
    return acc;
  }, {} as Record<string, typeof orchestrationLinks>);

  const clusterStatusIcon = (status: ClusterRegion['status']) => {
    if (status === 'healthy') return <CheckCircle size={14} className="cluster-icon-healthy" />;
    if (status === 'degraded') return <AlertTriangle size={14} className="cluster-icon-degraded" />;
    return <XCircle size={14} className="cluster-icon-offline" />;
  };

  const rbLabel = (id: string) => {
    const s = runbookStatus[id];
    if (s === 'running') return '⟳ ';
    if (s === 'success') return '✓ ';
    if (s === 'error') return '✗ ';
    return '';
  };

  return (
    <div className="ops-hub">
      {/* ── Header ─────────────────────────────────────────────── */}
      <div className="ops-hub-header">
        <div className="header-content">
          <h1>⚙️ KoreOps Command Center</h1>
          <p>Military-Grade Operations with AI Triage &amp; Automated Remediation</p>
          <div className="header-badges">
            <span className="badge sovereign">⚡ Sovereign</span>
            <span className="badge universal">🌐 Universal</span>
            <span className="badge symbolic">🧠 Symbolic AI</span>
            <span className={`badge nvidia ${nvidiaStatus}`}>
              <Cpu size={14} /> NVIDIA Foundry Toolkit {nvidiaStatus === 'online' ? '✓' : '✗'}
            </span>
          </div>
        </div>
        <div className="header-actions">
          <button onClick={() => setShowInsights(!showInsights)} className="insights-toggle">
            <Brain size={16} /> AI Triage
          </button>
          <button onClick={refreshAll} disabled={isRefreshing} className="refresh-btn">
            <RefreshCw size={16} className={isRefreshing ? 'spin' : ''} />
            {isRefreshing ? 'Refreshing…' : 'Refresh All'}
          </button>
        </div>
      </div>

      {/* ── Cluster Health Row ─────────────────────────────────── */}
      <div className="cluster-health-row">
        {clusters.map(c => (
          <div key={c.name} className={`cluster-card cluster-${c.status}`}>
            <div className="cluster-header">
              {clusterStatusIcon(c.status)}
              <span className="cluster-label">{c.label}</span>
              <Globe size={12} />
            </div>
            <div className="cluster-metrics">
              <span>{c.healthy}/{c.pods} pods</span>
              {c.latency > 0 && <span>{c.latency}ms</span>}
            </div>
          </div>
        ))}
      </div>

      {/* ── AI Triage Bar ──────────────────────────────────────── */}
      {error && (
        <div className="ai-triage-bar error">
          <span className="triage-label">⚠️ Error:</span>
          <span className="triage-value">{error}</span>
        </div>
      )}

      {aiTriage && (
        <div className="ai-triage-bar">
          <div className="triage-item">
            <span className="triage-label">Incident (1h):</span>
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
            <span className="triage-value">
              {aiTriage.autoRemediation.enabled ? 'Enabled' : 'Disabled'}
            </span>
            <span className="triage-confidence">
              {aiTriage.autoRemediation.actionsAvailable} actions
            </span>
          </div>
        </div>
      )}

      {isLoading && !aiTriage && (
        <div className="ai-triage-bar loading">
          <span className="triage-label">Loading AI triage…</span>
        </div>
      )}

      {/* ── Tabs ───────────────────────────────────────────────── */}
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

      {/* ── Main Content ───────────────────────────────────────── */}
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

      {/* ── Runbooks ───────────────────────────────────────────── */}
      <div className="ops-runbooks">
        <h3><Terminal size={16} /> AI-Powered Runbooks</h3>
        <div className="runbook-categories">
          {runbookCategories.map(cat => (
            <div key={cat.category} className="runbook-category">
              <h4 className="runbook-category-title">{cat.category}</h4>
              <div className="runbook-links">
                {cat.runbooks.map(rb => (
                  <button
                    key={rb.id}
                    className={`runbook-btn rb-${runbookStatus[rb.id] || 'idle'}`}
                    title={rb.action}
                    disabled={runbookStatus[rb.id] === 'running'}
                    onClick={() => handleRunbook(rb)}
                  >
                    {rbLabel(rb.id)}{rb.label}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* ── Orchestration (44 modules) ─────────────────────────── */}
      <div className="ops-orchestration">
        <h3><Network size={16} /> Global Orchestration ({orchestrationLinks.length} Modules)</h3>
        <div className="orchestration-categories">
          {Object.entries(groupedOrch).map(([cat, links]) => (
            <div key={cat} className="orch-category">
              <h4 className="orch-category-title"><Layers size={13} /> {cat}</h4>
              <div className="orchestration-links">
                {links.map(link => (
                  <button
                    key={link.id}
                    className="orchestration-link"
                    onClick={() => navigate(`/dash/${link.id}`)}
                  >
                    {link.label}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {/* ── Footer ─────────────────────────────────────────────── */}
      <div className="ops-footer">
        <div className="footer-info">
          <span>🤖 AI Triage Active</span>
          <span>🔐 Military-Grade Security</span>
          <span>🌍 Global Orchestration</span>
          <span>⚡ Ultra Performance</span>
          <span>🎯 World Expert</span>
          <SovereignTierBadge />
        </div>
      </div>
    </div>
  );
};
