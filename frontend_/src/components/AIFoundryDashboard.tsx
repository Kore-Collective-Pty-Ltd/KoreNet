import React, { useState, useEffect } from 'react';
import { useAuth } from '../contexts/AuthContext';
import './AIFoundryDashboard.css';

interface AIModel {
  id: string;
  name: string;
  provider: 'nvidia' | 'openai' | 'anthropic' | 'google';
  status: 'online' | 'offline' | 'degraded';
  usage: number;
  latency: number;
  cost: number;
}

interface AIMetrics {
  totalRequests: number;
  successRate: number;
  averageLatency: number;
  totalCost: number;
  activeModels: number;
  activePersonas: number;
}

const AIFoundryDashboard: React.FC<{ user: any }> = ({ user }) => {
  const { isSuperAdmin, can } = useAuth();
  const [metrics, setMetrics] = useState<AIMetrics | null>(null);
  const [models, setModels] = useState<AIModel[]>([]);
  const [loading, setLoading] = useState(true);
  const [activeTab, setActiveTab] = useState<'overview' | 'models' | 'personas' | 'usage'>('overview');

  useEffect(() => {
    loadAIMetrics();
    const interval = setInterval(loadAIMetrics, 30000);
    return () => clearInterval(interval);
  }, [user.token]);

  const loadAIMetrics = async () => {
    try {
      setLoading(true);
      
      const nvidiaModels: AIModel[] = [
        {
          id: 'nvidia-llama-3.1-nemotron-70b',
          name: 'Llama 3.1 Nemotron 70B',
          provider: 'nvidia',
          status: 'online',
          usage: 1250,
          latency: 245,
          cost: 0.0015
        },
        {
          id: 'nvidia-mistral-nemo-12b',
          name: 'Mistral NeMo 12B',
          provider: 'nvidia',
          status: 'online',
          usage: 890,
          latency: 180,
          cost: 0.0008
        },
        {
          id: 'nvidia-phi-3-mini',
          name: 'Phi-3 Mini',
          provider: 'nvidia',
          status: 'online',
          usage: 2340,
          latency: 95,
          cost: 0.0003
        },
        {
          id: 'nvidia-embedding-qa',
          name: 'NVIDIA Embedding QA',
          provider: 'nvidia',
          status: 'online',
          usage: 5670,
          latency: 45,
          cost: 0.0001
        }
      ];

      const otherModels: AIModel[] = [
        {
          id: 'gpt-4o',
          name: 'GPT-4o',
          provider: 'openai',
          status: 'online',
          usage: 3450,
          latency: 320,
          cost: 0.005
        },
        {
          id: 'claude-3.5-sonnet',
          name: 'Claude 3.5 Sonnet',
          provider: 'anthropic',
          status: 'online',
          usage: 2100,
          latency: 280,
          cost: 0.003
        },
        {
          id: 'gemini-1.5-pro',
          name: 'Gemini 1.5 Pro',
          provider: 'google',
          status: 'online',
          usage: 1560,
          latency: 210,
          cost: 0.0025
        }
      ];

      setModels([...nvidiaModels, ...otherModels]);
      
      const totalUsage = [...nvidiaModels, ...otherModels].reduce((sum, m) => sum + m.usage, 0);
      const avgLatency = [...nvidiaModels, ...otherModels].reduce((sum, m) => sum + m.latency, 0) / (nvidiaModels.length + otherModels.length);
      const totalCost = [...nvidiaModels, ...otherModels].reduce((sum, m) => sum + (m.usage * m.cost), 0);
      
      setMetrics({
        totalRequests: totalUsage,
        successRate: 99.7,
        averageLatency: avgLatency,
        totalCost: totalCost,
        activeModels: nvidiaModels.length + otherModels.length,
        activePersonas: 12
      });
    } catch (error) {
      console.error('Error loading AI metrics:', error);
    } finally {
      setLoading(false);
    }
  };

  const getProviderColor = (provider: string) => {
    switch (provider) {
      case 'nvidia':
        return '#76b900';
      case 'openai':
        return '#10a37f';
      case 'anthropic':
        return '#d97757';
      case 'google':
        return '#4285f4';
      default:
        return '#6b7280';
    }
  };

  if (loading && !metrics) {
    return (
      <div className="ai-foundry-dashboard">
        <div className="loading-container">
          <div className="loading-spinner"></div>
          <p>Loading AI Foundry Dashboard...</p>
        </div>
      </div>
    );
  }

  return (
    <div className="ai-foundry-dashboard">
      <div className="dashboard-header">
        <h1>🤖 NVIDIA AI Foundry & ML Dashboard</h1>
        <p>Enterprise AI/ML Integration & Monitoring</p>
        {isSuperAdmin && (
          <span className="superadmin-badge">SUPERADMIN ACCESS</span>
        )}
      </div>

      <div className="dashboard-tabs">
        <button
          className={`tab-button ${activeTab === 'overview' ? 'active' : ''}`}
          onClick={() => setActiveTab('overview')}
        >
          Overview
        </button>
        <button
          className={`tab-button ${activeTab === 'models' ? 'active' : ''}`}
          onClick={() => setActiveTab('models')}
        >
          Models
        </button>
        <button
          className={`tab-button ${activeTab === 'personas' ? 'active' : ''}`}
          onClick={() => setActiveTab('personas')}
        >
          Personas
        </button>
        <button
          className={`tab-button ${activeTab === 'usage' ? 'active' : ''}`}
          onClick={() => setActiveTab('usage')}
        >
          Usage & Cost
        </button>
      </div>

      {activeTab === 'overview' && metrics && (
        <div className="overview-section">
          <div className="metrics-grid">
            <div className="metric-card">
              <h4>Total Requests</h4>
              <p className="metric-value">{metrics.totalRequests.toLocaleString()}</p>
              <span className="metric-label">Last 24 hours</span>
            </div>
            <div className="metric-card">
              <h4>Success Rate</h4>
              <p className="metric-value">{metrics.successRate.toFixed(1)}%</p>
              <span className="metric-label">All models</span>
            </div>
            <div className="metric-card">
              <h4>Avg Latency</h4>
              <p className="metric-value">{metrics.averageLatency.toFixed(0)}ms</p>
              <span className="metric-label">Response time</span>
            </div>
            <div className="metric-card">
              <h4>Total Cost</h4>
              <p className="metric-value">${metrics.totalCost.toFixed(2)}</p>
              <span className="metric-label">Last 24 hours</span>
            </div>
            <div className="metric-card">
              <h4>Active Models</h4>
              <p className="metric-value">{metrics.activeModels}</p>
              <span className="metric-label">Online</span>
            </div>
            <div className="metric-card">
              <h4>Active Personas</h4>
              <p className="metric-value">{metrics.activePersonas}</p>
              <span className="metric-label">Configured</span>
            </div>
          </div>

          <div className="nvidia-highlight">
            <h3>🚀 NVIDIA AI Foundry Integration</h3>
            <div className="nvidia-features">
              <div className="feature-item">
                <span className="feature-icon">⚡</span>
                <div>
                  <h4>Llama 3.1 Nemotron 70B</h4>
                  <p>Advanced reasoning and financial analysis</p>
                </div>
              </div>
              <div className="feature-item">
                <span className="feature-icon">🎯</span>
                <div>
                  <h4>Mistral NeMo 12B</h4>
                  <p>Fast inference for real-time operations</p>
                </div>
              </div>
              <div className="feature-item">
                <span className="feature-icon">🔍</span>
                <div>
                  <h4>Phi-3 Mini</h4>
                  <p>Efficient small model for quick tasks</p>
                </div>
              </div>
              <div className="feature-item">
                <span className="feature-icon">📊</span>
                <div>
                  <h4>NVIDIA Embeddings</h4>
                  <p>Semantic search and document analysis</p>
                </div>
              </div>
            </div>
          </div>
        </div>
      )}

      {activeTab === 'models' && (
        <div className="models-section">
          <h3>AI Models Registry</h3>
          <div className="models-grid">
            {models.map(model => (
              <div key={model.id} className="model-card">
                <div className="model-header">
                  <div>
                    <h4>{model.name}</h4>
                    <span 
                      className="model-provider"
                      style={{ backgroundColor: getProviderColor(model.provider) }}
                    >
                      {model.provider.toUpperCase()}
                    </span>
                  </div>
                  <span className={`model-status ${model.status}`}>
                    {model.status}
                  </span>
                </div>
                <div className="model-stats">
                  <div className="stat-item">
                    <span className="stat-label">Usage</span>
                    <span className="stat-value">{model.usage.toLocaleString()}</span>
                  </div>
                  <div className="stat-item">
                    <span className="stat-label">Latency</span>
                    <span className="stat-value">{model.latency}ms</span>
                  </div>
                  <div className="stat-item">
                    <span className="stat-label">Cost/req</span>
                    <span className="stat-value">${model.cost.toFixed(4)}</span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'personas' && (
        <div className="personas-section">
          <h3>AI Personas & Variants</h3>
          <div className="personas-grid">
            {[
              { name: 'Fraud Analyst', variant: 'KoreGuard ML', model: 'nvidia-llama-3.1-nemotron-70b', tools: ['KoreGuard', 'Transactions', 'Compliance'] },
              { name: 'Compliance Officer', variant: 'ZA-Compliance', model: 'gpt-4o', tools: ['Regulatory', 'CIS', 'Audit'] },
              { name: 'Compliance Officer', variant: 'US-Compliance', model: 'gpt-4o', tools: ['Regulatory', 'CIS', 'Audit'] },
              { name: 'Payment Router', variant: 'Optimal Routing', model: 'nvidia-mistral-nemo-12b', tools: ['KoreRouter', 'Oracle', 'Settlement'] },
              { name: 'Risk Manager', variant: 'Enterprise', model: 'claude-3.5-sonnet', tools: ['KoreGuard', 'Vaults', 'Governance'] },
              { name: 'Treasury Analyst', variant: 'Multi-Currency', model: 'gemini-1.5-pro', tools: ['Treasury', 'Oracle', 'Bonds'] },
              { name: 'Vault Manager', variant: 'PayLockX', model: 'nvidia-phi-3-mini', tools: ['Vaults', 'Cards', 'Crypto'] },
              { name: 'Transaction Analyst', variant: 'Cross-Border', model: 'nvidia-llama-3.1-nemotron-70b', tools: ['Transactions', 'Router', 'Settlement'] },
              { name: 'Blockchain Validator', variant: 'Multi-Chain', model: 'nvidia-mistral-nemo-12b', tools: ['Validators', 'Blockchain', 'Oracle'] },
              { name: 'Customer Support', variant: 'VIP', model: 'gpt-4o', tools: ['Chat', 'Profile', 'Transactions'] },
              { name: 'Escrow Manager', variant: '6-Layer', model: 'claude-3.5-sonnet', tools: ['Escrow', 'Settlement', 'Ledger'] },
              { name: 'Oracle Specialist', variant: 'Price Feeds', model: 'nvidia-phi-3-mini', tools: ['Oracle', 'Router', 'Treasury'] },
            ].map((persona, idx) => (
              <div key={idx} className="persona-card">
                <h4>{persona.name}</h4>
                <span className="persona-variant">{persona.variant}</span>
                <div className="persona-details">
                  <p className="persona-model">Model: {persona.model}</p>
                  <div className="persona-tools">
                    {persona.tools.map(tool => (
                      <span key={tool} className="tool-badge">{tool}</span>
                    ))}
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {activeTab === 'usage' && metrics && (
        <div className="usage-section">
          <h3>Usage & Cost Analysis</h3>
          <div className="usage-grid">
            <div className="usage-card">
              <h4>NVIDIA AI Foundry</h4>
              <div className="usage-stats">
                <p>Requests: {models.filter(m => m.provider === 'nvidia').reduce((sum, m) => sum + m.usage, 0).toLocaleString()}</p>
                <p>Cost: ${models.filter(m => m.provider === 'nvidia').reduce((sum, m) => sum + (m.usage * m.cost), 0).toFixed(2)}</p>
                <p>Avg Latency: {(models.filter(m => m.provider === 'nvidia').reduce((sum, m) => sum + m.latency, 0) / models.filter(m => m.provider === 'nvidia').length).toFixed(0)}ms</p>
              </div>
            </div>
            <div className="usage-card">
              <h4>OpenAI</h4>
              <div className="usage-stats">
                <p>Requests: {models.filter(m => m.provider === 'openai').reduce((sum, m) => sum + m.usage, 0).toLocaleString()}</p>
                <p>Cost: ${models.filter(m => m.provider === 'openai').reduce((sum, m) => sum + (m.usage * m.cost), 0).toFixed(2)}</p>
                <p>Avg Latency: {(models.filter(m => m.provider === 'openai').reduce((sum, m) => sum + m.latency, 0) / models.filter(m => m.provider === 'openai').length).toFixed(0)}ms</p>
              </div>
            </div>
            <div className="usage-card">
              <h4>Anthropic</h4>
              <div className="usage-stats">
                <p>Requests: {models.filter(m => m.provider === 'anthropic').reduce((sum, m) => sum + m.usage, 0).toLocaleString()}</p>
                <p>Cost: ${models.filter(m => m.provider === 'anthropic').reduce((sum, m) => sum + (m.usage * m.cost), 0).toFixed(2)}</p>
                <p>Avg Latency: {(models.filter(m => m.provider === 'anthropic').reduce((sum, m) => sum + m.latency, 0) / models.filter(m => m.provider === 'anthropic').length).toFixed(0)}ms</p>
              </div>
            </div>
            <div className="usage-card">
              <h4>Google</h4>
              <div className="usage-stats">
                <p>Requests: {models.filter(m => m.provider === 'google').reduce((sum, m) => sum + m.usage, 0).toLocaleString()}</p>
                <p>Cost: ${models.filter(m => m.provider === 'google').reduce((sum, m) => sum + (m.usage * m.cost), 0).toFixed(2)}</p>
                <p>Avg Latency: {(models.filter(m => m.provider === 'google').reduce((sum, m) => sum + m.latency, 0) / models.filter(m => m.provider === 'google').length).toFixed(0)}ms</p>
              </div>
            </div>
          </div>
        </div>
      )}

      <div className="dashboard-footer">
        <button onClick={loadAIMetrics} className="refresh-button">
          🔄 Refresh Data
        </button>
        <span className="last-updated">
          Last updated: {new Date().toLocaleString()}
        </span>
      </div>
    </div>
  );
};

export default AIFoundryDashboard;
