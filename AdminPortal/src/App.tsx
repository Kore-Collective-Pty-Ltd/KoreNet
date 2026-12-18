import React, { useState, useEffect, useRef } from 'react';
import { HubConnection, HubConnectionBuilder, LogLevel } from '@microsoft/signalr';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { LoginPage } from './components/LoginPage';
import { LandingPage } from './components/LandingPage';
import { AdminDashboard } from './components/AdminDashboard';
import { UserManagement } from './components/UserManagement';
import { SecurityRights } from './components/SecurityRights';
import { SystemMonitoring } from './components/SystemMonitoring';
import { EmbeddedAIAssistant } from './components/EmbeddedAIAssistant';
import { Navigation } from './components/Navigation';
import { ErrorBoundary } from './components/ErrorBoundary';
import { DashboardEmbed } from './components/DashboardEmbed';
import { PaymentsHub } from './components/PaymentsHub';
import { TreasuryHub } from './components/TreasuryHub';
import { OpsHub } from './components/OpsHub';
import { TransferApprovalDashboard } from './components/TransferApprovalDashboard';
import { ApprovalsHub } from './components/ApprovalsHub';
import { EscrowSignOffPanel } from './components/EscrowSignOffPanel';
import { InstrumentSearchability } from './components/InstrumentSearchability';
import { OnboardingBundleDashboard } from './components/OnboardingBundleDashboard';
import { OmegaCertificationMatrix } from './components/OmegaCertificationMatrix';
import { getPortalIdentity } from './constants/portalIdentity';
import { dashboards } from './dashboards';
import './App.css';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

interface User {
  id: string;
  username: string;
  email: string;
  role: string;
  permissions: string[];
  koreId?: string;
  vipAddress?: string;
}

interface AuthState {
  isAuthenticated: boolean;
  user: User | null;
  token: string | null;
}

