import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';

type ProbeState = 'checking' | 'available' | 'degraded';

interface PlatformProbe {
  state: ProbeState;
  detail: string;
}

type OperationalPanel = {
  id: string;
  label: string;
  domain: string;
  description: string;
  source: string;
  href?: string;
};

const AGGREGATES = [
  { code: 'M0', label: 'Physical currency and central-bank money' },
  { code: 'M1', label: 'M0 plus immediately accessible deposits' },
  { code: 'M2', label: 'M1 plus near-money deposits' },
  { code: 'M3', label: 'M2 plus broader institutional deposits' },
  { code: 'M4', label: 'Broad liquidity and market instruments' },
] as const;

const OPERATIONAL_PANELS: OperationalPanel[] = [
  { id: 'markets', label: 'Markets', domain: 'Trading', description: 'Market data and instrument discovery.', source: 'Trading Platform', href: 'https://trading.korenet.cloud' },
  { id: 'signals', label: 'Signals', domain: 'Observability', description: 'Verified operational and market signal records.', source: 'Source not connected' },
  { id: 'trunks', label: 'Trunks', domain: 'Connectivity', description: 'Read-only transport and route health.', source: 'Source not connected' },
  { id: 'lights', label: 'Lights', domain: 'Observability', description: 'Service-state indicators derived from verified health evidence.', source: 'Source not connected' },
  { id: 'modes', label: 'Modes', domain: 'Operations', description: 'Workspace modes and governed operating posture.', source: 'KCM1 policy surface' },
  { id: 'supernodes', label: 'Supernodes', domain: 'Network', description: 'Read-only supernode topology and availability.', source: 'Source not connected' },
  { id: 'minting', label: 'Minting', domain: 'Issuance', description: 'Maker-checker mint proposal intake.', source: 'Approvals service', href: '/issuance-controls' },
  { id: 'tokenization', label: 'Tokenization', domain: 'Issuance', description: 'Asset tokenization proposal intake.', source: 'Approvals service', href: '/issuance-controls' },
  { id: 'bonds', label: 'Bonds', domain: 'Capital markets', description: 'Bond lifecycle and inventory workspace.', source: 'Universal Portal', href: '/bonds' },
  { id: 'payments', label: 'Payments', domain: 'Payments', description: 'Authenticated payment operations workspace.', source: 'Universal Portal', href: '/payments' },
  { id: 'approvals', label: 'Approvals', domain: 'Governance', description: 'Human review, maker-checker and audit records.', source: 'Approvals service', href: 'https://approvals.korenet.cloud' },
];

const Kcm1OperationsDashboard: React.FC = () => {
  const [platform, setPlatform] = useState<PlatformProbe>({
    state: 'checking',
    detail: 'Checking the KCM1 platform health contract',
  });
  const [orchestrator, setOrchestrator] = useState<PlatformProbe>({
    state: 'checking',
    detail: 'Checking the Unify orchestration contract',
  });

  useEffect(() => {
    const controller = new AbortController();

    fetch('/health', { signal: controller.signal })
      .then(async (response) => {
        const body = (await response.text()).trim().toLowerCase();
        if (response.ok && body.includes('healthy')) {
          setPlatform({ state: 'available', detail: 'KCM1 frontend health verified' });
          return;
        }
        setPlatform({ state: 'degraded', detail: `Health contract returned HTTP ${response.status}` });
      })
      .catch((error: Error) => {
        if (error.name !== 'AbortError') {
          setPlatform({ state: 'degraded', detail: 'KCM1 health evidence is unavailable' });
        }
      });

    fetch('/api/unify/health', { signal: controller.signal })
      .then(async (response) => {
        const body = (await response.text()).trim().toLowerCase();
        if (response.ok && body.includes('healthy')) {
          setOrchestrator({ state: 'available', detail: 'Unify accounts orchestrator verified' });
          return;
        }
        setOrchestrator({ state: 'degraded', detail: `Unify returned HTTP ${response.status}` });
      })
      .catch((error: Error) => {
        if (error.name !== 'AbortError') {
          setOrchestrator({ state: 'degraded', detail: 'Unify orchestration evidence is unavailable' });
        }
      });

    return () => controller.abort();
  }, []);

  return (
    <div className="kcm1-dashboard">
      <section className="kcm1-intro" aria-labelledby="kcm1-overview-title">
        <div>
          <span className="kcm1-section-label">Command overview</span>
          <h2 id="kcm1-overview-title">Monetary operations, treasury and workforce control</h2>
          <p>
            One operational view for source-backed monetary aggregates, digital-asset infrastructure,
            controlled issuance proposals and payroll readiness.
          </p>
        </div>
        <div className="kcm1-state-stack">
          <div className={`kcm1-platform-state ${platform.state}`}>
            <span>KCM1 {platform.state === 'available' ? 'AVAILABLE' : platform.state.toUpperCase()}</span>
            <strong>{platform.detail}</strong>
          </div>
          <div className={`kcm1-platform-state ${orchestrator.state}`}>
            <span>UNIFY {orchestrator.state === 'available' ? 'AVAILABLE' : orchestrator.state.toUpperCase()}</span>
            <strong>{orchestrator.detail}</strong>
          </div>
        </div>
      </section>

      <section className="kcm1-workspaces" aria-label="KCM1 workspaces">
        <Link className="kcm1-workspace primary" to="/monetary-aggregates">
          <span>Monetary intelligence</span>
          <strong>M0-M4 aggregate register</strong>
          <small>Source status and reporting coverage</small>
        </Link>
        <a className="kcm1-workspace" href="https://cryptohost.korenet.cloud">
          <span>Digital assets</span>
          <strong>CryptoHost operations</strong>
          <small>Chains, custody and service evidence</small>
        </a>
        <a className="kcm1-workspace" href="https://treasury.korenet.cloud">
          <span>Treasury</span>
          <strong>Liquidity and positions</strong>
          <small>Source-backed treasury workbench</small>
        </a>
        <Link className="kcm1-workspace" to="/issuance-controls">
          <span>Controlled issuance</span>
          <strong>Mint, burn and tokenization</strong>
          <small>Maker-checker proposal intake</small>
        </Link>
        <Link className="kcm1-workspace" to="/payroll-readiness">
          <span>Workforce</span>
          <strong>Payroll readiness</strong>
          <small>Dependencies, records and evidence</small>
        </Link>
        <a className="kcm1-workspace" href="https://approvals.korenet.cloud">
          <span>Governance</span>
          <strong>Approvals and audit</strong>
          <small>Human RBAC and four-eyes review</small>
        </a>
        <Link className="kcm1-workspace primary" to="/apex-operations">
          <span>Apex Elite</span>
          <strong>Signals, trunks and lights</strong>
          <small>Modes, supernodes, bonds and payments</small>
        </Link>
      </section>

      <section className="kcm1-panel" aria-labelledby="aggregate-coverage-title">
        <div className="kcm1-panel-heading">
          <div>
            <span className="kcm1-section-label">Reporting coverage</span>
            <h3 id="aggregate-coverage-title">Monetary aggregates</h3>
          </div>
          <Link to="/monetary-aggregates">Open register</Link>
        </div>
        <div className="kcm1-aggregate-strip">
          {AGGREGATES.map((aggregate) => (
            <article key={aggregate.code}>
              <strong>{aggregate.code}</strong>
              <span>NOT PROVIDED</span>
              <small>{aggregate.label}</small>
            </article>
          ))}
        </div>
        <p className="kcm1-source-note">
          No approved aggregate data source is connected to this frontend. Values remain undisclosed
          until a dated, attributable source is available.
        </p>
      </section>
    </div>
  );
};

