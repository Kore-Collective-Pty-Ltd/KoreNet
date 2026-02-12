import React, { useState, useEffect } from 'react';
import { Activity, Server, Database, Wifi, AlertTriangle, CheckCircle, Clock } from 'lucide-react';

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

export const SystemMonitoring: React.FC<SystemMonitoringProps> = ({
  onUserAction
}) => {
  const [services] = useState<ServiceStatus[]>([
    { name: 'PayLockX API', status: 'healthy', uptime: '99.98%', responseTime: 45, lastCheck: new Date() },
    { name: 'Sentinel API', status: 'healthy', uptime: '99.95%', responseTime: 52, lastCheck: new Date() },
    { name: 'KoreVault Service', status: 'warning', uptime: '98.7%', responseTime: 120, lastCheck: new Date() },
    { name: 'Tactical Vault', status: 'healthy', uptime: '99.99%', responseTime: 38, lastCheck: new Date() },
    { name: 'Autoboxx Protocol', status: 'healthy', uptime: '99.92%', responseTime: 67, lastCheck: new Date() },
    { name: 'AI Foundry', status: 'healthy', uptime: '99.89%', responseTime: 89, lastCheck: new Date() },
    { name: 'Authentication Service', status: 'healthy', uptime: '99.97%', responseTime: 41, lastCheck: new Date() },
    { name: 'Audit Logging', status: 'healthy', uptime: '99.94%', responseTime: 55, lastCheck: new Date() }
  ]);

  const [metrics, setMetrics] = useState<SystemMetrics>({
    cpuUsage: 45,
    memoryUsage: 67,
    diskUsage: 34,
    networkThroughput: 850,
    activeConnections: 1247,
    requestsPerSecond: 342
  });

  const [selectedTimeRange, setSelectedTimeRange] = useState('1h');

  useEffect(() => {
    onUserAction('Viewing system monitoring dashboard');
    
    const interval = setInterval(() => {
      setMetrics(prev => ({
        cpuUsage: Math.max(10, Math.min(90, prev.cpuUsage + (Math.random() - 0.5) * 10)),
        memoryUsage: Math.max(30, Math.min(85, prev.memoryUsage + (Math.random() - 0.5) * 6)),
        diskUsage: Math.max(20, Math.min(80, prev.diskUsage + (Math.random() - 0.5) * 2)),
        networkThroughput: Math.max(100, Math.min(1000, prev.networkThroughput + (Math.random() - 0.5) * 100)),
        activeConnections: Math.max(800, Math.min(1500, prev.activeConnections + Math.floor((Math.random() - 0.5) * 50))),
        requestsPerSecond: Math.max(200, Math.min(500, prev.requestsPerSecond + Math.floor((Math.random() - 0.5) * 40)))
      }));
    }, 5000);

    return () => clearInterval(interval);
  }, []);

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

  return (
    <div className="system-monitoring">
      <div className="page-header">
        <h1>📊 System Monitoring</h1>
        <p>Real-time monitoring of all KoreNet services and infrastructure</p>
      </div>

      <div className="monitoring-controls">
        <select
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
            <div 
              className="metric-fill"
              style={{ width: `${metrics.cpuUsage}%` }}
            ></div>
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
            <div 
              className="metric-fill"
              style={{ width: `${metrics.memoryUsage}%` }}
            ></div>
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
            <div 
              className="metric-fill"
              style={{ width: `${metrics.diskUsage}%` }}
            ></div>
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
        <h3>⚠️ Active Alerts</h3>
        <div className="alerts-list">
          <div className="alert-item warning">
            <AlertTriangle className="alert-icon" />
            <div className="alert-content">
              <h4>KoreVault Service Performance</h4>
              <p>Response time above normal threshold (120ms vs 60ms average)</p>
              <span className="alert-time">5 minutes ago</span>
            </div>
          </div>
          <div className="alert-item info">
            <Activity className="alert-icon" />
            <div className="alert-content">
              <h4>High Network Activity</h4>
              <p>Network throughput is 20% above baseline</p>
              <span className="alert-time">12 minutes ago</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
