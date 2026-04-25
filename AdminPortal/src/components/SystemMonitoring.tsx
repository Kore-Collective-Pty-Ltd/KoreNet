import React, { useState, useEffect, useRef, useCallback } from 'react';
import { Activity, Server, Database, Wifi, AlertTriangle, CheckCircle, Clock, Brain, Cpu, RefreshCw, Route as RouteIcon, Zap, Shield } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { InsightsPanel } from './InsightsPanel';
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

const SERVICES_BASELINE: ServiceStatus[] = [
  { name: 'KoreNet API', status: 'healthy', uptime: '99.99%', responseTime: 28, lastCheck: new Date() },
  { name: 'KoreVault Service', status: 'warning', uptime: '98.7%', responseTime: 120, lastCheck: new Date() },
  { name: 'KoreLedger', status: 'healthy', uptime: '99.97%', responseTime: 32, lastCheck: new Date() },
  { name: 'KoreOracle', status: 'healthy', uptime: '99.95%', responseTime: 41, lastCheck: new Date() },
  { name: 'KoreRouter', status: 'healthy', uptime: '99.92%', responseTime: 55, lastCheck: new Date() },
  { name: 'KoreEscrow', status: 'warning', uptime: '98.9%', responseTime: 98, lastCheck: new Date() },
  { name: 'KoreSettlement', status: 'healthy', uptime: '99.98%', responseTime: 44, lastCheck: new Date() },
  { name: 'KoreTreasury', status: 'healthy', uptime: '99.96%', responseTime: 37, lastCheck: new Date() },
  { name: 'KoreExchange', status: 'healthy', uptime: '99.91%', responseTime: 63, lastCheck: new Date() },
  { name: 'KoreIdentity', status: 'healthy', uptime: '99.99%', responseTime: 21, lastCheck: new Date() },
  { name: 'PayLockX API', status: 'healthy', uptime: '99.98%', responseTime: 45, lastCheck: new Date() },
  { name: 'Sentinel API', status: 'healthy', uptime: '99.95%', responseTime: 52, lastCheck: new Date() },
  { name: 'Autoboxx Protocol', status: 'healthy', uptime: '99.92%', responseTime: 67, lastCheck: new Date() },
  { name: 'AI Foundry', status: 'healthy', uptime: '99.89%', responseTime: 89, lastCheck: new Date() },
  { name: 'Authentication Service', status: 'healthy', uptime: '99.97%', responseTime: 41, lastCheck: new Date() },
  { name: 'Audit Logging', status: 'healthy', uptime: '99.94%', responseTime: 55, lastCheck: new Date() },
  { name: 'SignalR Hub', status: 'healthy', uptime: '99.99%', responseTime: 18, lastCheck: new Date() },
  { name: 'RabbitMQ Broker', status: 'healthy', uptime: '99.96%', responseTime: 12, lastCheck: new Date() },
  { name: 'Redis Cache', status: 'healthy', uptime: '99.99%', responseTime: 3, lastCheck: new Date() },
  { name: 'Fabric DB', status: 'healthy', uptime: '99.93%', responseTime: 74, lastCheck: new Date() }
];

export const SystemMonitoring: React.FC<SystemMonitoringProps> = ({
  onUserAction
}) => {
  const navigate = useNavigate();
  const [services, setServices] = useState<ServiceStatus[]>(SERVICES_BASELINE);
  const [showInsights, setShowInsights] = useState(false);
  const [mlPredictions, setMlPredictions] = useState<MLPredictions | null>(null);
  const [nvidiaStatus, setNvidiaStatus] = useState<'online' | 'offline'>('offline');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [selectedTimeRange, setSelectedTimeRange] = useState('1h');
  const [metrics, setMetrics] = useState<SystemMetrics>({
    cpuUsage: 45,
    memoryUsage: 67,
    diskUsage: 34,
    networkThroughput: 850,
    activeConnections: 1247,
    requestsPerSecond: 342
  });
  const metricsIntervalRef = useRef<ReturnType<typeof setInterval> | null>(null);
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
      const [predictions, triage] = await Promise.all([
        mlApiClient.getMLPredictions(),
        mlApiClient.getAITriage(services.map(s => s.name))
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

    metricsIntervalRef.current = setInterval(() => {
      setMetrics(prev => ({
        cpuUsage: Math.max(10, Math.min(90, prev.cpuUsage + (Math.random() - 0.5) * 10)),
        memoryUsage: Math.max(30, Math.min(85, prev.memoryUsage + (Math.random() - 0.5) * 6)),
        diskUsage: Math.max(20, Math.min(80, prev.diskUsage + (Math.random() - 0.5) * 2)),
        networkThroughput: Math.max(100, Math.min(1000, prev.networkThroughput + (Math.random() - 0.5) * 100)),
        activeConnections: Math.max(800, Math.min(1500, prev.activeConnections + Math.floor((Math.random() - 0.5) * 50))),
        requestsPerSecond: Math.max(200, Math.min(500, prev.requestsPerSecond + Math.floor((Math.random() - 0.5) * 40)))
      }));
    }, 5000);

    return () => {
      if (metricsIntervalRef.current) clearInterval(metricsIntervalRef.current);
      if (mlIntervalRef.current) clearInterval(mlIntervalRef.current);
    };
  }, [loadMLData]);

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
              <Cpu size={14} /> {nvidiaStatus === 'online' ? 'NVIDIA Foundry ✓' : 'NVIDIA Offline'}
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
          {services.map(service => (
            <div key={service.name} className="service-card">
              <div className="service-header">
                <div className="service-info">
                  <h4>{service.name}</h4>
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
