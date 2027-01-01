import React, { useState, useEffect, useRef, useCallback, useMemo } from 'react';
import { DollarSign, TrendingUp, BarChart3, Shield, Globe, Activity, FileText, AlertTriangle, Zap, Route as RouteIcon, Brain, Cpu } from 'lucide-react';
import { useNavigate } from 'react-router-dom';
import { DashboardHealthMonitor } from './DashboardHealthMonitor';
import { InsightsPanel } from './InsightsPanel';
import { mlApiClient, MLPredictions } from '../services/mlApiClient';
import { configService } from '../services/configService';
import { SovereignTierBadge } from './SovereignTierBadge';
import { buildPortalHandoffUrl } from '../utils/portalHandoff';

interface TreasuryHubProps {
  user: {
    username: string;
    role: string;
    koreId?: string;
  };
  token?: string | null;
}

export const TreasuryHub: React.FC<TreasuryHubProps> = ({ token }) => {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('overview');
  const [showInsights, setShowInsights] = useState(false);
  const [mlPredictions, setMlPredictions] = useState<MLPredictions | null>(null);
  const [nvidiaStatus, setNvidiaStatus] = useState<'online' | 'offline'>('offline');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const intervalRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const loadMLPredictions = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    
    try {
      const predictions = await mlApiClient.getMLPredictions();
      setMlPredictions(predictions);
      setNvidiaStatus('online');
    } catch (err: any) {
      console.error('Failed to load ML predictions:', err);
      setError(err.message || 'Failed to load ML predictions');
      setNvidiaStatus('offline');
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    loadMLPredictions();
    configService.loadConfig().then(config => {
      intervalRef.current = setInterval(loadMLPredictions, config.healthCheckInterval || 60000);
    });
    return () => {
      if (intervalRef.current) clearInterval(intervalRef.current);
    };
  }, [loadMLPredictions]);

  const tabs = [
    { id: 'overview', label: 'Overview', icon: Activity, url: 'https://treasury.korenet.cloud' },
    { id: 'positions', label: 'Positions', icon: BarChart3, url: 'https://treasury.korenet.cloud/positions' },
    { id: 'liquidity', label: 'Liquidity', icon: TrendingUp, url: 'https://treasury.korenet.cloud/liquidity' },
    { id: 'cashflow', label: 'Cashflow', icon: DollarSign, url: 'https://treasury.korenet.cloud/cashflow' },
    { id: 'settlement', label: 'Settlement', icon: FileText, url: 'https://settlements.korenet.cloud' },
    { id: 'fx', label: 'FX & Hedging', icon: Globe, url: 'https://treasury.korenet.cloud/fx' },
    { id: 'risk', label: 'Risk', icon: AlertTriangle, url: 'https://treasury.korenet.cloud/risk' },
    { id: 'ledger', label: 'Ledger', icon: FileText, url: 'https://ledger.korenet.cloud' },
    { id: 'routing', label: 'KoreRouter AI', icon: RouteIcon, url: 'https://korerouter.korenet.cloud' },
    { id: 'security', label: 'Security', icon: Shield, url: 'https://security.korenet.cloud' }
  ];

  const activeTabData = tabs.find(t => t.id === activeTab) || tabs[0];
  const iframeSrc = useMemo(
    () => buildPortalHandoffUrl(activeTabData.url, token, true),
    [activeTabData.url, token],
  );

  const orchestrationLinks = [
    { id: 'settlement', label: 'Settlement', url: '/dash/settlement' },
    { id: 'ledger', label: 'Ledger', url: '/dash/ledger' },
    { id: 'korepayx', label: 'KorePayX', url: '/dash/korepayx' },
    { id: 'korerouter', label: 'KoreRouter', url: '/dash/korerouter' },
    { id: 'bonds', label: 'Bonds', url: '/dash/bonds' },
    { id: 'vaults', label: 'Vaults', url: '/dash/vaults' },
    { id: 'korevalues', label: 'KoreValues', url: '/dash/korevalues' },
    { id: 'koreexchange', label: 'KoreExchange', url: '/dash/koreexchange' }
  ];

  return (
    <div className="treasury-hub">
      <div className="treasury-hub-header">
        <div className="header-content">
          <h1>💰 Treasury Command Center</h1>
          <p>Military-Grade Treasury Management with AI/ML Orchestration</p>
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
            <Brain size={16} /> AI Insights
          </button>
          <button onClick={loadMLPredictions} className="refresh-btn">
            <Zap size={16} /> Refresh ML
          </button>
        </div>
      </div>

      {error && (
        <div className="ml-predictions-bar error">
          <div className="prediction-item">
            <span className="prediction-label">⚠️ ML Service Status:</span>
            <span className="prediction-value error">{error}</span>
          </div>
        </div>
      )}

      {mlPredictions && (
        <div className="ml-predictions-bar">
          <div className="prediction-item">
            <span className="prediction-label">Liquidity Forecast (24h):</span>
            <span className="prediction-value">{mlPredictions.liquidityForecast.next24h}</span>
            <span className="prediction-confidence">{mlPredictions.liquidityForecast.confidence}%</span>
          </div>
          <div className="prediction-item">
            <span className="prediction-label">FX Risk:</span>
            <span className="prediction-value">{mlPredictions.fxExposure.risk}</span>
            <span className="prediction-confidence">{mlPredictions.fxExposure.confidence}%</span>
          </div>
          <div className="prediction-item">
            <span className="prediction-label">Settlement:</span>
            <span className="prediction-value">{mlPredictions.settlementReadiness.status}</span>
            <span className="prediction-confidence">{mlPredictions.settlementReadiness.confidence}%</span>
          </div>
        </div>
      )}

      {isLoading && !mlPredictions && (
        <div className="ml-predictions-bar loading">
          <div className="prediction-item">
            <span className="prediction-label">Loading ML predictions...</span>
          </div>
        </div>
      )}

      <div className="treasury-hub-tabs">
        {tabs.map(tab => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              className={`treasury-tab ${activeTab === tab.id ? 'active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              <Icon size={16} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      <div className="treasury-content">
        <div className="treasury-main">
          <DashboardHealthMonitor dashboardId={activeTab} url={activeTabData.url} />
          <iframe
            src={iframeSrc}
            title={`${activeTabData.label} Dashboard`}
            className="treasury-iframe"
            sandbox="allow-same-origin allow-scripts allow-forms allow-popups"
          />
        </div>

        {showInsights && (
          <InsightsPanel
            dashboardId={activeTab}
            dashboardLabel={`Treasury - ${activeTabData.label}`}
            pageContext={`treasury-${activeTab}`}
          />
        )}
      </div>

      <div className="treasury-orchestration">
        <h3>🔗 Orchestration Links</h3>
        <div className="orchestration-links">
          {orchestrationLinks.map(link => (
            <button key={link.id} onClick={() => navigate(link.url)} className="orchestration-link">
              {link.label}
            </button>
          ))}
        </div>
      </div>

      <div className="treasury-footer">
        <div className="footer-info">
          <span>🤖 AI/ML Enhanced</span>
          <span>🔐 Military-Grade Security</span>
          <span>🌍 Global Orchestration</span>
          <span>⚡ Ultra Performance</span>
          <span>🎯 World Expert</span>
          <SovereignTierBadge assurance="Reconciled positions and authoritative availability; no ledger-only inference" />
        </div>
      </div>
    </div>
  );
};