export const Kcm1MonetaryAggregates: React.FC = () => (
  <section className="kcm1-panel kcm1-detail-page">
    <span className="kcm1-section-label">Monetary intelligence</span>
    <h2>M0-M4 aggregate register</h2>
    <p>Coverage is reported separately from value. Missing observations are never represented as zero.</p>
    <div className="kcm1-aggregate-table" role="table" aria-label="M0 to M4 reporting coverage">
      {AGGREGATES.map((aggregate) => (
        <div role="row" key={aggregate.code}>
          <strong role="cell">{aggregate.code}</strong>
          <span role="cell">{aggregate.label}</span>
          <span role="cell" className="not-provided">NOT PROVIDED</span>
          <span role="cell">Source not connected</span>
        </div>
      ))}
    </div>
  </section>
);

export const Kcm1IssuanceControls: React.FC = () => (
  <section className="kcm1-panel kcm1-detail-page">
    <span className="kcm1-section-label">Controlled issuance</span>
    <h2>Mint, burn and tokenization proposals</h2>
    <p>
      KCM1 prepares requests for authenticated human review. It does not directly mint assets, create
      money, mutate a ledger or bypass maker-checker controls.
    </p>
    <div className="kcm1-control-grid">
      {['Digital asset mint', 'Digital asset burn', 'Asset tokenization', 'Monetary policy change'].map((title) => (
        <article key={title}>
          <strong>{title}</strong>
          <span>Approval workflow required</span>
          <a href="https://approvals.korenet.cloud">Open proposal intake</a>
        </article>
      ))}
    </div>
  </section>
);

export const Kcm1ApexOperations: React.FC = () => {
  const [selectedPanelId, setSelectedPanelId] = useState(OPERATIONAL_PANELS[0].id);
  const selectedPanel = OPERATIONAL_PANELS.find((panel) => panel.id === selectedPanelId)
    ?? OPERATIONAL_PANELS[0];

  return (
    <section className="kcm1-panel kcm1-detail-page" aria-labelledby="apex-operations-title">
      <span className="kcm1-section-label">Apex Elite operational catalogue</span>
      <h2 id="apex-operations-title">Trading, capital markets and network command surfaces</h2>
      <p>
        Each workspace keeps its evidence boundary explicit. Unconnected signals, trunks and lights are
        reported as unavailable rather than represented as healthy or empty.
      </p>
      <div className="kcm1-operation-layout">
        <div className="kcm1-operation-tabs" role="tablist" aria-label="KCM1 operational panels">
          {OPERATIONAL_PANELS.map((panel) => (
            <button
              key={panel.id}
              type="button"
              role="tab"
              aria-selected={panel.id === selectedPanel.id}
              className={panel.id === selectedPanel.id ? 'active' : ''}
              onClick={() => setSelectedPanelId(panel.id)}
            >
              <span>{panel.domain}</span>{panel.label}
            </button>
          ))}
        </div>
        <article className="kcm1-operation-detail" role="tabpanel">
          <span className="kcm1-section-label">{selectedPanel.domain}</span>
          <h3>{selectedPanel.label}</h3>
          <p>{selectedPanel.description}</p>
          <dl>
            <div><dt>Evidence source</dt><dd>{selectedPanel.source}</dd></div>
            <div><dt>Current state</dt><dd>{selectedPanel.source === 'Source not connected' ? 'UNAVAILABLE' : 'DISCOVERABLE'}</dd></div>
          </dl>
          {selectedPanel.href && (
            selectedPanel.href.startsWith('/')
              ? <Link to={selectedPanel.href}>Open {selectedPanel.label}</Link>
              : <a href={selectedPanel.href}>Open {selectedPanel.label}</a>
          )}
        </article>
      </div>
    </section>
  );
};

export default Kcm1OperationsDashboard;