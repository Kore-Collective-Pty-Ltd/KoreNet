import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import VIPLogin from './components/VIPLogin';
import VaultManagement from './components/VaultManagement';
import UserProfile from './components/UserProfile';
import PersonaManagement from './components/PersonaManagement';
import ChatInterface from './components/ChatInterface';
import ProofOfReserves from './components/ProofOfReserves';
import BondManagement from './components/BondManagement';
import PaymentsManagement from './components/PaymentsManagement';
import TransactionHistory from './components/TransactionHistory';
import './App.css';

interface User {
  email: string;
  username: string;
  token: string;
  isVIP: boolean;
  permissions: string[];
}

function App() {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('vip_token');
    const userData = localStorage.getItem('vip_user');
    
    if (token && userData) {
      try {
        const parsedUser = JSON.parse(userData);
        setUser({ ...parsedUser, token });
      } catch (error) {
        console.error('Error parsing stored user data:', error);
        localStorage.removeItem('vip_token');
        localStorage.removeItem('vip_user');
      }
    }
    setLoading(false);
  }, []);

  const handleLogin = (userData: User) => {
    setUser(userData);
    localStorage.setItem('vip_token', userData.token);
    localStorage.setItem('vip_user', JSON.stringify({
      email: userData.email,
      username: userData.username,
      isVIP: userData.isVIP,
      permissions: userData.permissions
    }));
  };

  const handleLogout = () => {
    setUser(null);
    localStorage.removeItem('vip_token');
    localStorage.removeItem('vip_user');
  };

  if (loading) {
    return (
      <div className="loading-container">
        <div className="loading-spinner"></div>
        <p>Loading KoreNet VIP Portal...</p>
      </div>
    );
  }

  return (
    <Router>
      <div className="App">
        <header className="app-header">
          <div className="header-content">
            <h1>KoreNet VIP Portal</h1>
            {user && (
              <nav className="main-nav">
                <a href="/bonds" className="nav-link">Bonds</a>
                <a href="/payments" className="nav-link">Payments</a>
                <a href="/transactions" className="nav-link">Transactions</a>
                <a href="/vault-management" className="nav-link">Vaults</a>
                <a href="/chat" className="nav-link">Chat</a>
                <a href="/profile" className="nav-link">Profile</a>
              </nav>
            )}
            {user && (
              <div className="user-info">
                <span>Welcome, {user.username}</span>
                <button onClick={handleLogout} className="logout-btn">
                  Logout
                </button>
              </div>
            )}
          </div>
        </header>

        <main className="app-main">
          <Routes>
            <Route 
              path="/login" 
              element={
                user ? <Navigate to="/bonds" /> : <VIPLogin onLogin={handleLogin} />
              } 
            />
            <Route 
              path="/bonds" 
              element={
                user ? <BondManagement user={user} /> : <Navigate to="/login" />
              } 
            />
            <Route 
              path="/payments" 
              element={
                user ? <PaymentsManagement user={user} /> : <Navigate to="/login" />
              } 
            />
            <Route 
              path="/transactions" 
              element={
                user ? <TransactionHistory user={user} /> : <Navigate to="/login" />
              } 
            />
            <Route 
              path="/vault-management" 
              element={
                user ? <VaultManagement user={user} /> : <Navigate to="/login" />
              } 
            />
            <Route 
              path="/proof-of-reserves" 
              element={<ProofOfReserves />} 
            />
            <Route 
              path="/profile" 
              element={
                user ? <UserProfile user={user} /> : <Navigate to="/login" />
              } 
            />
            <Route 
              path="/personas" 
              element={
                user ? <PersonaManagement user={user} /> : <Navigate to="/login" />
              } 
            />
            <Route 
              path="/chat" 
              element={
                user ? <ChatInterface user={user} /> : <Navigate to="/login" />
              } 
            />
            <Route 
              path="/" 
              element={<Navigate to={user ? "/bonds" : "/login"} />} 
            />
          </Routes>
        </main>
      </div>
    </Router>
  );
}

export default App;
