import React, { useState } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { Shield, Users, Lock, Monitor, LogOut, User, ChevronDown, ChevronRight } from 'lucide-react';
import { dashboards } from '../dashboards';

interface User {
  id: string;
  username: string;
  email: string;
  role: string;
  permissions: string[];
  koreId?: string;
  vipAddress?: string;
}

interface NavigationProps {
  currentPage: string;
  onPageChange: (page: string) => void;
  user: User;
  onLogout: () => void;
}

export const Navigation: React.FC<NavigationProps> = ({
  currentPage,
  onPageChange,
  user,
  onLogout
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  const [openCategories, setOpenCategories] = useState<Record<string, boolean>>({
    'Finance': true,
    'Blockchain': true,
    'Security & Compliance': true,
    'Operations': true,
    'Data & Infrastructure': true
  });

  const adminNavItems = [
    {
      id: 'dashboard',
      label: 'Dashboard',
      icon: <Shield size={20} />,
      path: '/dashboard'
    },
    {
      id: 'users',
      label: 'User Management',
      icon: <Users size={20} />,
      path: '/users'
    },
    {
      id: 'security',
      label: 'Security Rights',
      icon: <Lock size={20} />,
      path: '/security'
    },
    {
      id: 'monitoring',
      label: 'System Monitoring',
      icon: <Monitor size={20} />,
      path: '/monitoring'
    }
  ];

  const groupedDashboards = dashboards.reduce((acc, dashboard) => {
    if (!acc[dashboard.category]) {
      acc[dashboard.category] = [];
    }
    acc[dashboard.category].push(dashboard);
    return acc;
  }, {} as Record<string, typeof dashboards>);

  const handleAdminNavigation = (item: typeof adminNavItems[0]) => {
    onPageChange(item.id);
    navigate(item.path);
  };

  const handleDashboardNavigation = (path: string) => {
    navigate(path);
  };

  const toggleCategory = (category: string) => {
    setOpenCategories(prev => ({
      ...prev,
      [category]: !prev[category]
    }));
  };

  return (
    <nav className="admin-navigation">
      <div className="nav-header">
        <h2>🛡️ Admin.korenet</h2>
        <p>Unified Administration Portal</p>
      </div>
      
      <div className="user-info">
        <div className="user-avatar">
          <User size={24} />
        </div>
        <div className="user-details">
          <h4>{user.username}</h4>
          <p>{user.role}</p>
          <span className="kore-id">{user.koreId}</span>
        </div>
      </div>

      <div className="nav-items">
        <div className="nav-section-title">Admin</div>
        {adminNavItems.map(item => (
          <button
            key={item.id}
            className={`nav-item ${currentPage === item.id ? 'active' : ''}`}
            onClick={() => handleAdminNavigation(item)}
          >
            <div className="nav-icon">{item.icon}</div>
            <span className="nav-label">{item.label}</span>
          </button>
        ))}

        <div className="nav-section-title" style={{ marginTop: '20px' }}>Dashboards</div>
        {Object.entries(groupedDashboards).map(([category, items]) => (
          <div key={category} className="nav-category">
            <button
              className="nav-category-header"
              onClick={() => toggleCategory(category)}
            >
              {openCategories[category] ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
              <span>{category}</span>
            </button>
            {openCategories[category] && (
              <div className="nav-category-items">
                {items.map(dashboard => (
                  <button
                    key={dashboard.id}
                    className={`nav-item nav-dashboard-item ${location.pathname === dashboard.path ? 'active' : ''}`}
                    onClick={() => handleDashboardNavigation(dashboard.path)}
                  >
                    <div className="nav-icon">{dashboard.icon}</div>
                    <span className="nav-label">{dashboard.label}</span>
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      <div className="nav-footer">
        <button className="logout-button" onClick={onLogout}>
          <LogOut size={20} />
          <span>Logout</span>
        </button>
      </div>
    </nav>
  );
};
