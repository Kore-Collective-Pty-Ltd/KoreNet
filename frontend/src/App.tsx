import React, { useState, useEffect } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './contexts/AuthContext';
import VIPLogin from './components/VIPLogin';
import VaultManagement from './components/VaultManagement';
import UserProfile from './components/UserProfile';
import PersonaManagement from './components/PersonaManagement';
import ChatInterface from './components/ChatInterface';
import ProofOfReserves from './components/ProofOfReserves';
import BondManagement from './components/BondManagement';
import PaymentsManagement from './components/PaymentsManagement';
import TransactionHistory from './components/TransactionHistory';
import OrchestratorDashboard from './components/OrchestratorDashboard';
import AIFoundryDashboard from './components/AIFoundryDashboard';
import AccountProperties from './components/AccountProperties';
import UnifiedAccountsManagement from './components/UnifiedAccountsManagement';
import NcdManagement from './components/NcdManagement';
import JPMorganTreasuryBlackscreen from './components/JPMorganTreasuryBlackscreen';
import InternationalReceptorsDashboard from './components/InternationalReceptorsDashboard';
import InternationalSwiftTransfer from './components/InternationalSwiftTransfer';
import BankOnboardingAdmin from './components/BankOnboardingAdmin';
import CorePlatformDashboard from './components/CorePlatformDashboard';
import PlaybookViewer from './components/PlaybookViewer';
import PartnerIntegrationAdmin from './components/PartnerIntegrationAdmin';
import GovernanceDashboard from './components/GovernanceDashboard';
import EntityIntegrationAdmin from './components/EntityIntegrationAdmin';
import BankOnboardingPortal from './components/BankOnboardingPortal';
import InvestecPaymentBluescreen from './components/InvestecPaymentBluescreen';
import InvestecPaymentWhitescreen from './components/InvestecPaymentWhitescreen';
import InvestecPaymentYellowscreen from './components/InvestecPaymentYellowscreen';
import InvestecPaymentBlackscreen from './components/InvestecPaymentBlackscreen';
import InvestecCov202Screen from './components/InvestecCov202Screen';
import PayrollReadinessDashboard from './components/PayrollReadinessDashboard';
import CardsPanel from './components/CardsPanel';
import TreasuryFundsPanel from './components/TreasuryFundsPanel';
import Kcm1OperationsDashboard, {
  Kcm1ApexOperations,
  Kcm1IssuanceControls,
  Kcm1MonetaryAggregates,
} from './components/Kcm1OperationsDashboard';
import './App.css';
import omega7777Profile from './omega7777-profile';

