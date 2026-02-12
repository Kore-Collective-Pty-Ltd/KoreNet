import React, { useState } from 'react';
import { CreditCard, ArrowUpDown, Globe, Shield, TrendingUp, FileText, DollarSign, Smartphone, Link2, Activity } from 'lucide-react';
import { DashboardHealthMonitor } from './DashboardHealthMonitor';
import { InsightsPanel } from './InsightsPanel';

interface PaymentsHubProps {
  user: {
    username: string;
    role: string;
    koreId?: string;
  };
}

export const PaymentsHub: React.FC<PaymentsHubProps> = () => {
  const [activeTab, setActiveTab] = useState('overview');
  const [showInsights, setShowInsights] = useState(false);

  const tabs = [
    { id: 'overview', label: 'Overview', icon: Activity, url: 'https://payments.korenet.cloud' },
    { id: 'transfers', label: 'Transfers', icon: ArrowUpDown, url: 'https://payments.korenet.cloud' },
    { id: 'cards', label: 'Cards', icon: Smartphone, url: 'https://korecard.korenet.cloud' },
    { id: 'merchants', label: 'Merchants', icon: CreditCard, url: 'https://stripe.korenet.cloud' },
    { id: 'crossborder', label: 'Cross-Border', icon: Globe, url: 'https://wise.korenet.cloud' },
    { id: 'routing', label: 'Routing', icon: Link2, url: 'https://korerouter.korenet.cloud' },
    { id: 'settlement', label: 'Settlement', icon: TrendingUp, url: 'https://settlement.korenet.cloud' },
    { id: 'ledger', label: 'Ledger', icon: FileText, url: 'https://ledger.korenet.cloud' },
    { id: 'treasury', label: 'Treasury', icon: DollarSign, url: 'https://treasury.korenet.cloud' },
    { id: 'security', label: 'Security', icon: Shield, url: 'https://security.korenet.cloud' }
  ];

  const activeTabData = tabs.find(t => t.id === activeTab) || tabs[0];

  const orchestrationLinks = [
    { id: 'treasury', label: 'Treasury' },
    { id: 'settlement', label: 'Settlement' },
    { id: 'ledger', label: 'Ledger' },
    { id: 'korepayx', label: 'KorePayX' },
    { id: 'stripe', label: 'Stripe' },
    { id: 'wise', label: 'Wise' },
    { id: 'korecard', label: 'KoreCard' },
    { id: 'korerouter', label: 'KoreRouter' }
  ];

  return (
    <div className="payments-hub">
      <div className="payments-hub-header">
        <div className="payments-hub-title">
          <CreditCard size={32} />
          <h1>Payments Command Center</h1>
          <div className="sovereign-badge">Sovereign</div>
          <div className="universal-indicator">Universal</div>
          <div className="symbolic-reasoning-badge">Symbolic AI</div>
        </div>
        
        <div className="payments-hub-actions">
          <DashboardHealthMonitor url={activeTabData.url} dashboardId={activeTab} />
          <button 
            className="btn-insights"
            onClick={() => setShowInsights(!showInsights)}
          >
            {showInsights ? 'Hide' : 'Show'} AI Insights
          </button>
          <a 
            href={activeTabData.url} 
            target="_blank" 
            rel="noopener noreferrer"
            className="btn-open-tab"
          >
            Open in New Tab
          </a>
        </div>
      </div>

      <div className="payments-hub-tabs">
        {tabs.map(tab => (
          <button
            key={tab.id}
            className={`payments-tab ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {React.createElement(tab.icon, { size: 18 })}
            <span>{tab.label}</span>
          </button>
        ))}
      </div>

      {showInsights && (
        <div className="payments-insights-panel">
          <InsightsPanel
            dashboardId="payments"
            dashboardLabel={`Payments - ${activeTabData.label}`}
            pageContext={`Viewing ${activeTabData.label} tab with comprehensive payment orchestration across Treasury, Settlement, Ledger, Cards, Merchants, and Cross-border systems`}
          />
        </div>
      )}

      <div className="payments-hub-content">
        <iframe
          src={activeTabData.url}
          title={`Payments - ${activeTabData.label}`}
          className="payments-iframe"
          sandbox="allow-same-origin allow-scripts allow-forms allow-popups allow-modals"
        />
      </div>

      <div className="payments-orchestration">
        <h3>Quick Links</h3>
        <div className="orchestration-links">
          {orchestrationLinks.map(link => (
            <a
              key={link.id}
              href={`/dash/${link.id}`}
              className="orchestration-link"
            >
              {link.label}
            </a>
          ))}
        </div>
      </div>
    </div>
  );
};
