import React, { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ExternalLink, Link2 } from 'lucide-react';
import { DashboardHealthMonitor } from './DashboardHealthMonitor';
import { InsightsPanel } from './InsightsPanel';
import { dashboards } from '../dashboards';
import { buildPortalHandoffUrl } from '../utils/portalHandoff';

interface DashboardEmbedProps {
  url: string;
  title: string;
  dashboardId?: string;
  token?: string | null;
  requiresAuth?: boolean;
}

export const DashboardEmbed: React.FC<DashboardEmbedProps> = ({
  url,
  title,
  dashboardId,
  token,
  requiresAuth,
}) => {
  const navigate = useNavigate();
  const [showOrchestration, setShowOrchestration] = useState(false);
  
  const dashboard = dashboards.find(d => d.id === dashboardId);
  const orchestrationLinks = dashboard?.orchestrationLinks || [];
  const iframeSrc = useMemo(
    () => buildPortalHandoffUrl(url, token, requiresAuth),
    [url, token, requiresAuth],
  );

  return (
    <div style={{ height: '100vh', display: 'flex', flexDirection: 'column', position: 'relative' }}>
      <div style={{ 
        padding: '12px 20px', 
        borderBottom: '1px solid #e0e0e0',
        backgroundColor: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
        background: 'linear-gradient(135deg, #667eea 0%, #764ba2 100%)',
        color: '#ffffff',
        fontWeight: 600,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: '12px'
      }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '12px' }}>
          <span>{title}</span>
          {dashboard?.healthCheck && dashboardId && (
            <DashboardHealthMonitor url={url} dashboardId={dashboardId} />
          )}
        </div>
        
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          {orchestrationLinks.length > 0 && (
            <div style={{ position: 'relative' }}>
              <button
                onClick={() => setShowOrchestration(!showOrchestration)}
                style={{
                  padding: '6px 12px',
                  backgroundColor: 'rgba(255, 255, 255, 0.2)',
                  border: '1px solid rgba(255, 255, 255, 0.3)',
                  borderRadius: '6px',
                  color: '#ffffff',
                  cursor: 'pointer',
                  fontSize: '13px',
                  fontWeight: 500,
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px'
                }}
              >
                <Link2 size={14} />
                Quick Links ({orchestrationLinks.length})
              </button>
              
              {showOrchestration && (
                <div style={{
                  position: 'absolute',
                  top: '100%',
                  right: 0,
                  marginTop: '8px',
                  backgroundColor: '#ffffff',
                  borderRadius: '8px',
                  boxShadow: '0 4px 6px -1px rgba(0, 0, 0, 0.1), 0 2px 4px -1px rgba(0, 0, 0, 0.06)',
                  padding: '8px',
                  minWidth: '200px',
                  zIndex: 1000
                }}>
                  {orchestrationLinks.map(linkId => {
                    const linkedDash = dashboards.find(d => d.id === linkId);
                    if (!linkedDash) return null;
                    return (
                      <button
                        key={linkId}
                        onClick={() => {
                          navigate(linkedDash.path);
                          setShowOrchestration(false);
                        }}
                        style={{
                          width: '100%',
                          padding: '8px 12px',
                          border: 'none',
                          backgroundColor: 'transparent',
                          color: '#374151',
                          cursor: 'pointer',
                          textAlign: 'left',
                          borderRadius: '6px',
                          fontSize: '13px',
                          display: 'flex',
                          alignItems: 'center',
                          gap: '8px'
                        }}
                        onMouseEnter={(e) => e.currentTarget.style.backgroundColor = '#f3f4f6'}
                        onMouseLeave={(e) => e.currentTarget.style.backgroundColor = 'transparent'}
                      >
                        {linkedDash.icon}
                        <span>{linkedDash.label}</span>
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          )}
          
          <a
            href={url}
            target="_blank"
            rel="noopener noreferrer"
            style={{
              padding: '6px 12px',
              backgroundColor: 'rgba(255, 255, 255, 0.2)',
              border: '1px solid rgba(255, 255, 255, 0.3)',
              borderRadius: '6px',
              color: '#ffffff',
              textDecoration: 'none',
              fontSize: '13px',
              fontWeight: 500,
              display: 'flex',
              alignItems: 'center',
              gap: '6px'
            }}
          >
            <ExternalLink size={14} />
            Open in New Tab
          </a>
        </div>
      </div>
      
      {dashboardId && (
        <InsightsPanel 
          dashboardId={dashboardId} 
          dashboardLabel={title}
          pageContext={`Monitoring and managing ${title} operations with omniversal military-grade integration`}
        />
      )}
      
      <iframe
        src={iframeSrc}
        title={title}
        style={{ flex: 1, border: 'none', width: '100%' }}
        sandbox="allow-scripts allow-same-origin allow-forms allow-downloads allow-popups allow-modals"
        allow="accelerometer; autoplay; clipboard-write; encrypted-media; gyroscope; picture-in-picture"
      />
    </div>
  );
};
