import React, { useState, useEffect, useCallback, useMemo } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  CreditCard, ArrowUpDown, Globe, Shield, TrendingUp, FileText, DollarSign,
  Smartphone, Activity, Brain, Cpu, RefreshCw, Zap, Lock, Layers,
  BarChart3, Route as RouteIcon, AlertTriangle, CheckCircle
} from 'lucide-react';
import { DashboardHealthMonitor } from './DashboardHealthMonitor';
import { InsightsPanel } from './InsightsPanel';
import { mlApiClient, MLPredictions } from '../services/mlApiClient';
import { SovereignTierBadge } from './SovereignTierBadge';
import { configService } from '../services/configService';
import { buildPortalHandoffUrl } from '../utils/portalHandoff';

interface PaymentsHubProps {
  user: {
    username: string;
    role: string;
    koreId?: string;
  };
  token?: string | null;
}

interface OrchLink { id: string; label: string; category: string; }

export const PaymentsHub: React.FC<PaymentsHubProps> = ({ token }) => {
  const navigate = useNavigate();
  const [activeTab, setActiveTab] = useState('overview');
  const [showInsights, setShowInsights] = useState(false);
  const [mlPredictions, setMlPredictions] = useState<MLPredictions | null>(null);
  const [nvidiaStatus, setNvidiaStatus] = useState<'online' | 'offline' | 'loading'>('loading');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [isRefreshing, setIsRefreshing] = useState(false);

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

  const refreshAll = useCallback(async () => {
    setIsRefreshing(true);
    await loadMLPredictions();
    setIsRefreshing(false);
  }, [loadMLPredictions]);

  useEffect(() => {
    loadMLPredictions();
    configService.loadConfig().then(config => {
      const interval = setInterval(loadMLPredictions, config.healthCheckInterval || 60000);
      return () => clearInterval(interval);
    });
  }, [loadMLPredictions]);

  const tabs = [
    { id: 'overview',     label: 'Overview',      icon: Activity,     url: 'https://payments.korenet.cloud' },
    { id: 'transfers',    label: 'Transfers',      icon: ArrowUpDown,  url: 'https://payments.korenet.cloud/wire' },
    { id: 'cards',        label: 'Cards',          icon: Smartphone,   url: 'https://korecard.korenet.cloud' },
    { id: 'merchants',    label: 'Merchants',      icon: CreditCard,   url: 'https://stripe.korenet.cloud' },
    { id: 'crossborder',  label: 'Cross-Border',   icon: Globe,        url: 'https://wise.korenet.cloud' },
    { id: 'routing',      label: 'Routing',        icon: RouteIcon,    url: 'https://korerouter.korenet.cloud' },
    { id: 'settlement',   label: 'Settlement',     icon: TrendingUp,   url: 'https://settlements.korenet.cloud' },
    { id: 'ledger',       label: 'Ledger',         icon: FileText,     url: 'https://ledger.korenet.cloud' },
    { id: 'treasury',     label: 'Treasury',       icon: DollarSign,   url: 'https://treasury.korenet.cloud' },
    { id: 'security',     label: 'Security',       icon: Shield,       url: 'https://security.korenet.cloud' }
  ];

  const activeTabData = tabs.find(t => t.id === activeTab) || tabs[0];
  const iframeSrc = useMemo(
    () => buildPortalHandoffUrl(activeTabData.url, token, true),
    [activeTabData.url, token],
  );

  const orchestrationLinks: OrchLink[] = [
    { id: 'treasury',      label: 'Treasury',        category: 'Finance' },
    { id: 'settlement',    label: 'Settlement',       category: 'Finance' },
    { id: 'ledger',        label: 'Ledger',           category: 'Finance' },
    { id: 'bonds',         label: 'Bonds',            category: 'Finance' },
    { id: 'escrow',        label: 'Escrow',           category: 'Finance' },
    { id: 'korevalues',    label: 'KoreValues',       category: 'Finance' },
    { id: 'korepayx',      label: 'KorePayX',         category: 'Payments' },
    { id: 'korecard',      label: 'KoreCard',         category: 'Payments' },
    { id: 'stripe',        label: 'Stripe',           category: 'Payments' },
    { id: 'wise',          label: 'Wise',             category: 'Payments' },
    { id: 'paylockx',      label: 'PayLockX',         category: 'Payments' },
    { id: 'swift',         label: 'SWIFT Gateway',    category: 'Payments' },
    { id: 'korerouter',    label: 'KoreRouter',       category: 'Routing' },
    { id: 'koreexchange',  label: 'KoreExchange',     category: 'Routing' },
    { id: 'crossborder',   label: 'Cross-Border',     category: 'Routing' },
    { id: 'koreid',        label: 'KoreID',           category: 'Security' },
    { id: 'verify',        label: 'Verify',           category: 'Security' },
    { id: 'security',      label: 'Security',         category: 'Security' }
  ];

  const groupedOrch = orchestrationLinks.reduce<Record<string, OrchLink[]>>((acc, link) => {
    if (!acc[link.category]) acc[link.category] = [];
    acc[link.category].push(link);
    return acc;
  }, {});

  return (
    <div className="payments-hub">
      <div className="payments-hub-header">
        <div className="header-content">
          <CreditCard size={28} />
          <h1>Payments Command Center</h1>
          <p>AI-Orchestrated Global Payments Infrastructure</p>
          <a href="https://portal.korenet.cloud/payment-routing777" target="_blank" rel="noopener noreferrer">Payments777: find an eligible directed route</a>
          <div className="header-badges">
            <span className="badge sovereign"><Zap size={12} /> Sovereign</span>
            <span className="badge universal"><Globe size={12} /> Universal</span>
            <span className="badge symbolic"><Brain size={12} /> Symbolic AI</span>
            <span className={`badge nvidia ${nvidiaStatus}`}>
              <Cpu size={12} /> NVIDIA Foundry Toolkit {nvidiaStatus === 'online' ? <CheckCircle size={12} /> : nvidiaStatus === 'loading' ? '…' : '✗'}
            </span>
          </div>
        </div>
        <div className="header-actions">
          <DashboardHealthMonitor url={activeTabData.url} dashboardId={activeTab} />
          <button onClick={() => setShowInsights(!showInsights)} className="insights-toggle">
            <Brain size={16} /> {showInsights ? 'Hide' : 'Show'} AI Insights
          </button>
          <button onClick={refreshAll} disabled={isRefreshing} className="refresh-btn">
            <RefreshCw size={16} className={isRefreshing ? 'spin' : ''} />
            {isRefreshing ? 'Refreshing…' : 'Refresh All'}
          </button>
        </div>
      </div>

      {error && (
        <div className="ml-predictions-bar error">
          <div className="prediction-item">
            <AlertTriangle size={14} />
            <span className="prediction-label">ML Service:</span>
            <span className="prediction-value error">{error}</span>
          </div>
        </div>
      )}

      {mlPredictions && (
        <div className="ml-predictions-bar">
          <div className="prediction-item">
            <span className="prediction-label">Liquidity Forecast (24h):</span>
            <span className="prediction-value">{mlPredictions.liquidityForecast.next24h}</span>
            <span className="prediction-trend">{mlPredictions.liquidityForecast.trend}</span>
            <span className="prediction-confidence">{mlPredictions.liquidityForecast.confidence}%</span>
          </div>
          <div className="prediction-item">
            <span className="prediction-label">FX Exposure:</span>
            <span className="prediction-value">{mlPredictions.fxExposure.risk}</span>
            <span className="prediction-sub">{mlPredictions.fxExposure.hedgeRecommendation}</span>
            <span className="prediction-confidence">{mlPredictions.fxExposure.confidence}%</span>
          </div>
          <div className="prediction-item">
            <span className="prediction-label">Settlement Readiness:</span>
            <span className="prediction-value">{mlPredictions.settlementReadiness.status}</span>
            {mlPredictions.settlementReadiness.predictedDelays > 0 && (
              <span className="prediction-warning">{mlPredictions.settlementReadiness.predictedDelays} delay(s)</span>
            )}
            <span className="prediction-confidence">{mlPredictions.settlementReadiness.confidence}%</span>
          </div>
        </div>
      )}

      {isLoading && !mlPredictions && (
        <div className="ml-predictions-bar loading">
          <div className="prediction-item">
            <RefreshCw size={14} className="spin" />
            <span className="prediction-label">Loading ML predictions…</span>
          </div>
        </div>
      )}

      <div className="payments-hub-tabs">
        {tabs.map(tab => {
          const Icon = tab.icon;
          return (
            <button
              key={tab.id}
              className={`payments-tab ${activeTab === tab.id ? 'active' : ''}`}
              onClick={() => setActiveTab(tab.id)}
            >
              <Icon size={16} />
              <span>{tab.label}</span>
            </button>
          );
        })}
      </div>

      <div className="payments-hub-content">
        <div className="payments-main">
          <DashboardHealthMonitor url={activeTabData.url} dashboardId={activeTab} />
          <iframe
            src={iframeSrc}
            title={`Payments - ${activeTabData.label}`}
            className="payments-iframe"
            sandbox="allow-same-origin allow-scripts allow-forms allow-popups allow-modals"
          />
        </div>

        {showInsights && (
          <InsightsPanel
            dashboardId={activeTab}
            dashboardLabel={`Payments - ${activeTabData.label}`}
            pageContext={`payments-${activeTab}`}
          />
        )}
      </div>

      <div className="payments-orchestration">
        <h3><Layers size={16} /> Orchestration ({orchestrationLinks.length} modules)</h3>
        {Object.entries(groupedOrch).map(([category, links]) => (
          <div key={category} className="orch-category">
            <span className="orch-category-label">{category}</span>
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

      <div className="payments-footer">
        <div className="footer-info">
          <span><Brain size={12} /> AI/ML Enhanced</span>
          <span><Lock size={12} /> Military-Grade Security</span>
          <span><Globe size={12} /> Global Orchestration</span>
          <span><BarChart3 size={12} /> Real-Time Analytics</span>
          <span><Zap size={12} /> Ultra Performance</span>
          <SovereignTierBadge assurance="Payment lifecycle, recipient posting, independent bank evidence" />
        </div>
      </div>
    </div>
  );
};
