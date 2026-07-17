import React, { useEffect, useState } from 'react';
import { CheckCircle, XCircle, AlertCircle, Clock } from 'lucide-react';

interface HealthStatus {
  status: 'healthy' | 'degraded' | 'offline' | 'checking';
  latency?: number;
  lastCheck?: Date;
}

interface DashboardHealthMonitorProps {
  url: string;
  dashboardId: string;
  onStatusChange?: (status: HealthStatus) => void;
}

export const DashboardHealthMonitor: React.FC<DashboardHealthMonitorProps> = ({
  url,
  dashboardId,
  onStatusChange
}) => {
  const [health, setHealth] = useState<HealthStatus>({ status: 'checking' });

  useEffect(() => {
    const checkHealth = async () => {
      const startTime = Date.now();
      try {
        const healthUrl = `${url}/health`;
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 5000);

        await fetch(healthUrl, {
          method: 'GET',
          signal: controller.signal,
          mode: 'no-cors'
        });

        clearTimeout(timeoutId);
        const latency = Date.now() - startTime;

        const newStatus: HealthStatus = {
          status: latency < 1000 ? 'healthy' : 'degraded',
          latency,
          lastCheck: new Date()
        };

        setHealth(newStatus);
        onStatusChange?.(newStatus);
      } catch (error) {
        const newStatus: HealthStatus = {
          status: 'offline',
          lastCheck: new Date()
        };
        setHealth(newStatus);
        onStatusChange?.(newStatus);
      }
    };

    checkHealth();
    const interval = setInterval(checkHealth, 30000);

    return () => clearInterval(interval);
  }, [url, dashboardId, onStatusChange]);

  const getStatusIcon = () => {
    switch (health.status) {
      case 'healthy':
        return <CheckCircle size={14} color="#10b981" />;
      case 'degraded':
        return <AlertCircle size={14} color="#f59e0b" />;
      case 'offline':
        return <XCircle size={14} color="#ef4444" />;
      case 'checking':
        return <Clock size={14} color="#6b7280" />;
    }
  };

  const getStatusText = () => {
    switch (health.status) {
      case 'healthy':
        return `Healthy${health.latency ? ` (${health.latency}ms)` : ''}`;
      case 'degraded':
        return `Degraded${health.latency ? ` (${health.latency}ms)` : ''}`;
      case 'offline':
        return 'Offline';
      case 'checking':
        return 'Checking...';
    }
  };

  return (
    <div className="dashboard-health-status" style={{
      display: 'inline-flex',
      alignItems: 'center',
      gap: '6px',
      padding: '4px 8px',
      borderRadius: '4px',
      fontSize: '12px',
      fontWeight: 500,
      backgroundColor: health.status === 'healthy' ? '#ecfdf5' : 
                       health.status === 'degraded' ? '#fef3c7' :
                       health.status === 'offline' ? '#fee2e2' : '#f3f4f6',
      color: health.status === 'healthy' ? '#065f46' :
             health.status === 'degraded' ? '#92400e' :
             health.status === 'offline' ? '#991b1b' : '#374151'
    }}>
      {getStatusIcon()}
      <span>{getStatusText()}</span>
    </div>
  );
};
