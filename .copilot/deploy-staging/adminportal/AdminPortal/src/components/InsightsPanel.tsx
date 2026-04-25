import React, { useState, useEffect, useCallback } from 'react';
import { Brain, TrendingUp, AlertTriangle, Info, Sparkles, RefreshCw } from 'lucide-react';
import { aiClient } from '../services/aiClient';

interface InsightsPanelProps {
  dashboardId: string;
  dashboardLabel: string;
  pageContext: string;
}

interface Insight {
  type: 'info' | 'warning' | 'trend' | 'anomaly';
  title: string;
  description: string;
  timestamp: Date;
}

export const InsightsPanel: React.FC<InsightsPanelProps> = ({
  dashboardId,
  dashboardLabel,
  pageContext
}) => {
  const [insights, setInsights] = useState<Insight[]>([]);
  const [loading, setLoading] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const generateInsights = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const response = await aiClient.sendMessage({
        model: 'gpt-4',
        messages: [
          {
            role: 'system',
            content: `You are an AI analyst for the ${dashboardLabel} dashboard. Provide 3-5 actionable insights, trends, or anomalies that would be valuable for monitoring this dashboard. Format as JSON array with objects containing: type (info/warning/trend/anomaly), title, description.`
          },
          {
            role: 'user',
            content: `Generate insights for ${dashboardLabel} dashboard in the context of: ${pageContext}`
          }
        ],
        context: {
          pageContext: `${dashboardLabel} Dashboard - ${pageContext}`,
          user: {
            username: 'admin',
            role: 'administrator'
          },
          dashboards: [dashboardId],
          services: ['KoreOracle', 'KoreRouter', 'KoreOrchestrator']
        }
      });

      try {
        const parsedInsights = JSON.parse(response.response);
        if (Array.isArray(parsedInsights)) {
          setInsights(parsedInsights.map((i: any) => ({
            ...i,
            timestamp: new Date()
          })));
        }
      } catch {
        setInsights([{
          type: 'info',
          title: 'AI Insights Available',
          description: `The AI assistant is ready to provide insights for ${dashboardLabel}. Ask specific questions for detailed analysis.`,
          timestamp: new Date()
        }]);
      }
    } catch (err) {
      console.error('Failed to generate insights:', err);
      setError('Failed to load AI insights. Click refresh to retry.');
    } finally {
      setLoading(false);
    }
  }, [dashboardId, dashboardLabel, pageContext]);

  useEffect(() => {
    if (expanded) {
      generateInsights();
    }
  }, [expanded, generateInsights]);

  const getInsightIcon = (type: string) => {
    switch (type) {
      case 'warning':
        return <AlertTriangle size={16} color="#f59e0b" />;
      case 'trend':
        return <TrendingUp size={16} color="#3b82f6" />;
      case 'anomaly':
        return <Sparkles size={16} color="#8b5cf6" />;
      default:
        return <Info size={16} color="#10b981" />;
    }
  };

  return (
    <div className="insights-panel" style={{
      position: 'absolute',
      top: '60px',
      right: '20px',
      width: expanded ? '320px' : '48px',
      backgroundColor: '#ffffff',
      borderRadius: '12px',
      boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06)',
      transition: 'all 0.3s ease',
      zIndex: 1000,
      overflow: 'hidden'
    }}>
      <button
        title={expanded ? 'Collapse AI Insights' : 'Expand AI Insights'}
        onClick={() => setExpanded(!expanded)}
        style={{
          width: '100%',
          padding: '12px',
          border: 'none',
          background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
          color: '#ffffff',
          cursor: 'pointer',
          display: 'flex',
          alignItems: 'center',
          justifyContent: expanded ? 'space-between' : 'center',
          gap: '8px',
          fontSize: '14px',
          fontWeight: 600
        }}
      >
        <Brain size={20} />
        {expanded && (
          <>
            <span style={{ flex: 1, textAlign: 'left' }}>AI Insights</span>
            <button
              title="Refresh insights"
              onClick={(e) => { e.stopPropagation(); generateInsights(); }}
              disabled={loading}
              style={{
                background: 'transparent',
                border: 'none',
                color: '#ffffff',
                cursor: loading ? 'not-allowed' : 'pointer',
                padding: '2px',
                display: 'flex',
                alignItems: 'center',
                opacity: loading ? 0.5 : 1
              }}
            >
              <RefreshCw size={14} />
            </button>
          </>
        )}
      </button>

      {expanded && (
        <div style={{ padding: '16px', maxHeight: '400px', overflowY: 'auto' }}>
          {loading ? (
            <div style={{ textAlign: 'center', padding: '20px', color: '#6b7280' }}>
              <div className="spinner" style={{
                border: '3px solid #f3f4f6',
                borderTop: '3px solid #667eea',
                borderRadius: '50%',
                width: '32px',
                height: '32px',
                animation: 'spin 1s linear infinite',
                margin: '0 auto 12px'
              }} />
              Generating insights...
            </div>
          ) : error ? (
            <div style={{ padding: '12px', borderRadius: '8px', backgroundColor: '#fef2f2', border: '1px solid #fecaca' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                <AlertTriangle size={16} color="#ef4444" />
                <span style={{ fontSize: '13px', fontWeight: 600, color: '#b91c1c' }}>Error</span>
              </div>
              <p style={{ fontSize: '12px', color: '#6b7280', margin: 0 }}>{error}</p>
            </div>
          ) : insights.length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {insights.map((insight, idx) => (
                <div key={idx} style={{
                  padding: '12px',
                  borderRadius: '8px',
                  backgroundColor: '#f9fafb',
                  border: '1px solid #e5e7eb'
                }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '6px' }}>
                    {getInsightIcon(insight.type)}
                    <span style={{ fontSize: '13px', fontWeight: 600, color: '#111827' }}>
                      {insight.title}
                    </span>
                  </div>
                  <p style={{ fontSize: '12px', color: '#6b7280', margin: 0, lineHeight: '1.5' }}>
                    {insight.description}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p style={{ fontSize: '13px', color: '#6b7280', textAlign: 'center', margin: 0 }}>
              Click to generate AI-powered insights for this dashboard
            </p>
          )}
        </div>
      )}
    </div>
  );
};
