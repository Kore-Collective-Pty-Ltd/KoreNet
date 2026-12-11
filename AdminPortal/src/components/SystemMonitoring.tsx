import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Activity, Server, Database, Wifi, AlertTriangle, CheckCircle, Clock, Brain, Cpu, RefreshCw, Route as RouteIcon, Zap, Shield } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { InsightsPanel } from './InsightsPanel';
import { GridDetailDialog, type GridDetail } from './GridDetailDialog';
import { mlApiClient, MLPredictions } from '../services/mlApiClient';
import { configService } from '../services/configService';

interface User {
  id: string;
  username: string;
  email: string;
  role: string;
  permissions: string[];
  koreId?: string;
  vipAddress?: string;
}

interface SystemMonitoringProps {
  user: User;
  onUserAction: (action: string) => void;
}

interface ServiceStatus {
  name: string;
  status: 'healthy' | 'warning' | 'critical' | 'offline';
  uptime: string;
  responseTime: number;
  lastCheck: Date;
}

interface SystemMetrics {
  cpuUsage: number;
  memoryUsage: number;
  diskUsage: number;
  networkThroughput: number;
  activeConnections: number;
  requestsPerSecond: number;
}

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

export const SystemMonitoring: React.FC<SystemMonitoringProps> = ({
  user,
  onUserAction
}) => {
  const navigate = useNavigate();
  const [detail, setDetail] = useState<GridDetail | null>(null);
  const [services, setServices] = useState<ServiceStatus[]>([]);
  const [showInsights, setShowInsights] = useState(false);
  const [mlPredictions, setMlPredictions] = useState<MLPredictions | null>(null);
  const [nvidiaStatus, setNvidiaStatus] = useState<'online' | 'offline'>('offline');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedTimeRange, setSelectedTimeRange] = useState('1h');
  const [metrics, setMetrics] = useState<SystemMetrics>({
    cpuUsage: 0,
    memoryUsage: 0,
    diskUsage: 0,
    networkThroughput: 0,
    activeConnections: 0,
    requestsPerSecond: 0
  });
  const mlIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const orchestrationLinks = [
    { id: 'ops', label: 'Ops Hub', url: '/ops' },
    { id: 'payments', label: 'Payments Hub', url: '/payments' },
    { id: 'treasury', label: 'Treasury Hub', url: '/treasury' },
    { id: 'settlement', label: 'Settlement', url: '/dash/settlement' },
    { id: 'ledger', label: 'Ledger', url: '/dash/ledger' },
    { id: 'vaults', label: 'Vaults', url: '/dash/vaults' }
  ];

  const loadMLData = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const token = localStorage.getItem('korenet_admin_token') || user.id;
      const dashboardResponse = await fetch(`${API_BASE_URL}/api/dashboard/system-health`, {
        headers: token ? { Authorization: `Bearer ${token}` } : undefined,
      });

      if (!dashboardResponse.ok) {
        throw new Error(`System health endpoint returned ${dashboardResponse.status}`);
      }

      const dashboardData = await dashboardResponse.json();
      const liveServices = extractServices(dashboardData);
      const liveMetrics = extractMetrics(dashboardData);

      setServices(liveServices);
      setMetrics(liveMetrics);

      const [predictions, triage] = await Promise.all([
        mlApiClient.getMLPredictions(),
        mlApiClient.getAITriage(liveServices.map(s => s.name))
      ]);
      setMlPredictions(predictions);
      setNvidiaStatus('online');
      // Patch services with triage status where available
      const triagedServices = triage?.services;
      if (triagedServices) {
        setServices(prev => prev.map(svc => {
          const triaged = triagedServices.find((t: any) => t.name === svc.name);
          return triaged ? { ...svc, status: triaged.status ?? svc.status, lastCheck: new Date() } : { ...svc, lastCheck: new Date() };
        }));
      }
    } catch (err: any) {
      console.error('Failed to load ML data:', err);
      setError(err.message || 'ML data unavailable');
      setNvidiaStatus('offline');
    } finally {
      setIsLoading(false);
    }
  }, []);

  const refreshAll = useCallback(() => {
    onUserAction('Manual refresh triggered');
    loadMLData();
  }, [loadMLData, onUserAction]);

  useEffect(() => {
    onUserAction('Viewing system monitoring dashboard');
    loadMLData();

    configService.loadConfig().then(config => {
      mlIntervalRef.current = setInterval(loadMLData, config.healthCheckInterval || 60000);
    });

    return () => {
      if (mlIntervalRef.current) clearInterval(mlIntervalRef.current);
    };
  }, [loadMLData, onUserAction]);

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'healthy': return 'status-healthy';
      case 'warning': return 'status-warning';
      case 'critical': return 'status-critical';
      case 'offline': return 'status-offline';
      default: return 'status-unknown';
    }
  };

  const getStatusIcon = (status: string) => {
    switch (status) {
      case 'healthy': return <CheckCircle size={20} />;
      case 'warning': return <AlertTriangle size={20} />;
      case 'critical': return <AlertTriangle size={20} />;
      case 'offline': return <Server size={20} />;
      default: return <Activity size={20} />;
    }
  };

  const getMetricColor = (value: number, thresholds: { warning: number; critical: number }) => {
    if (value >= thresholds.critical) return 'metric-critical';
    if (value >= thresholds.warning) return 'metric-warning';
    return 'metric-healthy';
  };

  const activeAlerts = services.filter(s => s.status === 'warning' || s.status === 'critical' || s.status === 'offline');
  const healthyCount = services.filter(s => s.status === 'healthy').length;

  return (
    <div className="system-monitoring">
      <div className="page-header">
        <div className="header-main">
          <h1>📊 System Monitoring</h1>
          <p>Real-time monitoring of all {services.length} KoreNet services and infrastructure</p>
          <div className="header-badges">
            <span className={`badge ${nvidiaStatus === 'online' ? 'badge-nvidia' : 'badge-offline'}`}>
              <Cpu size={14} /> {nvidiaStatus === 'online' ? 'NVIDIA Foundry Toolkit ✓' : 'NVIDIA Offline'}
            </span>
            <span className="badge badge-healthy">{healthyCount}/{services.length} Healthy</span>
            {activeAlerts.length > 0 && (
              <span className="badge badge-warning">{activeAlerts.length} Alerts</span>
            )}
            <span className="badge badge-connections">
              <Activity size={14} /> {metrics.activeConnections.toLocaleString()} Active
            </span>
          </div>
        </div>
        <div className="header-actions">
          <button onClick={() => setShowInsights(!showInsights)} className={`btn-insights ${showInsights ? 'active' : ''}`}>
            <Brain size={16} /> AI Insights
          </button>
          <button onClick={refreshAll} className="btn-refresh" disabled={isLoading}>
            <RefreshCw size={16} className={isLoading ? 'spinning' : ''} /> Refresh
          </button>
        </div>
      </div>

      {showInsights && (
        <InsightsPanel
          dashboardId="system-monitoring"
          dashboardLabel="System Monitoring"
          pageContext={`System health monitoring across ${services.length} services`}
        />
      )}

      {error && (
        <div className="error-banner">
          <AlertTriangle size={16} /> {error}
        </div>
      )}

      {mlPredictions && (
        <div className="ml-predictions-bar">
          <div className="ml-prediction-item">
            <Brain size={14} />
            <span>Liquidity Forecast: <strong>{mlPredictions.liquidityForecast.next24h}</strong></span>
            <span className="confidence">({mlPredictions.liquidityForecast.confidence}% confidence)</span>
          </div>
          <div className="ml-prediction-item">
            <Shield size={14} />
            <span>FX Risk: <strong>{mlPredictions.fxExposure.risk}</strong></span>
            <span className="confidence">({mlPredictions.fxExposure.confidence}% confidence)</span>
          </div>
          <div className="ml-prediction-item">
            <Zap size={14} />
            <span>Settlement: <strong>{mlPredictions.settlementReadiness.status}</strong></span>
            <span className="confidence">({mlPredictions.settlementReadiness.confidence}% confidence)</span>
          </div>
        </div>
      )}

      <div className="monitoring-controls">
        <select
          title="Select monitoring time range"
          value={selectedTimeRange}
          onChange={(e) => setSelectedTimeRange(e.target.value)}
          className="time-range-selector"
        >
          <option value="5m">Last 5 minutes</option>
          <option value="1h">Last hour</option>
          <option value="24h">Last 24 hours</option>
          <option value="7d">Last 7 days</option>
        </select>
      </div>

      <div className="metrics-overview">
        <div className="metric-card">
          <div className="metric-header">
            <Activity className="metric-icon" />
            <h3>CPU Usage</h3>
          </div>
          <div className={`metric-value ${getMetricColor(metrics.cpuUsage, { warning: 70, critical: 85 })}`}>
            {metrics.cpuUsage}%
          </div>
          <div className="metric-bar">
            <div className={`metric-fill metric-fill-${Math.round(metrics.cpuUsage / 10) * 10}`}></div>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-header">
            <Database className="metric-icon" />
            <h3>Memory Usage</h3>
          </div>
          <div className={`metric-value ${getMetricColor(metrics.memoryUsage, { warning: 75, critical: 90 })}`}>
            {metrics.memoryUsage}%
          </div>
          <div className="metric-bar">
            <div className={`metric-fill metric-fill-${Math.round(metrics.memoryUsage / 10) * 10}`}></div>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-header">
            <Server className="metric-icon" />
            <h3>Disk Usage</h3>
          </div>
          <div className={`metric-value ${getMetricColor(metrics.diskUsage, { warning: 80, critical: 95 })}`}>
            {metrics.diskUsage}%
          </div>
          <div className="metric-bar">
            <div className={`metric-fill metric-fill-${Math.round(metrics.diskUsage / 10) * 10}`}></div>
          </div>
        </div>

        <div className="metric-card">
          <div className="metric-header">
            <Wifi className="metric-icon" />
            <h3>Network</h3>
          </div>
          <div className="metric-value metric-healthy">
            {metrics.networkThroughput} MB/s
          </div>
          <div className="metric-subtitle">
            {metrics.requestsPerSecond} req/s
          </div>
        </div>
      </div>

      <div className="services-status">
        <h3>🔧 Service Status</h3>
        <div className="services-grid">
          {services.length === 0 && (
            <div className="service-card">
              <div className="service-info">
                <h4>No live service telemetry</h4>
                <div className="service-status status-offline">
                  <AlertTriangle size={20} />
                  <span>Unavailable</span>
                </div>
              </div>
            </div>
          )}
          {services.map(service => (
            <div key={service.name} className="service-card grid-detail-card">
              <div className="service-header">
                <div className="service-info">
                  <h4><button type="button" className="grid-detail-trigger" onClick={() => setDetail({
                    title: service.name,
                    fields: [['Status', service.status], ['Uptime', service.uptime], ['Response time', `${service.responseTime} ms`],
                      ['Last check', service.lastCheck.toLocaleString()]]
                  })}>{service.name}</button></h4>
                  <div className={`service-status ${getStatusColor(service.status)}`}>
                    {getStatusIcon(service.status)}
                    <span>{service.status}</span>
                  </div>
                </div>
              </div>
              
              <div className="service-metrics">
                <div className="service-metric">
                  <span className="metric-label">Uptime</span>
                  <span className="metric-value">{service.uptime}</span>
                </div>
                <div className="service-metric">
                  <span className="metric-label">Response Time</span>
                  <span className="metric-value">{service.responseTime}ms</span>
                </div>
                <div className="service-metric">
                  <span className="metric-label">Last Check</span>
                  <span className="metric-value">
                    <Clock size={14} />
                    {service.lastCheck.toLocaleTimeString()}
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>

      {detail && <GridDetailDialog detail={detail} onClose={() => setDetail(null)} />}

      <div className="monitoring-alerts">
        <h3>⚠️ Active Alerts ({activeAlerts.length})</h3>
        <div className="alerts-list">
          {activeAlerts.map(svc => (
            <div key={svc.name} className={`alert-item ${svc.status === 'critical' || svc.status === 'offline' ? 'critical' : 'warning'}`}>
              <AlertTriangle className="alert-icon" />
              <div className="alert-content">
                <h4>{svc.name} — {svc.status}</h4>
                <p>Response time: {svc.responseTime}ms | Uptime: {svc.uptime}</p>
                <span className="alert-time">Last check: {svc.lastCheck.toLocaleTimeString()}</span>
              </div>
            </div>
          ))}
          {activeAlerts.length === 0 && (
            <div className="alert-item healthy">
              <CheckCircle className="alert-icon" />
              <div className="alert-content">
                <h4>All Systems Operational</h4>
                <p>All {services.length} services are running within normal parameters.</p>
              </div>
            </div>
          )}
        </div>
      </div>

      <div className="system-orchestration">
        <h3><RouteIcon size={18} /> Orchestration Links</h3>
        <div className="orchestration-links">
          {orchestrationLinks.map(link => (
            <button key={link.id} onClick={() => navigate(link.url)} className="orchestration-link">
              {link.label}
            </button>
          ))}
        </div>
      </div>

      <div className="monitoring-footer">
        <span>🤖 ML-Enhanced Monitoring</span>
        <span>⚡ {metrics.requestsPerSecond} req/s</span>
        <span>🔗 {metrics.activeConnections.toLocaleString()} connections</span>
        <span>🌐 {services.length} services tracked</span>
      </div>
    </div>
  );
};

function extractServices(payload: any): ServiceStatus[] {
  const rawServices = Array.isArray(payload?.services)
    ? payload.services
    : Array.isArray(payload?.result?.services)
      ? payload.result.services
      : [];

  return rawServices.map((entry: any) => ({
    name: entry.name ?? entry.serviceName ?? 'Unknown Service',
    status: normalizeStatus(entry.status ?? entry.health ?? entry.state),
    uptime: formatUptime(entry.uptime ?? entry.availability ?? entry.uptimePercentage),
    responseTime: Number(entry.responseTime ?? entry.latency ?? entry.responseTimeMs ?? 0),
    lastCheck: entry.lastCheck ? new Date(entry.lastCheck) : new Date(),
  }));
}

function extractMetrics(payload: any): SystemMetrics {
  const source = payload?.metrics ?? payload?.result?.metrics ?? payload ?? {};

  return {
    cpuUsage: Number(source.cpuUsage ?? source.cpu ?? 0),
    memoryUsage: Number(source.memoryUsage ?? source.memory ?? 0),
    diskUsage: Number(source.diskUsage ?? source.disk ?? 0),
    networkThroughput: Number(source.networkThroughput ?? source.network ?? 0),
    activeConnections: Number(source.activeConnections ?? source.connections ?? 0),
    requestsPerSecond: Number(source.requestsPerSecond ?? source.rps ?? 0),
  };
}

function normalizeStatus(value: string | undefined): ServiceStatus['status'] {
  switch ((value ?? '').toLowerCase()) {
    case 'healthy':
    case 'online':
    case 'ok':
      return 'healthy';
    case 'warning':
    case 'degraded':
      return 'warning';
    case 'critical':
      return 'critical';
    case 'offline':
    case 'down':
      return 'offline';
    default:
      return 'offline';
  }
}

function formatUptime(value: unknown): string {
  if (typeof value === 'number') {
    return `${value.toFixed(2)}%`;
  }

  if (typeof value === 'string' && value.trim()) {
    return value;
  }

  return 'N/A';
}
