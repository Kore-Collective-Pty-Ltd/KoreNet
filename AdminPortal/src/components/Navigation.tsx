import React, { useState, useEffect, useRef, useCallback } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  Shield, Users, Lock, Monitor, LogOut, User, ChevronDown, ChevronRight,
  Search, X, Bell, AlertTriangle, Activity, Zap, ShieldCheck
} from 'lucide-react';
import { dashboards } from '../dashboards';
import { getPortalIdentity } from '../constants/portalIdentity';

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
  onPageChange: (page: string) => void;
  user: User;
  onLogout: () => void;
  notifications?: Record<string, number>;
  signalRStatus?: 'connecting' | 'connected' | 'disconnected';
}

const highlight = (text: string, query: string): React.ReactNode => {
  if (!query.trim()) return text;
  const idx = text.toLowerCase().indexOf(query.toLowerCase());
  if (idx === -1) return text;
  return (
    <>
      {text.slice(0, idx)}
      <mark className="search-highlight">{text.slice(idx, idx + query.length)}</mark>
      {text.slice(idx + query.length)}
    </>
  );
};

export const Navigation: React.FC<NavigationProps> = ({
  onPageChange,
  user,
  onLogout,
  notifications: externalNotifications,
  signalRStatus = 'disconnected'
}) => {
  const navigate = useNavigate();
  const location = useLocation();
  const searchRef = useRef<HTMLInputElement>(null);
  const [menuOpen, setMenuOpen] = useState(false);
  const { brand, subtitle } = getPortalIdentity();

  const [openCategories, setOpenCategories] = useState<Record<string, boolean>>({
    'Finance': true,
    'Blockchain': true,
    'Security & Compliance': true,
    'Operations': true,
    'Data & Infrastructure': true
  });
  const [searchQuery, setSearchQuery] = useState('');
  const [isSearchFocused, setIsSearchFocused] = useState(false);
  const [badgeCounts, setBadgeCounts] = useState<Record<string, number>>(
    externalNotifications ?? {}
  );

  const totalNotifications = Object.values(badgeCounts).reduce((a, b) => a + b, 0);

  const adminNavItems = [
    { id: 'dashboard',  label: 'Dashboard',       icon: <Shield size={20} />,  path: '/dashboard' },
    { id: 'users',      label: 'User Management', icon: <Users size={20} />,   path: '/users' },
    { id: 'security',   label: 'Security Rights', icon: <Lock size={20} />,    path: '/security' },
    { id: 'monitoring', label: 'System Monitoring',icon: <Monitor size={20} />,path: '/monitoring' },
    { id: 'approvals-console', label: 'Request Approvals', icon: <Activity size={20} />, path: '/approvals-console' },
    { id: 'escrow-signoff', label: 'Escrow Sign-off', icon: <ShieldCheck size={20} />, path: '/escrow-signoff' },
    { id: 'instrument-searchability', label: 'ISIN Searchability', icon: <Search size={20} />, path: '/instrument-searchability' },
  ];

  const groupedDashboards = dashboards.reduce((acc, dashboard) => {
    if (!acc[dashboard.category]) acc[dashboard.category] = [];
    acc[dashboard.category].push(dashboard);
    return acc;
  }, {} as Record<string, typeof dashboards>);

  // Auto-expand categories that match the current search query
  useEffect(() => {
    if (!searchQuery.trim()) return;
    const q = searchQuery.toLowerCase();
    const expand: Record<string, boolean> = {};
    dashboards.forEach(d => {
      if (d.label.toLowerCase().includes(q) || d.category.toLowerCase().includes(q)) {
        expand[d.category] = true;
      }
    });
    setOpenCategories(prev => ({ ...prev, ...expand }));
  }, [searchQuery]);

  // Keyboard shortcut: Ctrl+K or / to focus search; Escape to clear
  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      const target = e.target instanceof HTMLElement ? e.target : null;
      const typing = target?.isContentEditable || !!target?.closest('input, textarea, select');
      if (e.defaultPrevented) return;
      if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') || (e.key === '/' && !typing)) {
        e.preventDefault();
        setMenuOpen(true);
        requestAnimationFrame(() => searchRef.current?.focus());
      }
      if (e.key === 'Escape' && isSearchFocused) {
        setSearchQuery('');
        searchRef.current?.blur();
      }
    };
    document.addEventListener('keydown', onKeyDown);
    return () => document.removeEventListener('keydown', onKeyDown);
  }, [isSearchFocused]);

  // Sync external notification counts when provided by parent
  useEffect(() => {
    if (externalNotifications) setBadgeCounts(externalNotifications);
  }, [externalNotifications]);

  const handleAdminNavigation = (item: typeof adminNavItems[0]) => {
    onPageChange(item.id);
    navigate(item.path);
    setMenuOpen(false);
    setSearchQuery('');
    setBadgeCounts(prev => ({ ...prev, [item.id]: 0 }));
  };

  const handleDashboardNavigation = (id: string, path: string) => {
    onPageChange(id);
    navigate(path);
    setMenuOpen(false);
    setSearchQuery('');
    requestAnimationFrame(() => document.getElementById('portal-main')?.focus());
  };

  const toggleCategory = useCallback((category: string) => {
    setOpenCategories(prev => ({ ...prev, [category]: !prev[category] }));
  }, []);

  const clearSearch = () => {
    setSearchQuery('');
    searchRef.current?.focus();
  };

  // Filtered sets
  const q = searchQuery.toLowerCase().trim();
  const filteredAdminItems = q
    ? adminNavItems.filter(item => item.label.toLowerCase().includes(q))
    : adminNavItems;

  const filteredGroupedDashboards = Object.entries(groupedDashboards).reduce((acc, [category, items]) => {
    const matched = q
      ? items.filter(d => d.label.toLowerCase().includes(q) || category.toLowerCase().includes(q))
      : items;
    if (matched.length > 0) acc[category] = matched;
    return acc;
  }, {} as Record<string, typeof dashboards>);

  const totalResults =
    filteredAdminItems.length +
    Object.values(filteredGroupedDashboards).reduce((a, b) => a + b.length, 0);

  const isActiveAdmin = (itemPath: string) =>
    location.pathname === itemPath || location.pathname.startsWith(itemPath + '/');

  return (
    <nav className={`admin-navigation${menuOpen ? ' nav-expanded' : ''}`} aria-label="Portal navigation">
      <div className="nav-header">
        <div className="nav-header-main">
          <h2>{brand}</h2>
          <button type="button" className="nav-mobile-toggle" aria-expanded={menuOpen} aria-controls="portal-menu" onClick={() => setMenuOpen(open => !open)}>{menuOpen ? 'Close menu' : 'Menu'}</button>
          {totalNotifications > 0 && (
            <span className="nav-notification-badge" title={`${totalNotifications} unread`}>
              <Bell size={13} />
              <span>{totalNotifications}</span>
            </span>
          )}
        </div>
        <p>{subtitle}</p>
      </div>
      <div id="portal-menu" className="portal-menu">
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

        {/* Search */}
        <div className={`nav-search ${isSearchFocused ? 'focused' : ''}`}>
          <Search size={13} className="nav-search-icon" />
          <input
            ref={searchRef}
            type="text"
            placeholder="Search… (Ctrl+K)"
            value={searchQuery}
            onChange={e => setSearchQuery(e.target.value)}
            onFocus={() => setIsSearchFocused(true)}
            onBlur={() => setIsSearchFocused(false)}
            className="nav-search-input"
            aria-label="Search navigation"
          />
          {searchQuery && (
            <button className="nav-search-clear" onClick={clearSearch} aria-label="Clear search">
              <X size={11} />
            </button>
          )}
        </div>
        {searchQuery && (
          <div className="nav-search-status">
            {totalResults === 0 ? (
              <span className="no-results"><AlertTriangle size={11} /> No results</span>
            ) : (
              <span className="results-count">
                <Activity size={11} /> {totalResults} result{totalResults !== 1 ? 's' : ''}
              </span>
            )}
          </div>
        )}

        <div className="nav-items">
          {filteredAdminItems.length > 0 && (
            <div className="nav-section-title">Admin</div>
          )}
          {filteredAdminItems.map(item => {
            const count = badgeCounts[item.id] || 0;
            const isActive = isActiveAdmin(item.path);
            return (
              <button
                key={item.id}
                className={`nav-item ${isActive ? 'active' : ''}`}
                aria-current={isActive ? 'page' : undefined}
                onClick={() => handleAdminNavigation(item)}
              >
                <div className="nav-icon">{item.icon}</div>
                <span className="nav-label">{highlight(item.label, searchQuery)}</span>
                {count > 0 && (
                  <span className="nav-badge" title={`${count} notification${count !== 1 ? 's' : ''}`}>
                    {count}
                  </span>
                )}
              </button>
            );
          })}

          {Object.keys(filteredGroupedDashboards).length > 0 && (
            <div className="nav-section-title nav-section-title--spaced">Dashboards</div>
          )}
          {Object.entries(filteredGroupedDashboards).map(([category, items]) => (
            <div key={category} className="nav-category">
              <button
                className={`nav-category-header ${openCategories[category] ? 'open' : ''}`}
                aria-expanded={!!openCategories[category]}
                onClick={() => toggleCategory(category)}
              >
                {openCategories[category] ? <ChevronDown size={16} /> : <ChevronRight size={16} />}
                <span>{highlight(category, searchQuery)}</span>
                <span className="nav-category-count">{items.length}</span>
              </button>
              {openCategories[category] && (
                <div className="nav-category-items">
                  {items.map(dashboard => {
                    const isActive = location.pathname === dashboard.path;
                    return (
                      <button
                        key={dashboard.id}
                        className={`nav-item nav-dashboard-item ${isActive ? 'active' : ''}`}
                        aria-current={isActive ? 'page' : undefined}
                        onClick={() => handleDashboardNavigation(dashboard.id, dashboard.path)}
                      >
                        <div className="nav-icon">{dashboard.icon}</div>
                        <span className="nav-label">{highlight(dashboard.label, searchQuery)}</span>
                        {isActive && <span className="nav-active-dot" aria-label="Active" />}
                      </button>
                    );
                  })}
                </div>
              )}
            </div>
          ))}

          {searchQuery && totalResults === 0 && (
            <div className="nav-empty-state">
              <AlertTriangle size={18} />
              <p>No modules match<br /><strong>"{searchQuery}"</strong></p>
              <button className="nav-clear-search" onClick={clearSearch}>Clear search</button>
            </div>
          )}
        </div>

        <div className="nav-footer">
          <div className="nav-footer-info">
            <Zap size={11} />
            <span>{dashboards.length} modules</span>
            <span
              className={`nav-signalr-dot nav-signalr-${signalRStatus}`}
              title={`Live feed: ${signalRStatus}`}
              aria-label={`SignalR ${signalRStatus}`}
            />
          </div>
          <button className="logout-button" onClick={onLogout}>
            <LogOut size={20} />
            <span>Logout</span>
          </button>
        </div>
      </div>
    </nav>
  );
};