const App: React.FC = () => {
  const [authState, setAuthState] = useState<AuthState>({
    isAuthenticated: false,
    user: null,
    token: null
  });
  const [currentPage, setCurrentPage] = useState('dashboard');
  const [lastUserAction, setLastUserAction] = useState('');
  const [notifications, setNotifications] = useState<Record<string, number>>({});
  const [signalRStatus, setSignalRStatus] = useState<'connecting' | 'connected' | 'disconnected'>('disconnected');
  const [authBootstrapping, setAuthBootstrapping] = useState(true);
  const signalRRef = useRef<HubConnection | null>(null);

  useEffect(() => {
    const bootstrapAuth = async () => {
      try {
        const response = await fetch('/auth/session', { credentials: 'include' });
        if (response.ok) {
          const fresh = await response.json();
          if (fresh?.token) {
            const freshUser = {
              id: fresh.userId || fresh.email,
              username: fresh.username || fresh.email?.split('@')[0] || 'admin',
              email: fresh.email || '',
              role: fresh.role || 'admin',
              permissions: fresh.permissions || [],
            };
            localStorage.setItem('korenet_admin_token', fresh.token);
            localStorage.setItem('korenet_admin_user', JSON.stringify(freshUser));
            setAuthState({ isAuthenticated: true, user: freshUser, token: fresh.token });
            return;
          }
        }
        const token = localStorage.getItem('korenet_admin_token');
        const userData = localStorage.getItem('korenet_admin_user');
        if (token && userData) {
          setAuthState({
            isAuthenticated: true,
            user: JSON.parse(userData),
            token
          });
          return;
        }
        // No valid session and no cached credentials — login required.
      } catch {
        // Password login or explicit M365 sign-in required
      } finally {
        setAuthBootstrapping(false);
      }
    };

    bootstrapAuth();
  }, []);

  const defaultAuthenticatedPath = getPortalIdentity().defaultAuthenticatedPath;

  useEffect(() => {
    if (!authState.isAuthenticated || !authState.token) return;

    const apiBaseUrl = API_BASE_URL;
    const connection = new HubConnectionBuilder()
      .withUrl(`${apiBaseUrl}/hubs/admin`, {
        accessTokenFactory: () => authState.token!,
      })
      .withAutomaticReconnect()
      .configureLogging(LogLevel.Warning)
      .build();

    connection.on('NotificationUpdate', (dashboardId: string, count: number) => {
      setNotifications(prev => ({ ...prev, [dashboardId]: count }));
    });

    connection.on('SystemAlert', (dashboardId: string) => {
      setNotifications(prev => ({ ...prev, [dashboardId]: (prev[dashboardId] ?? 0) + 1 }));
    });

    connection.on('HealthChange', (dashboardId: string, healthy: boolean) => {
      if (!healthy) {
        setNotifications(prev => ({ ...prev, [dashboardId]: (prev[dashboardId] ?? 0) + 1 }));
      }
    });

    connection.onreconnecting(() => setSignalRStatus('connecting'));
    connection.onreconnected(() => setSignalRStatus('connected'));
    connection.onclose(() => setSignalRStatus('disconnected'));

    setSignalRStatus('connecting');
    connection.start()
      .then(() => setSignalRStatus('connected'))
      .catch(err => { console.error('SignalR connection failed:', err); setSignalRStatus('disconnected'); });
    signalRRef.current = connection;

    return () => {
      connection.stop().catch(() => {});
      signalRRef.current = null;
      setSignalRStatus('disconnected');
    };
  }, [authState.isAuthenticated, authState.token]);

  const handleLogin = async (credentials: { username: string; password: string }) => {
    const apiBaseUrl = API_BASE_URL;
    
    try {
      const response = await fetch(`${apiBaseUrl}/api/auth/login`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          username: credentials.username,
          password: credentials.password,
        }),
      });

      if (!response.ok) {
        const errorData = await response.json().catch(() => ({}));
        throw new Error(errorData.message || `Authentication failed: ${response.status}`);
      }

      const authResponse = await response.json();
      
      const user: User = {
        id: authResponse.userId || authResponse.id,
        username: authResponse.username || credentials.username,
        email: authResponse.email || `${credentials.username}@korenet.cloud`,
        role: authResponse.role || 'user',
        permissions: authResponse.permissions || [],
        koreId: authResponse.koreId,
        vipAddress: authResponse.vipAddress
      };

      const token = authResponse.token || authResponse.accessToken;
      
      if (!token) {
        throw new Error('No authentication token received from server');
      }

      localStorage.setItem('korenet_admin_token', token);
      localStorage.setItem('korenet_admin_user', JSON.stringify(user));

      setAuthState({
        isAuthenticated: true,
        user: user,
        token: token
      });

      setLastUserAction('User logged in successfully');
      return { success: true };
    } catch (error) {
      console.error('Login failed:', error);
      const errorMessage = error instanceof Error ? error.message : 'Authentication failed';
      return { success: false, error: errorMessage };
    }
  };

  const handleLogout = () => {
    localStorage.removeItem('korenet_admin_token');
    localStorage.removeItem('korenet_admin_user');
    setAuthState({
      isAuthenticated: false,
      user: null,
      token: null
    });
    setLastUserAction('User logged out');
    window.location.href = '/auth/logout';
  };

  const handleAISuggestion = async (suggestion: string) => {
    console.log(`AI Suggestion for ${currentPage}:`, suggestion);
    setLastUserAction(`AI suggested: ${suggestion}`);
  };

  const updateUserAction = (action: string) => {
    setLastUserAction(action);
  };

  if (authBootstrapping) {
    return (
      <div className="login-page">
        <div className="login-container">
          <p>Checking Microsoft 365 session…</p>
        </div>
      </div>
    );
  }

  if (!authState.isAuthenticated) {
    return (
      <Router>
        <Routes>
          <Route path="/login" element={<LoginPage onLogin={handleLogin} />} />
          <Route path="/" element={<LandingPage />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </Router>
    );
  }

  return (
    <Router>
      <div className="admin-app">
        <a className="portal-skip-link" href="#portal-main">Skip to main content</a>
        <Navigation 
          onPageChange={setCurrentPage}
          user={authState.user!}
          onLogout={handleLogout}
          notifications={notifications}
          signalRStatus={signalRStatus}
        />
        
        <EmbeddedAIAssistant 
          pageContext={currentPage}
          userAction={lastUserAction}
          onSuggestionApplied={handleAISuggestion}
          user={authState.user!}
        />
        
        <main className="admin-main-content" id="portal-main" tabIndex={-1}>
          <Routes>
            <Route 
              path="/dashboard" 
              element={
                <AdminDashboard 
                  user={authState.user!}
                  onUserAction={updateUserAction}
                />
              } 
            />
            <Route 
              path="/users" 
              element={
                <UserManagement 
                  user={authState.user!}
                  onUserAction={updateUserAction}
                />
              } 
            />
            <Route 
              path="/security" 
              element={
                <SecurityRights 
                  user={authState.user!}
                  onUserAction={updateUserAction}
                />
              } 
            />
            <Route 
              path="/monitoring" 
              element={
                <SystemMonitoring 
                  user={authState.user!}
                  onUserAction={updateUserAction}
                />
              } 
            />
            <Route 
              path="/approvals-console" 
              element={
                <TransferApprovalDashboard 
                  user={authState.user!}
                  token={authState.token!}
                  onUserAction={updateUserAction}
                />
              } 
            />
            <Route
              path="/escrow-signoff"
              element={
                <ErrorBoundary>
                  <EscrowSignOffPanel
                    user={authState.user!}
                    token={authState.token!}
                  />
                </ErrorBoundary>
              }
            />
            <Route
              path="/instrument-searchability"
              element={
                <InstrumentSearchability
                  user={authState.user!}
                  token={authState.token!}
                  onUserAction={updateUserAction}
                />
              }
            />
            {dashboards.map(dashboard => (
              <Route
                key={dashboard.id}
                path={dashboard.path}
                element={
                  <ErrorBoundary>
                    {dashboard.useHub ? (
                      dashboard.id === 'payments' ? (
                        <PaymentsHub user={authState.user!} token={authState.token} />
                      ) : dashboard.id === 'treasury' ? (
                        <TreasuryHub user={authState.user!} token={authState.token} />
                      ) :                       dashboard.id === 'ops' ? (
                        <OpsHub user={authState.user!} />
                      ) : dashboard.id === 'approvals' ? (
                        <ApprovalsHub user={authState.user!} token={authState.token!} />
                      ) : dashboard.id === 'onboarding-bundles' ? (
                        <OnboardingBundleDashboard />
                      ) : dashboard.id === 'certification' ? (
                        <OmegaCertificationMatrix
                          user={authState.user!}
                          token={authState.token}
                          onUserAction={updateUserAction}
                        />
                      ) : (
                        <DashboardEmbed 
                          url={dashboard.url} 
                          title={`${dashboard.label} Dashboard`}
                          dashboardId={dashboard.id}
                          token={authState.token}
                          requiresAuth={dashboard.requiresAuth}
                        />
                      )
                    ) : (
                      <DashboardEmbed 
                        url={dashboard.url} 
                        title={`${dashboard.label} Dashboard`}
                        dashboardId={dashboard.id}
                        token={authState.token}
                        requiresAuth={dashboard.requiresAuth}
                      />
                    )}
                  </ErrorBoundary>
                }
              />
            ))}
            <Route path="/" element={<Navigate to={defaultAuthenticatedPath} replace />} />
          </Routes>
        </main>
      </div>
    </Router>
  );
};

export default App;