function AppContent() {
  const { user, login, logout, isSuperAdmin } = useAuth();
  const [loading, setLoading] = useState(true);
  const isKcm1Portal =
    process.env.REACT_APP_PORTAL_VARIANT === 'kcm1'
    || window.location.hostname.toLowerCase() === 'kcm1.korenet.cloud';

  useEffect(() => {
    setLoading(false);
    if (isKcm1Portal) {
      document.title = 'KCM1 | Monetary Operations Platform';
      document
        .querySelector('meta[name="description"]')
        ?.setAttribute(
          'content',
          'KCM1 monetary operations, treasury, digital assets, controlled issuance and payroll readiness.'
        );
    }
  }, [isKcm1Portal]);

  if (loading) {
    return (
      <div className="loading-container">
        <div className="loading-spinner"></div>
        <p>Loading {isKcm1Portal ? 'KCM1 Operational Platform' : 'KoreNet Universal Portal'}...</p>
      </div>
    );
  }

  if (isKcm1Portal) {
    return (
      <div className="App kcm1-app">
        <header className="app-header kcm1-header">
          <div className="header-content kcm1-header-content">
            <div>
              <span className="kcm1-eyebrow">Internal operational platform</span>
              <h1>KCM1</h1>
            </div>
            <nav className="main-nav kcm1-nav" aria-label="KCM1 navigation">
              <a href="/" className="nav-link">Overview</a>
              <a href="/monetary-aggregates" className="nav-link">M0-M4</a>
              <a href="/treasury-funds" className="nav-link">Funds Alignment</a>
              <a href="/issuance-controls" className="nav-link">Issuance</a>
              <a href="/cards" className="nav-link">Cards</a>
              <a href="/apex-operations" className="nav-link">Apex Operations</a>
              <a href="/payroll-readiness" className="nav-link">Payroll</a>
            </nav>
          </div>
        </header>

        <main className="app-main kcm1-main">
          <details data-omega-estate-profile="omega-supreme-estate-v1" style={{margin:"12px 0",padding:"10px 14px",border:"1px solid #b89352",borderRadius:8,background:"#111827",color:"#f0e8d8",lineHeight:1.5,fontSize:13,maxWidth:"100%",overflowWrap:"anywhere"}}><summary style={{cursor:"pointer",color:"#e6c487",fontWeight:650}}>Omega Supreme Quantum Nexus Totality / OmniFinal / Infinity Prime+++ — target profile</summary><p style={{margin:"8px 0"}}>Omega111 Apex Elite Supreme Totality · Omega777 Full Master Sovereign · Primeval Grandmaster · Omega Supreme Quantum Nexus Totality · OmniFinal</p><p style={{margin:"8px 0"}}>OneKore · KoreOne · Passport · Symbolic · Universal · Omniversal · World Expert · Advanced Enterprise · Eternal Supreme Celestial Quantum Transcendental</p><p style={{margin:"8px 0"}}>Assurance focus: Resolve competing source ownership; preserve CRM and operational platform access.</p><p style={{margin:"8px 0"}}>Configured design scope only. GAPA, KIP, PCI DSS, ISO 27001, MQSGA and Full Sovereign Certified: not assessed. GT-0: gated target, not verified. Runtime, authority and finality require independent evidence.</p></details>
          <Routes>
            <Route path="/" element={<Kcm1OperationsDashboard />} />
            <Route path="/monetary-aggregates" element={<Kcm1MonetaryAggregates />} />
            <Route path="/treasury-funds" element={<TreasuryFundsPanel />} />
            <Route path="/issuance-controls" element={<Kcm1IssuanceControls />} />
            <Route path="/cards" element={<CardsPanel />} />
            <Route path="/apex-operations" element={<Kcm1ApexOperations />} />
            <Route path="/payroll-readiness" element={<PayrollReadinessDashboard />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </main>
      </div>
    );
  }

  return (
    <div className="App">
      <header className="app-header">
        <div className="header-content">
          <h1>KoreNet Universal Portal</h1>
          {user && (
            <nav className="main-nav">
              <a href="/orchestrator" className="nav-link">🎛️ Orchestrator</a>
              <a href="/ai-foundry" className="nav-link">🤖 AI Foundry</a>
              <a href="/bonds" className="nav-link">Bonds</a>
              <a href="/payments" className="nav-link">Payments</a>
              <a href="/transactions" className="nav-link">Transactions</a>
              <a href="/vault-management" className="nav-link">Vaults</a>
              <a href="/ncds" className="nav-link">NCDs</a>
              {isSuperAdmin && (
                <a href="/personas" className="nav-link">AI Personas</a>
              )}
              <a href="/accounts" className="nav-link">Accounts</a>
              <a href="/account-properties" className="nav-link">Account Properties</a>
              <a href="/jpm-treasury" className="nav-link">JPM Treasury</a>
              <a href="/international-receptors" className="nav-link">IRR</a>
              <a href="/swift-transfer" className="nav-link">SWIFT</a>
              <a href="/bank-onboarding" className="nav-link">Bank Onboarding</a>
              <a href="/core-platform" className="nav-link">Core Platform</a>
              <a href="/partner-integration" className="nav-link">Partners</a>
              <a href="/playbook" className="nav-link">Playbook</a>
              <a href="/entity-integration" className="nav-link">Entities</a>
              <a href="/governance" className="nav-link">Governance</a>
              <a href="/bank-onboarding-enhanced" className="nav-link">Enhanced Onboarding</a>
              <a href="/investec-blue" className="nav-link">Investec Blue</a>
              <a href="/investec-white" className="nav-link">Investec White</a>
              <a href="/investec-yellow" className="nav-link">Investec Yellow</a>
              <a href="/investec-black" className="nav-link">Investec Black</a>
              <a href="/investec-cov202-blue" className="nav-link">COV202 Blue</a>
              <a href="/investec-cov202-white" className="nav-link">COV202 White</a>
              <a href="/investec-cov202-yellow" className="nav-link">COV202 Yellow</a>
              <a href="/investec-cov202-black" className="nav-link">COV202 Black</a>
              <a href="/chat" className="nav-link">Chat</a>
              <a href="/payroll-readiness" className="nav-link">Payroll Readiness</a>
              <a href="/profile" className="nav-link">Profile</a>
            </nav>
          )}
          {user && (
            <div className="user-info">
              <span>Welcome, {user.username}</span>
              {isSuperAdmin && <span className="role-badge superadmin">SUPERADMIN</span>}
              <button onClick={logout} className="logout-btn">
                Logout
              </button>
            </div>
          )}
        </div>
      </header>

      <main className="app-main">
        {user && (<details data-omega-estate-profile="omega-supreme-estate-v1" style={{margin:"12px 0",padding:"12px",border:"1px solid #b89352",borderRadius:8,background:"#111827",color:"#f0e8d8",overflowWrap:"anywhere"}}><summary>{omega7777Profile.base.displayName} / {omega7777Profile.expanded.displayName} — target profile</summary><p>Configured target only. Certification, access, deployment and runtime not verified.</p>{omega7777Profile.base.groups.map(group=><details key={group.id}><summary>{group.displayName} ({group.members.length})</summary><p>{group.members.join(' · ')}</p></details>)}<details><summary>{omega7777Profile.expanded.displayName} acceptance targets</summary><ul>{omega7777Profile.expanded.targets.map(target=><li key={target.id}>{target.name}: {target.state} — {target.evidence}</li>)}</ul></details></details>)}
        <Routes>
          <Route
            path="/login"
            element={
              user ? <Navigate to="/orchestrator" replace /> : <VIPLogin onLogin={login} />
            }
          />
          <Route
            path="/orchestrator"
            element={
              user ? <OrchestratorDashboard user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/ai-foundry"
            element={
              user ? <AIFoundryDashboard user={user} /> : <Navigate to="/login" />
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
            element={user ? <ProofOfReserves /> : <Navigate to="/login" />}
          />
          <Route
            path="/payroll-readiness"
            element={user ? <PayrollReadinessDashboard /> : <Navigate to="/login" />}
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
              user && isSuperAdmin ? <PersonaManagement user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/accounts"
            element={
              user ? <UnifiedAccountsManagement user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/account-properties"
            element={
              user ? <AccountProperties user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/ncds"
            element={
              user ? <NcdManagement user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/jpm-treasury"
            element={
              user ? <JPMorganTreasuryBlackscreen /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/chat"
            element={
              user ? <ChatInterface user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/international-receptors"
            element={
              user ? <InternationalReceptorsDashboard user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/swift-transfer"
            element={
              user ? <InternationalSwiftTransfer user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/bank-onboarding"
            element={
              user ? <BankOnboardingAdmin user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/core-platform"
            element={
              user ? <CorePlatformDashboard user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/partner-integration"
            element={
              user ? <PartnerIntegrationAdmin user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/playbook"
            element={
              user ? <PlaybookViewer user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/entity-integration"
            element={
              user ? <EntityIntegrationAdmin user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/bank-onboarding-enhanced"
            element={
              user ? <BankOnboardingPortal user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/governance"
            element={
              user ? <GovernanceDashboard user={user} /> : <Navigate to="/login" />
            }
          />
          <Route
            path="/investec-blue"
            element={user ? <InvestecPaymentBluescreen /> : <Navigate to="/login" />}
          />
          <Route
            path="/investec-white"
            element={user ? <InvestecPaymentWhitescreen /> : <Navigate to="/login" />}
          />
          <Route
            path="/investec-yellow"
            element={user ? <InvestecPaymentYellowscreen /> : <Navigate to="/login" />}
          />
          <Route
            path="/investec-black"
            element={user ? <InvestecPaymentBlackscreen /> : <Navigate to="/login" />}
          />
          <Route
            path="/investec-cov202-blue"
            element={user ? <InvestecCov202Screen theme="blue" /> : <Navigate to="/login" />}
          />
          <Route
            path="/investec-cov202-white"
            element={user ? <InvestecCov202Screen theme="white" /> : <Navigate to="/login" />}
          />
          <Route
            path="/investec-cov202-yellow"
            element={user ? <InvestecCov202Screen theme="yellow" /> : <Navigate to="/login" />}
          />
          <Route
            path="/investec-cov202-black"
            element={user ? <InvestecCov202Screen theme="black" /> : <Navigate to="/login" />}
          />
          <Route
            path="/"
            element={<Navigate to={user ? "/orchestrator" : "/login"} />}
          />
        </Routes>
      </main>
    </div>
  );
}

function App() {
  return (
    <AuthProvider>
      <Router>
        <AppContent />
      </Router>
    </AuthProvider>
  );
}

export default App;
