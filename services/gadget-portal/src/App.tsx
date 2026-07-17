import { useCallback, useEffect, useState } from "react";
import {
  api,
  ApiError,
  postureColor,
  postureLabel,
  subscribeOverview,
  sumCounts,
} from "./api";
import type { GraphSearchResult, Health, Overview } from "./types";

const POLL_MS = 15_000;

export function App() {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);

  const refresh = useCallback(async () => {
    try {
      const [ov, h] = await Promise.all([api.overview(), api.health()]);
      setOverview(ov);
      setHealth(h);
      setError(null);
      setLastUpdated(new Date());
    } catch (e) {
      const msg = e instanceof ApiError ? `${e.message} (${e.status})` : String(e);
      setError(msg);
    }
  }, []);

  useEffect(() => {
    void refresh();
    // Live SSE stream for the posture/overview; polling stays as a fallback.
    const unsubscribe = subscribeOverview(
      (ov) => {
        setOverview(ov);
        setError(null);
        setLastUpdated(new Date());
      },
      () => {
        /* SSE dropped — polling loop keeps the UI fresh */
      },
    );
    const t = setInterval(() => void refresh(), POLL_MS);
    return () => {
      unsubscribe();
      clearInterval(t);
    };
  }, [refresh]);

  return (
    <div className="app">
      <Header health={health} lastUpdated={lastUpdated} onRefresh={refresh} />
      {error && <div className="error-banner">Connection issue: {error}</div>}
      {overview ? (
        <>
          <PostureBanner overview={overview} />
          <div className="grid">
            <FleetPanel overview={overview} />
            <ThreatPanel overview={overview} />
            <CompliancePanel overview={overview} />
            <RiskPanel overview={overview} />
          </div>
          <GlobalSearch />
        </>
      ) : (
        !error && <div className="loading">Connecting to KoreNet Prime…</div>
      )}
    </div>
  );
}

function Header({
  health,
  lastUpdated,
  onRefresh,
}: {
  health: Health | null;
  lastUpdated: Date | null;
  onRefresh: () => void;
}) {
  return (
    <header className="header">
      <div>
        <h1>gadget.korenet.cloud</h1>
        <span className="subtitle">Inspector Gadget — Mission Control</span>
      </div>
      <div className="header-meta">
        {health && (
          <span className="pill">
            {health.service} v{health.version} · {health.registeredAgents} agents
          </span>
        )}
        {lastUpdated && (
          <span className="muted">
            updated {lastUpdated.toLocaleTimeString()}
          </span>
        )}
        <button className="btn" onClick={onRefresh}>
          Refresh
        </button>
      </div>
    </header>
  );
}

function PostureBanner({ overview }: { overview: Overview }) {
  const color = postureColor(overview.posture);
  return (
    <div className="posture" style={{ borderColor: color }}>
      <span className="posture-dot" style={{ background: color }} />
      <span className="posture-text" style={{ color }}>
        {overview.posture}
      </span>
      <span className="posture-label">{postureLabel(overview.posture)}</span>
    </div>
  );
}

function Panel({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section className="panel">
      <h2>{title}</h2>
      {children}
    </section>
  );
}

function FleetPanel({ overview }: { overview: Overview }) {
  const { counts, total, healthyRatio } = overview.fleet;
  return (
    <Panel title="Fleet Health">
      <div className="metric">
        {total} agents · {(healthyRatio * 100).toFixed(0)}% healthy
      </div>
      <ul className="chips">
        <li className="chip ok">healthy {counts.healthy}</li>
        <li className="chip warn">degraded {counts.degraded}</li>
        <li className="chip warn">stale {counts.stale}</li>
        <li className="chip bad">down {counts.down}</li>
      </ul>
    </Panel>
  );
}

function ThreatPanel({ overview }: { overview: Overview }) {
  const { active, bySeverity } = overview.threats;
  return (
    <Panel title="Threat Centre">
      <div className="metric">{active} active alerts</div>
      <ul className="chips">
        <li className="chip">LOW {bySeverity.LOW ?? 0}</li>
        <li className="chip warn">MEDIUM {bySeverity.MEDIUM ?? 0}</li>
        <li className="chip warn">HIGH {bySeverity.HIGH ?? 0}</li>
        <li className="chip bad">CRITICAL {bySeverity.CRITICAL ?? 0}</li>
      </ul>
    </Panel>
  );
}

function CompliancePanel({ overview }: { overview: Overview }) {
  const { total, byStatus, failing } = overview.compliance;
  return (
    <Panel title="Compliance Centre">
      <div className="metric">{total} checks</div>
      <ul className="chips">
        <li className="chip ok">PASS {byStatus.PASS ?? 0}</li>
        <li className="chip warn">WARN {byStatus.WARN ?? 0}</li>
        <li className="chip bad">FAIL {byStatus.FAIL ?? 0}</li>
      </ul>
      {failing.length > 0 && (
        <ul className="list">
          {failing.map((f) => (
            <li key={f.checkId}>
              <strong>{f.checkId}</strong> — {f.framework}
            </li>
          ))}
        </ul>
      )}
    </Panel>
  );
}

function RiskPanel({ overview }: { overview: Overview }) {
  const { total, byLevel } = overview.risk;
  return (
    <Panel title="Risk Centre">
      <div className="metric">
        {total} items · {sumCounts(byLevel)} scored
      </div>
      <ul className="chips">
        <li className="chip ok">LOW {byLevel.LOW ?? 0}</li>
        <li className="chip warn">MEDIUM {byLevel.MEDIUM ?? 0}</li>
        <li className="chip warn">HIGH {byLevel.HIGH ?? 0}</li>
        <li className="chip bad">CRITICAL {byLevel.CRITICAL ?? 0}</li>
      </ul>
    </Panel>
  );
}

function GlobalSearch() {
  const [q, setQ] = useState("");
  const [result, setResult] = useState<GraphSearchResult | null>(null);
  const [busy, setBusy] = useState(false);

  const run = async () => {
    if (!q.trim()) return;
    setBusy(true);
    try {
      setResult(await api.graphSearch(q.trim()));
    } catch {
      setResult(null);
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel search">
      <h2>Global Knowledge Search</h2>
      <div className="search-row">
        <input
          value={q}
          placeholder="Search entities (banks, corridors, agents…)"
          onChange={(e) => setQ(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && void run()}
        />
        <button className="btn" onClick={run} disabled={busy}>
          {busy ? "…" : "Search"}
        </button>
      </div>
      {result && (
        <div>
          <span className="muted">
            {result.count} result(s) · {result.mode}
          </span>
          <ul className="list">
            {result.results.map((r) => (
              <li key={r.id}>
                <strong>{r.id}</strong> <span className="tag">{r.type}</span>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
