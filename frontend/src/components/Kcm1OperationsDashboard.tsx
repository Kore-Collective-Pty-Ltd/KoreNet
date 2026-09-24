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
  href?: string;
};

type TradingReadiness = {
  configuredPanels?: string[];
};

type DataSourceState = {
  id: string;
  name: string;
  domain: string;
  required: boolean;
  state: 'ACTIVE' | 'UNAVAILABLE';
  statusCode: number;
};

type MonetaryAggregateState = {
  code: string;
  state: string;
  valueProvided: boolean;
  sourceIds: string[];
};

type DataSourceCatalog = {
  observedAtUtc?: string;
  sources?: DataSourceState[];
  monetaryAggregates?: MonetaryAggregateState[];
  allRequiredActive?: boolean;
};

type ProjectInventory = {
  dataSources?: Array<{
    key: string;
    name: string;
    domain: string;
    screenUrl?: string;
    signals: Array<{ type: string; url: string }>;
  }>;
};

const AGGREGATES = [
  { code: 'M0', label: 'Physical currency and central-bank money' },
  { code: 'M1', label: 'M0 plus immediately accessible deposits' },
  { code: 'M2', label: 'M1 plus near-money deposits' },
  { code: 'M3', label: 'M2 plus broader institutional deposits' },
  { code: 'M4', label: 'Broad liquidity and market instruments' },
] as const;

const safeExternalUrl = (value?: string) => {
  if (!value) return undefined;
  try {
    const url = new URL(value);
    return ['http:', 'https:'].includes(url.protocol) ? url.toString() : undefined;
  } catch {
    return undefined;
  }
};

const OPERATIONAL_PANELS: OperationalPanel[] = [
  { id: 'data-sources', label: 'Data sources', domain: 'Observability', description: 'Live upstream and monitor source health from KCM2.' },
  { id: 'markets', label: 'Markets', domain: 'Trading', description: 'KoreOracle market summaries and instrument discovery.' },
  { id: 'signals', label: 'Signals', domain: 'Observability', description: 'Verified operational and market signal records.' },
  { id: 'trunks', label: 'Trunks', domain: 'Connectivity', description: 'Transport and route health evidence.' },
  { id: 'lights', label: 'Lights', domain: 'Observability', description: 'Service-state indicators derived from health evidence.' },
  { id: 'orders', label: 'Orders', domain: 'Trading', description: 'Authenticated order workspace records.' },
  { id: 'positions', label: 'Positions', domain: 'Portfolio', description: 'Source-backed position records.' },
  { id: 'risk', label: 'Risk', domain: 'Controls', description: 'Trading and portfolio risk evidence.' },
  { id: 'custody', label: 'Custody', domain: 'Assets', description: 'Custody inventory and control evidence.' },
  { id: 'tokenization', label: 'Tokenization', domain: 'Issuance', description: 'Asset tokenization proposal records.' },
  { id: 'mint-proposals', label: 'Mint proposals', domain: 'Issuance', description: 'Maker-checker mint proposal intake.' },
  { id: 'settlement', label: 'Settlement', domain: 'Post-trade', description: 'Settlement status and exception evidence.' },
  { id: 'audit', label: 'Audit', domain: 'Governance', description: 'Correlated trading audit records.' },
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
  const [catalog, setCatalog] = useState<DataSourceCatalog>({});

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

    fetch('/api/kcm2/data-sources', { signal: controller.signal })
      .then(async (response) => {
        const body = await response.json() as DataSourceCatalog;
        setCatalog(response.ok ? body : {});
      })
      .catch((error: Error) => {
        if (error.name !== 'AbortError') setCatalog({});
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
              <span>{catalog.monetaryAggregates?.find((item) => item.code === aggregate.code)?.state ?? 'NOT PROVIDED'}</span>
              <small>{aggregate.label}</small>
            </article>
          ))}
        </div>
        <p className="kcm1-source-note">
          {catalog.sources?.length
            ? `${catalog.sources.filter((source) => source.state === 'ACTIVE').length}/${catalog.sources.length} monitored sources active. Aggregate values remain undisclosed until an attributable monetary feed provides them.`
            : 'Datasource catalogue unavailable. Values remain undisclosed until a dated, attributable source is available.'}
        </p>
        <div className="kcm1-source-grid" aria-label="Monitored datasource status">
          {catalog.sources?.map((source) => (
            <article key={source.id}>
              <strong>{source.name}</strong>
              <span className={source.state === 'ACTIVE' ? 'active' : 'unavailable'}>{source.state}</span>
              <small>{source.domain}{source.required ? ' · required' : ' · optional'}</small>
            </article>
          ))}
        </div>
      </section>
    </div>
  );
};

