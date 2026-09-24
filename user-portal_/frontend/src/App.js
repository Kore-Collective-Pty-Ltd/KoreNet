import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider, createTheme } from '@mui/material/styles';
import CssBaseline from '@mui/material/CssBaseline';
import { PublicClientApplication } from '@azure/msal-browser';
import { MsalProvider } from '@azure/msal-react';
import Login from './components/Login';
import Dashboard from './components/Dashboard';
import WelcomePackList from './components/WelcomePackList';
import AdminPanel from './components/AdminPanel';
import DragonCrownPortal from './components/DragonCrownPortal';
import AuthCallback from './components/AuthCallback';
import { jwtDecode } from 'jwt-decode';
import { msalConfig } from './msalConfig';

const theme = createTheme({
  palette: {
    primary: {
      main: '#1976d2',
    },
    secondary: {
      main: '#dc004e',
    },
  },
});

const msalInstance = new PublicClientApplication(msalConfig);

function App() {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem('korenet_token');
    if (token) {
      try {
        const decoded = jwtDecode(token);
        if (decoded.exp * 1000 > Date.now()) {
          setUser(decoded);
        } else {
          localStorage.removeItem('korenet_token');
        }
      } catch (error) {
        console.error('Invalid token:', error);
        localStorage.removeItem('korenet_token');
      }
    }
    setLoading(false);
  }, []);

  const handleLogin = (token) => {
    localStorage.setItem('korenet_token', token);
    const decoded = jwtDecode(token);
    setUser(decoded);
  };

  const handleLogout = () => {
    localStorage.removeItem('korenet_token');
    setUser(null);
  };

  if (loading) {
    return <div>Loading...</div>;
  }

  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <MsalProvider instance={msalInstance}>
        <Router>
          <Routes>
            <Route
              path="/auth/callback"
              element={<AuthCallback onLogin={handleLogin} />}
            />
            <Route 
              path="/login" 
              element={user ? <Navigate to="/dashboard" /> : <Login onLogin={handleLogin} />} 
            />
            <Route 
              path="/dashboard" 
              element={user ? <Dashboard user={user} onLogout={handleLogout} /> : <Navigate to="/login" />} 
            />
            <Route 
              path="/welcome-packs" 
              element={user ? <WelcomePackList user={user} onLogout={handleLogout} /> : <Navigate to="/login" />} 
            />
            <Route 
              path="/dragon-crown" 
              element={user ? <DragonCrownPortal user={user} onLogout={handleLogout} /> : <Navigate to="/login" />} 
            />
            <Route 
              path="/admin" 
              element={user && user.role === 'superadmin' ? <AdminPanel user={user} onLogout={handleLogout} /> : <Navigate to="/dashboard" />} 
            />
            <Route path="/" element={<Navigate to="/dashboard" />} />
          </Routes>
        </Router>
      </MsalProvider>
    </ThemeProvider>
  );
}

export default App;
