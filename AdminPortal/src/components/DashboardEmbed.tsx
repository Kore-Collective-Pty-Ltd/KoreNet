import React from 'react';

interface DashboardEmbedProps {
  url: string;
  title: string;
}

export const DashboardEmbed: React.FC<DashboardEmbedProps> = ({ url, title }) => {
  return (
    <div style={{ height: '100vh', display: 'flex', flexDirection: 'column' }}>
      <div style={{ 
        padding: '12px 20px', 
        borderBottom: '1px solid #e0e0e0',
        backgroundColor: '#f5f5f5',
        fontWeight: 600
      }}>
        {title}
      </div>
      <iframe
        src={url}
        title={title}
        style={{ flex: 1, border: 'none', width: '100%' }}
        sandbox="allow-scripts allow-same-origin allow-forms allow-downloads allow-popups"
      />
    </div>
  );
};
