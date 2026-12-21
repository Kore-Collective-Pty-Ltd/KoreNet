import React from 'react';
import { Shield, Target, Layers } from 'lucide-react';

interface NavigationProps {
  currentPage: string;
  onPageChange: (page: string) => void;
}

export const Navigation: React.FC<NavigationProps> = ({
  currentPage,
  onPageChange
}) => {
  const navItems = [
    {
      id: 'vault-management',
      label: 'Vault Management',
      icon: <Shield size={20} />,
      path: '/vault-management'
    },
    {
      id: 'tactical-vault',
      label: 'Tactical Vault',
      icon: <Target size={20} />,
      path: '/tactical-vault'
    },
    {
      id: 'autoboxx',
      label: 'Autoboxx Protocol',
      icon: <Layers size={20} />,
      path: '/autoboxx'
    }
  ];

  const handleNavigation = (item: typeof navItems[0]) => {
    onPageChange(item.id);
    window.history.pushState({}, '', item.path);
  };

  return (
    <nav className="navigation">
      <div className="nav-header">
        <h2>🏦 KoreNet Portal</h2>
        <p>Unified Financial Management System</p>
      </div>
      
      <div className="nav-items">
        {navItems.map(item => (
          <button
            key={item.id}
            className={`nav-item ${currentPage === item.id ? 'active' : ''}`}
            onClick={() => handleNavigation(item)}
          >
            <div className="nav-icon">{item.icon}</div>
            <span className="nav-label">{item.label}</span>
          </button>
        ))}
      </div>
    </nav>
  );
};