export const Kcm1MonetaryAggregates: React.FC = () => {
  const [catalog, setCatalog] = useState<DataSourceCatalog>({});
  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/kcm2/data-sources', { signal: controller.signal })
      .then(async (response) => setCatalog(response.ok ? await response.json() as DataSourceCatalog : {}))
      .catch((error: Error) => { if (error.name !== 'AbortError') setCatalog({}); });
    return () => controller.abort();
  }, []);

  return <section className="kcm1-panel kcm1-detail-page">
    <span className="kcm1-section-label">Monetary intelligence</span>
    <h2>M0-M4 aggregate register</h2>
    <p>Coverage is reported separately from value. Missing observations are never represented as zero.</p>
    <div className="kcm1-aggregate-table" role="table" aria-label="M0 to M4 reporting coverage">
      {AGGREGATES.map((aggregate) => (
        <div role="row" key={aggregate.code}>
          {(() => {
            const observation = catalog.monetaryAggregates?.find((item) => item.code === aggregate.code);
            return <>
          <strong role="cell">{aggregate.code}</strong>
          <span role="cell">{aggregate.label}</span>
          <span role="cell" className="not-provided">{observation?.valueProvided ? 'REPORTED' : 'NOT PROVIDED'}</span>
          <span role="cell">{observation?.state ?? 'CATALOG UNAVAILABLE'}</span>
            </>;
          })()}
        </div>
      ))}
    </div>
  </section>;
};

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
  const [configuredPanelIds, setConfiguredPanelIds] = useState<string[]>([]);
  const [inventorySources, setInventorySources] = useState<NonNullable<ProjectInventory['dataSources']>>([]);
  const [readiness, setReadiness] = useState<ProbeState>('checking');
  const panels: OperationalPanel[] = [
    ...OPERATIONAL_PANELS,
    ...inventorySources.map((source) => ({
      id: `source-${source.key}`,
      label: source.name,
      domain: source.domain,
      description: `${source.name} upstream datasource. Configuration is not represented as runtime availability.`,
      href: safeExternalUrl(source.screenUrl),
    })),
  ];
  const selectedPanel = panels.find((panel) => panel.id === selectedPanelId) ?? panels[0];
  const selectedPanelConfigured = configuredPanelIds.includes(selectedPanel.id);

  useEffect(() => {
    const controller = new AbortController();
    fetch('/api/trading/readiness', { signal: controller.signal })
      .then(async (response) => {
        const body = await response.json() as TradingReadiness;
        const allowedPanels = new Set(OPERATIONAL_PANELS.map((panel) => panel.id));
        setConfiguredPanelIds(
          Array.isArray(body.configuredPanels)
            ? body.configuredPanels.filter((panel) => allowedPanels.has(panel))
            : [],
        );
        setReadiness(response.ok ? 'available' : 'degraded');
      })
      .catch((error: Error) => {
        if (error.name !== 'AbortError') {
          setReadiness('degraded');
        }
      });
    fetch('/api/kcm2/api/ecosystem-control/project-inventory', { signal: controller.signal })
      .then(async (response) => {
        const body = await response.json() as ProjectInventory;
        setInventorySources(response.ok && Array.isArray(body.dataSources) ? body.dataSources : []);
      })
      .catch((error: Error) => {
        if (error.name !== 'AbortError') setInventorySources([]);
      });
    return () => controller.abort();
  }, []);

  return (
    <section className="kcm1-panel kcm1-detail-page" aria-labelledby="apex-operations-title">
      <span className="kcm1-section-label">Apex Elite operational catalogue</span>
      <h2 id="apex-operations-title">Trading, capital markets and network command surfaces</h2>
      <p>
        Tier One publishes the canonical workspace catalogue. KCM1 shows configuration evidence only;
        authenticated records remain in the Trading Platform and KCM2 control plane.
      </p>
      <div className="kcm1-operation-layout">
        <div className="kcm1-operation-tabs" role="tablist" aria-label="KCM1 operational panels">
          {panels.map((panel) => (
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
            <div><dt>Evidence source</dt><dd>{selectedPanelConfigured ? 'Tier One Trading Platform' : 'Source not connected'}</dd></div>
            <div><dt>Current state</dt><dd>{readiness === 'checking' ? 'CHECKING' : selectedPanelConfigured ? 'CONFIGURED' : 'UNAVAILABLE'}</dd></div>
          </dl>
          {selectedPanel.href ? (
            <a href={selectedPanel.href}>Open {selectedPanel.label}</a>
          ) : (
            <span className="kcm1-operation-link-unavailable">Destination not configured</span>
          )}
        </article>
      </div>
    </section>
  );
};

export default Kcm1OperationsDashboard;