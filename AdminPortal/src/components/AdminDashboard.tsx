import React, { useState, useEffect, useCallback, useRef } from 'react';
import { Users, Shield, Activity, AlertTriangle, TrendingUp, Database, Server, Globe, Zap, CheckCircle, XCircle, RefreshCw, Brain, Cpu, BarChart3, Lock, Layers, Network, Heart, ArrowUpDown } from 'lucide-react';
import { Link, useNavigate } from 'react-router-dom';
import { configService } from '../services/configService';
import { dashboards } from '../dashboards';
import { SovereignTierBadge } from './SovereignTierBadge';
import { GridDetailDialog, type GridDetail } from './GridDetailDialog';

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
  totalTransactions: number;
  activeVaults: number;
  pendingApprovals: number;
  orchestrationNodes: number;
}

interface ClusterRegion {
  name: string;
  label: string;
  pods: number;
  healthy: number;
  status: 'healthy' | 'degraded' | 'offline' | 'loading';
  latency: number;
  lastCheck: Date;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

interface ActivityEntry {
  id: number;
  action: string;
  user: string;
  module: string;
  timestamp: Date;
  severity: 'info' | 'warning' | 'error' | 'success';
}

interface OrchestratorStatus {
  id: string;
  label: string;
  status: 'online' | 'degraded' | 'offline' | 'loading';
  path: string;
}

interface AgentFleetEntry {
  appId: string;
  name: string;
  title: string;
  slug: string;
  teamsEnabled: boolean;
  copilotEnabled: boolean;
  graphApiConfigured: boolean;
  serviceBusConfigured: boolean;
  eventHubEnabled: boolean;
  dashboardLinked: boolean;
  topologyLinked: boolean;
  webhookConfigured: boolean;
  commandCount: number;
  environment: string;
  controlPlanes: string[];
}

interface AgentFleetSnapshot {
  environment: string;
  totalAgents: number;
  teamsEnabled: number;
  copilotEnabled: number;
  graphApiConfigured: boolean;
  serviceBusConfigured: boolean;
  eventHubEnabled: boolean;
  dashboardLinked: number;
  fleet: AgentFleetEntry[];
}

const CATEGORY_ICONS: Record<string, React.ReactNode> = {
  'Finance': <ArrowUpDown size={14} />,
  'Blockchain': <Layers size={14} />,
  'Security & Compliance': <Lock size={14} />,
  'Operations': <Server size={14} />,
  'Data & Infrastructure': <Network size={14} />,
};

export const AdminDashboard: React.FC<AdminDashboardProps> = ({ user, onUserAction }) => {
  const navigate = useNavigate();
  const [detail, setDetail] = useState<GridDetail | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const [metrics, setMetrics] = useState<SystemMetrics>({
    totalUsers: 0,
    activeUsers: 0,
    securityAlerts: 0,
    systemHealth: 0,
    dataIntegrity: 0,
    complianceScore: 0,
    totalTransactions: 0,
    activeVaults: 0,
    pendingApprovals: 0,
    orchestrationNodes: 0,
  });

  const [clusters, setClusters] = useState<ClusterRegion[]>([
    { name: 'WE', label: 'West Europe', pods: 0, healthy: 0, status: 'loading', latency: 0, lastCheck: new Date() },
    { name: 'EUS', label: 'East US', pods: 0, healthy: 0, status: 'loading', latency: 0, lastCheck: new Date() },
    { name: 'AUS', label: 'Australia', pods: 0, healthy: 0, status: 'loading', latency: 0, lastCheck: new Date() },
  ]);

  const [activities, setActivities] = useState<ActivityEntry[]>([]);
  const [orchStatus, setOrchStatus] = useState<OrchestratorStatus[]>([]);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [lastRefresh, setLastRefresh] = useState<Date>(new Date());
  const [signalRConnected, setSignalRConnected] = useState(false);
  const [fleetSnapshot, setFleetSnapshot] = useState<AgentFleetSnapshot | null>(null);

  const loadMetrics = useCallback(async () => {
    const apiBase = API_BASE_URL;
    const token = localStorage.getItem('korenet_admin_token');
    try {
      const res = await fetch(`${apiBase}/api/v1/admin/metrics`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setMetrics({
          totalUsers: data.totalUsers ?? 0,
          activeUsers: data.activeUsers ?? 0,
          securityAlerts: data.securityAlerts ?? 0,
          systemHealth: data.systemHealth ?? 0,
          dataIntegrity: data.dataIntegrity ?? 0,
          complianceScore: data.complianceScore ?? 0,
          totalTransactions: data.totalTransactions ?? 0,
          activeVaults: data.activeVaults ?? 0,
          pendingApprovals: data.pendingApprovals ?? 0,
          orchestrationNodes: data.orchestrationNodes ?? 0,
        });
      }
    } catch {
      // API unavailable — metrics stay at last known values
    }
  }, []);

  const loadClusters = useCallback(async () => {
    const apiBase = API_BASE_URL;
    const token = localStorage.getItem('korenet_admin_token');
    try {
      const res = await fetch(`${apiBase}/api/v1/admin/clusters`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data: ClusterRegion[] = await res.json();
        setClusters(data.map(c => ({ ...c, lastCheck: new Date(c.lastCheck) })));
      }
    } catch {
      // Keep current cluster data
    }
  }, []);

  const loadActivities = useCallback(async () => {
    const apiBase = API_BASE_URL;
    const token = localStorage.getItem('korenet_admin_token');
    try {
      const res = await fetch(`${apiBase}/api/v1/admin/activity?limit=20`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const data = await res.json();
        setActivities(data.map((a: ActivityEntry) => ({ ...a, timestamp: new Date(a.timestamp) })));
      }
    } catch {
      // Keep current activity list
    }
  }, []);

  const loadOrchestrationStatus = useCallback(async () => {
    const apiBase = API_BASE_URL;
    const token = localStorage.getItem('korenet_admin_token');
    try {
      const res = await fetch(`${apiBase}/api/v1/admin/orchestration/status`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (res.ok) {
        const statusMap: Record<string, string> = await res.json();
        setOrchStatus(
          dashboards.map(d => ({
            id: d.id,
            label: d.label,
            status: (statusMap[d.id] as OrchestratorStatus['status']) || 'loading',
            path: d.path,
          }))
        );
      } else {
        setOrchStatus(dashboards.map(d => ({ id: d.id, label: d.label, status: 'loading', path: d.path })));
      }
    } catch {
      setOrchStatus(dashboards.map(d => ({ id: d.id, label: d.label, status: 'loading', path: d.path })));
    }
  }, []);

  const loadFleetTopology = useCallback(async () => {
    const apiBase = API_BASE_URL;
    const token = localStorage.getItem('korenet_admin_token');
    try {
      const res = await fetch(`${apiBase}/api/dashboard/agent-fleet`, {
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      });
      if (!res.ok) return;

      const data = await res.json();
      const fleet = (data.fleet ?? data.Fleet ?? []).map((entry: Record<string, unknown>) => ({
        appId: String(entry.appId ?? entry.AppId ?? ''),
        name: String(entry.name ?? entry.Name ?? ''),
        title: String(entry.title ?? entry.Title ?? ''),
        slug: String(entry.slug ?? entry.Slug ?? ''),
        teamsEnabled: Boolean(entry.teamsEnabled ?? entry.TeamsEnabled),
        copilotEnabled: Boolean(entry.copilotEnabled ?? entry.CopilotEnabled),
        graphApiConfigured: Boolean(entry.graphApiConfigured ?? entry.GraphApiConfigured),
        serviceBusConfigured: Boolean(entry.serviceBusConfigured ?? entry.ServiceBusConfigured),
        eventHubEnabled: Boolean(entry.eventHubEnabled ?? entry.EventHubEnabled),
        dashboardLinked: Boolean(entry.dashboardLinked ?? entry.DashboardLinked),
        topologyLinked: Boolean(entry.topologyLinked ?? entry.TopologyLinked),
        webhookConfigured: Boolean(entry.webhookConfigured ?? entry.WebhookConfigured),
        commandCount: Number(entry.commandCount ?? entry.CommandCount ?? 0),
        environment: String(entry.environment ?? entry.Environment ?? 'Production'),
        controlPlanes: Array.isArray(entry.controlPlanes ?? entry.ControlPlanes)
          ? ((entry.controlPlanes ?? entry.ControlPlanes) as string[])
          : [],
      }));

      setFleetSnapshot({
        environment: String(data.environment ?? data.Environment ?? 'Production'),
        totalAgents: Number(data.totalAgents ?? data.TotalAgents ?? fleet.length),
        teamsEnabled: Number(data.teamsEnabled ?? data.TeamsEnabled ?? fleet.filter((entry: AgentFleetEntry) => entry.teamsEnabled).length),
        copilotEnabled: Number(data.copilotEnabled ?? data.CopilotEnabled ?? fleet.filter((entry: AgentFleetEntry) => entry.copilotEnabled).length),
        graphApiConfigured: Boolean(data.graphApiConfigured ?? data.GraphApiConfigured),
        serviceBusConfigured: Boolean(data.serviceBusConfigured ?? data.ServiceBusConfigured),
        eventHubEnabled: Boolean(data.eventHubEnabled ?? data.EventHubEnabled),
        dashboardLinked: Number(data.dashboardLinked ?? data.DashboardLinked ?? fleet.filter((entry: AgentFleetEntry) => entry.dashboardLinked).length),
        fleet,
      });
    } catch {
      // Keep current fleet snapshot if the endpoint is unavailable.
    }
  }, []);

  const refreshAll = useCallback(async () => {
    setIsRefreshing(true);
    await Promise.all([loadMetrics(), loadClusters(), loadActivities(), loadOrchestrationStatus(), loadFleetTopology()]);
    setLastRefresh(new Date());
    setIsRefreshing(false);
  }, [loadMetrics, loadClusters, loadActivities, loadOrchestrationStatus, loadFleetTopology]);

  useEffect(() => {
    onUserAction('Viewing admin dashboard');
    refreshAll();

    const setupSignalR = async () => {
      try {
        const config = await configService.loadConfig();
        if (config.enableRealTimeUpdates) {
          intervalRef.current = setInterval(refreshAll, config.healthCheckInterval || 30000);
          setSignalRConnected(true);
        }
      } catch {
        // Fall back to no real-time updates
      }
    };
    setupSignalR();

    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, []);

  const handleQuickAction = (action: string) => {
    onUserAction(`Quick action: ${action}`);
  };


  const orchStatusIcon = (status: OrchestratorStatus['status']) => {
    if (status === 'online') return <CheckCircle size={12} className="orch-online" />;
    if (status === 'degraded') return <AlertTriangle size={12} className="orch-degraded" />;
    if (status === 'offline') return <XCircle size={12} className="orch-offline" />;
    return <Activity size={12} className="orch-loading" />;
  };

  const groupedOrch = Object.entries(
    orchStatus.reduce((acc, s) => {
      const dash = dashboards.find(d => d.id === s.id);
      const cat = dash?.category || 'Other';
      if (!acc[cat]) acc[cat] = [];
      acc[cat].push(s);
      return acc;
    }, {} as Record<string, OrchestratorStatus[]>)
  );

  const onlineCount = orchStatus.filter(s => s.status === 'online').length;
  const totalCount = orchStatus.length;
  const fleetEntries = (fleetSnapshot?.fleet ?? []).slice(0, 8);
  const enabledControlPlanes = fleetSnapshot?.fleet.reduce((planes, entry) => {
    entry.controlPlanes.forEach(controlPlane => planes.add(controlPlane));
    return planes;
  }, new Set<string>()) ?? new Set<string>();

  return (
    <div className="admin-dashboard">
      <div className="dashboard-header">
        <div className="header-left">
          <h1>🛡️ Admin Dashboard</h1>
          <p>Welcome back, <strong>{user.username}</strong> — {user.role}</p>
          <div className="header-identity">
            {user.koreId && <span className="kore-id-badge">🔑 {user.koreId}</span>}
            {user.vipAddress && <span className="vip-badge">⚡ {user.vipAddress}</span>}
          </div>
        </div>
        <div className="header-right">
          <div className="connection-status">
            <span className={`status-dot ${signalRConnected ? 'connected' : 'disconnected'}`} />
            <span>{signalRConnected ? 'Live' : 'Polling'}</span>
          </div>
          <div className="orch-summary-badge">
            <Layers size={14} />
            {onlineCount}/{totalCount} modules online
          </div>
          <button className={`refresh-btn ${isRefreshing ? 'spinning' : ''}`} onClick={refreshAll} disabled={isRefreshing}>
            <RefreshCw size={16} /> Refresh
          </button>
          <span className="last-refresh">Updated {lastRefresh.toLocaleTimeString()}</span>
        </div>
      </div>

      {/* Cluster Health */}
      <div className="cluster-health-row">
        {clusters.map(cluster => (
          <div key={cluster.name} className={`cluster-card cluster-${cluster.status} grid-detail-card`}>
            <div className="cluster-header">
              <Globe size={16} />
              <button type="button" className="grid-detail-trigger cluster-label" onClick={() => setDetail({
                title: cluster.label,
                fields: [['Cluster', cluster.name], ['Status', cluster.status], ['Healthy pods', `${cluster.healthy}/${cluster.pods}`],
                  ['Latency', `${cluster.latency} ms`], ['Last check', cluster.lastCheck.toLocaleString()]]
              })}>{cluster.label}</button>
              <span className="cluster-tag">{cluster.name}</span>
              <span className={`cluster-status-badge cluster-badge-${cluster.status}`}>
                {cluster.status}
              </span>
            </div>
            <div className="cluster-stats">
              <span><Server size={12} /> {cluster.healthy}/{cluster.pods} pods</span>
              <span><Zap size={12} /> {cluster.latency}ms</span>
            </div>
          </div>
        ))}
      </div>

      {/* Metrics Grid */}
      <div className="metrics-overview">
        <Link className="metric-card metric-card-link" to="/users">
          <div className="metric-icon"><Users className="icon" /></div>
          <div className="metric-content">
            <h3>Total Users</h3>
            <div className="metric-value">{metrics.totalUsers.toLocaleString()}</div>
            <span className="metric-subtitle">{metrics.activeUsers.toLocaleString()} active</span>
          </div>
        </Link>
        <Link className="metric-card metric-card-link" to="/dash/sentinel">
          <div className="metric-icon"><Shield className="icon" /></div>
          <div className="metric-content">
            <h3>Security Alerts</h3>
            <div className={`metric-value ${metrics.securityAlerts > 5 ? 'metric-danger' : ''}`}>{metrics.securityAlerts}</div>
            <span className="metric-subtitle">Active alerts</span>
          </div>
        </Link>
        <Link className="metric-card metric-card-link" to="/monitoring">
          <div className="metric-icon"><Activity className="icon" /></div>
          <div className="metric-content">
            <h3>System Health</h3>
            <div className="metric-value">{metrics.systemHealth}%</div>
            <span className="metric-subtitle">Operational</span>
          </div>
        </Link>
        <Link className="metric-card metric-card-link" to="/dash/ledger">
          <div className="metric-icon"><Database className="icon" /></div>
          <div className="metric-content">
            <h3>Data Integrity</h3>
            <div className="metric-value">{metrics.dataIntegrity}%</div>
            <span className="metric-subtitle">Verified</span>
          </div>
        </Link>
        <Link className="metric-card metric-card-link" to="/dash/security">
          <div className="metric-icon"><TrendingUp className="icon" /></div>
          <div className="metric-content">
            <h3>Compliance</h3>
            <div className="metric-value">{metrics.complianceScore}%</div>
            <span className="metric-subtitle">Score</span>
          </div>
        </Link>
        <Link className="metric-card metric-card-link" to="/dash/payments">
          <div className="metric-icon"><BarChart3 className="icon" /></div>
          <div className="metric-content">
            <h3>Transactions</h3>
            <div className="metric-value">{metrics.totalTransactions.toLocaleString()}</div>
            <span className="metric-subtitle">Total processed</span>
          </div>
        </Link>
        <Link className="metric-card metric-card-link" to="/dash/vaults">
          <div className="metric-icon"><Lock className="icon" /></div>
          <div className="metric-content">
            <h3>Active Vaults</h3>
            <div className="metric-value">{metrics.activeVaults}</div>
            <span className="metric-subtitle">Secured</span>
          </div>
        </Link>
        <Link className="metric-card metric-card-link" to="/dash/approvals">
          <div className="metric-icon"><CheckCircle className="icon" /></div>
          <div className="metric-content">
            <h3>Pending Approvals</h3>
            <div className={`metric-value ${metrics.pendingApprovals > 10 ? 'metric-warning' : ''}`}>{metrics.pendingApprovals}</div>
            <span className="metric-subtitle">Awaiting action</span>
          </div>
        </Link>
        <a className="metric-card metric-card-link" href="#agent-fleet">
          <div className="metric-icon"><Layers className="icon" /></div>
          <div className="metric-content">
            <h3>Agent Fleet</h3>
            <div className="metric-value">{fleetSnapshot?.totalAgents ?? 0}</div>
            <span className="metric-subtitle">{fleetSnapshot?.copilotEnabled ?? 0} Copilot · {fleetSnapshot?.teamsEnabled ?? 0} Teams</span>
          </div>
        </a>
      </div>

      {/* Main Content Row */}
      <div className="dashboard-content">
        {/* Quick Actions */}
        <div className="content-section">
          <h3>🚀 Quick Actions</h3>
          <div className="quick-actions">
            <button className="action-button" onClick={() => handleQuickAction('Create User')}><Users size={20} />Create User</button>
            <button className="action-button" onClick={() => handleQuickAction('Security Scan')}><Shield size={20} />Security Scan</button>
            <button className="action-button" onClick={() => handleQuickAction('System Report')}><TrendingUp size={20} />Generate Report</button>
            <button className="action-button" onClick={() => handleQuickAction('Audit Logs')}><Database size={20} />Audit Logs</button>
            <button className="action-button" onClick={() => navigate('/dash/ops')}><Server size={20} />KoreOps</button>
            <button className="action-button" onClick={() => navigate('/dash/sentinel')}><Shield size={20} />Sentinel</button>
            <button className="action-button" onClick={() => navigate('/dash/orchestration')}><Layers size={20} />Orchestration</button>
            <button className="action-button" onClick={() => navigate('/dash/monitoring')}><Activity size={20} />Monitoring</button>
          </div>
        </div>

        {/* Recent Activity */}
        <div className="content-section">
          <h3>📊 Recent Activity</h3>
          <div className="activity-list">
            {activities.length === 0 ? (
              <div className="activity-empty">No recent activity</div>
            ) : (
              activities.slice(0, 10).map(activity => (
                <div key={activity.id} className={`activity-item severity-${activity.severity}`}>
                  <div className="activity-info">
                    <h4>{activity.action}</h4>
                    <p>by {activity.user} · {activity.module}</p>
                  </div>
                  <div className="activity-timestamp">{activity.timestamp.toLocaleTimeString()}</div>
                </div>
              ))
            )}
          </div>
        </div>

        {/* System Alerts */}
        <div className="content-section">
          <h3>⚠️ System Alerts</h3>
          <div className="alerts-list">
            {metrics.securityAlerts > 0 && (
              <div className="alert-item warning">
                <AlertTriangle className="alert-icon" />
                <div className="alert-content">
                  <h4>{metrics.securityAlerts} Security Alert{metrics.securityAlerts !== 1 ? 's' : ''}</h4>
                  <p>Review pending security events in Sentinel</p>
                </div>
                <button className="alert-action-btn" onClick={() => navigate('/dash/sentinel')}>View →</button>
              </div>
            )}
            {metrics.pendingApprovals > 0 && (
              <div className="alert-item info">
                <CheckCircle className="alert-icon" />
                <div className="alert-content">
                  <h4>{metrics.pendingApprovals} Pending Approval{metrics.pendingApprovals !== 1 ? 's' : ''}</h4>
                  <p>Transactions awaiting authorisation</p>
                </div>
                <button className="alert-action-btn" onClick={() => navigate('/dash/approvals')}>Review →</button>
              </div>
            )}
            {metrics.systemHealth < 95 && (
              <div className="alert-item warning">
                <Activity className="alert-icon" />
                <div className="alert-content">
                  <h4>System Health Degraded</h4>
                  <p>Current health: {metrics.systemHealth}% — check KoreOps</p>
                </div>
                <button className="alert-action-btn" onClick={() => navigate('/dash/ops')}>Investigate →</button>
              </div>
            )}
            {metrics.securityAlerts === 0 && metrics.pendingApprovals === 0 && metrics.systemHealth >= 95 && (
              <div className="alert-item success">
                <CheckCircle className="alert-icon" />
                <div className="alert-content">
                  <h4>All Systems Nominal</h4>
                  <p>No active alerts — platform operating at full capacity</p>
                </div>
              </div>
            )}
          </div>
        </div>

        <div className="content-section fleet-section">
          <h3>🧭 Fleet Control Plane</h3>
          <div className="fleet-summary">
            <div className="fleet-summary-card">
              <span className="fleet-summary-label">Environment</span>
              <strong>{fleetSnapshot?.environment ?? 'Unknown'}</strong>
            </div>
            <div className="fleet-summary-card">
              <span className="fleet-summary-label">Graph API</span>
              <strong>{fleetSnapshot?.graphApiConfigured ? 'Configured' : 'Pending'}</strong>
            </div>
            <div className="fleet-summary-card">
              <span className="fleet-summary-label">Service Bus</span>
              <strong>{fleetSnapshot?.serviceBusConfigured ? 'Connected' : 'Pending'}</strong>
            </div>
            <div className="fleet-summary-card">
              <span className="fleet-summary-label">Event Hub</span>
              <strong>{fleetSnapshot?.eventHubEnabled ? 'Enabled' : 'Disabled'}</strong>
            </div>
          </div>

          <div className="fleet-control-planes">
            {[...enabledControlPlanes].sort((left, right) => left.localeCompare(right)).map(controlPlane => (
              <span key={controlPlane} className="fleet-chip">{controlPlane}</span>
            ))}
          </div>

          <div className="fleet-agent-list" id="agent-fleet" tabIndex={-1}>
            {fleetEntries.length === 0 ? (
              <div className="fleet-empty">Fleet topology is not reporting yet.</div>
            ) : (
              fleetEntries.map(entry => (
                <div key={entry.appId || entry.slug} className="fleet-agent-row grid-detail-card">
                  <div className="fleet-agent-meta">
                    <button type="button" className="grid-detail-trigger" onClick={() => setDetail({
                      title: entry.name,
                      fields: [['Role', entry.title], ['Environment', entry.environment], ['Commands', entry.commandCount],
                        ['Topology', entry.topologyLinked ? 'Linked' : 'Pending'],
                        ['Dashboard', entry.dashboardLinked ? 'Linked' : 'Pending'],
                        ['Control planes', entry.controlPlanes.join(', ') || 'Unavailable']]
                    })}>{entry.name}</button>
                    <span>{entry.title}</span>
                  </div>
                  <div className="fleet-agent-state">
                    <span>{entry.commandCount} commands</span>
                    <span>{entry.topologyLinked ? 'Topology linked' : 'Topology pending'}</span>
                    <span>{entry.dashboardLinked ? 'Dashboard linked' : 'Dashboard pending'}</span>
                  </div>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* Orchestration Grid */}
      <div className="orchestration-overview">
        <div className="orch-overview-header">
          <h3><Layers size={18} /> Orchestration Grid — All Modules</h3>
          <div className="orch-legend">
            <span className="legend-item online"><CheckCircle size={12} />Online</span>
            <span className="legend-item degraded"><AlertTriangle size={12} />Degraded</span>
            <span className="legend-item offline"><XCircle size={12} />Offline</span>
          </div>
        </div>
        <div className="orch-categories">
          {groupedOrch.map(([category, items]) => (
            <div key={category} className="orch-category-group">
              <div className="orch-category-label">
                {CATEGORY_ICONS[category]} {category}
              </div>
              <div className="orch-module-grid">
                {items.map(item => (
                  <button
                    key={item.id}
                    className={`orch-module-tile status-${item.status}`}
                    onClick={() => navigate(item.path)}
                    title={`${item.label} — ${item.status}`}
                  >
                    {orchStatusIcon(item.status)}
                    <span>{item.label}</span>
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>

      {detail && <GridDetailDialog detail={detail} onClose={() => setDetail(null)} />}

      {/* Footer */}
      <div className="dashboard-footer">
        <span><Brain size={14} /> AI Orchestration Active</span>
        <span><Cpu size={14} /> NVIDIA Foundry Toolkit</span>
        <span><Globe size={14} /> 3-Region Cluster</span>
        <span><Heart size={14} /> {metrics.systemHealth}% Health</span>
        <SovereignTierBadge />
      </div>
    </div>
  );
};
