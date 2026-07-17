import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { VaultManagementDashboard } from './components/VaultManagementDashboard';
import { TacticalVaultDashboard } from './components/TacticalVaultDashboard';
import { AutoboxxDashboard } from './components/AutoboxxDashboard';
import { EmbeddedAIAssistant } from './components/EmbeddedAIAssistant';
import { Navigation } from './components/Navigation';
import './App.css';

interface AIModels {
  'gpt-4o': { maxTokens: 128000; inputTokens: 128000 };
  'gpt-4o-mini': { maxTokens: 16384; inputTokens: 128000 };
  'claude-3-5-sonnet': { maxTokens: 8192; inputTokens: 200000 };
  'claude-3-opus': { maxTokens: 4096; inputTokens: 200000 };
  'gemini-1.5-pro': { maxTokens: 8192; inputTokens: 2097152 };
  'gemini-1.5-flash': { maxTokens: 8192; inputTokens: 1048576 };
  'o1-preview': { maxTokens: 32768; inputTokens: 128000 };
  'o1-mini': { maxTokens: 65536; inputTokens: 128000 };
}

const App: React.FC = () => {
  const [currentPage, setCurrentPage] = useState('vault-management');
  const [lastUserAction, setLastUserAction] = useState('');
  const [aiModels] = useState<AIModels>({
    'gpt-4o': { maxTokens: 128000, inputTokens: 128000 },
    'gpt-4o-mini': { maxTokens: 16384, inputTokens: 128000 },
    'claude-3-5-sonnet': { maxTokens: 8192, inputTokens: 200000 },
    'claude-3-opus': { maxTokens: 4096, inputTokens: 200000 },
    'gemini-1.5-pro': { maxTokens: 8192, inputTokens: 2097152 },
    'gemini-1.5-flash': { maxTokens: 8192, inputTokens: 1048576 },
    'o1-preview': { maxTokens: 32768, inputTokens: 128000 },
    'o1-mini': { maxTokens: 65536, inputTokens: 128000 }
  });

  const handleAISuggestion = async (suggestion: string) => {
    console.log(`AI Suggestion for ${currentPage}:`, suggestion);
    setLastUserAction(`AI suggested: ${suggestion}`);
  };

  const updateUserAction = (action: string) => {
    setLastUserAction(action);
  };

  useEffect(() => {
    const path = window.location.pathname;
    if (path.includes('tactical')) {
      setCurrentPage('tactical-vault');
    } else if (path.includes('autoboxx')) {
      setCurrentPage('autoboxx');
    } else {
      setCurrentPage('vault-management');
    }
  }, []);

  return (
    <Router>
      <div className="app">
        <Navigation currentPage={currentPage} onPageChange={setCurrentPage} />
        
        <EmbeddedAIAssistant 
          pageContext={currentPage}
          userAction={lastUserAction}
          onSuggestionApplied={handleAISuggestion}
          availableModels={Object.keys(aiModels)}
          modelConfigurations={aiModels}
        />
        
        <main className="main-content">
          <Routes>
            <Route 
              path="/vault-management" 
              element={
                <VaultManagementDashboard 
                  onUserAction={updateUserAction}
                  aiModels={aiModels}
                />
              } 
            />
            <Route 
              path="/tactical-vault" 
              element={
                <TacticalVaultDashboard 
                  onUserAction={updateUserAction}
                  aiModels={aiModels}
                />
              } 
            />
            <Route 
              path="/autoboxx" 
              element={
                <AutoboxxDashboard 
                  onUserAction={updateUserAction}
                  aiModels={aiModels}
                />
              } 
            />
            <Route path="/" element={<Navigate to="/vault-management" replace />} />
          </Routes>
        </main>
      </div>
    </Router>
  );
};

export default App;
