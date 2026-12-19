import React, { useState } from 'react';
import { Routes, Route, Navigate } from 'react-router-dom';
import { Box } from '@mui/material';
import Layout from './components/Layout';
import LoginPage from './pages/LoginPage';
import ProjectsPage from './pages/ProjectsPage';
import GraphExplorer from './pages/GraphExplorer';
import ScenarioBuilder from './pages/ScenarioBuilder';
import RunsPage from './pages/RunsPage';
import ScorecardPage from './pages/ScorecardPage';
import AlertsPage from './pages/AlertsPage';

function App() {
  const [token, setToken] = useState<string | null>(localStorage.getItem('essl_token'));

  const handleLogin = (newToken: string) => {
    localStorage.setItem('essl_token', newToken);
    setToken(newToken);
  };

  const handleLogout = () => {
    localStorage.removeItem('essl_token');
    setToken(null);
  };

  if (!token) {
    return <LoginPage onLogin={handleLogin} />;
  }

  return (
    <Layout onLogout={handleLogout}>
      <Routes>
        <Route path="/" element={<Navigate to="/projects" />} />
        <Route path="/projects" element={<ProjectsPage />} />
        <Route path="/graph" element={<GraphExplorer />} />
        <Route path="/scenarios" element={<ScenarioBuilder />} />
        <Route path="/runs" element={<RunsPage />} />
        <Route path="/scorecard" element={<ScorecardPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
      </Routes>
    </Layout>
  );
}

export default App;
