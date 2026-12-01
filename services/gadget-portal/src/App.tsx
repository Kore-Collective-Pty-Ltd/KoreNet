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
import { AuditWorkspace } from "./AuditWorkspace";
import { SignIn } from "./SignIn";
import { DiagnosticStatus } from "./DiagnosticStatus";
import { clearSession, hasSession } from "./session";
import { completeRedirect, onMicrosoftReauthRequired, renewMicrosoftSession, signOutMicrosoft } from "./auth";
import { errorMessage } from "./audit";
import { reportClientError } from "./diagnostics";

const POLL_MS = 15_000;

export function App() {
  const [authenticated, setAuthenticated] = useState<boolean | null>(null);
  useEffect(() => {
    let cancelled = false;
    void (async () => {
      try {
        const account = await completeRedirect();
        if (!cancelled) setAuthenticated(Boolean(account) || hasSession());
      } catch {
        if (!cancelled) setAuthenticated(hasSession());
      }
    })();
    return () => {
      cancelled = true;
    };
  }, []);
  if (authenticated === null) {
    return (
      <div className="app">
        <section className="panel">
          <h2>Inspector Gadget — OmegaFinal Global Audit</h2>
          <p className="muted">Restoring session…</p>
        </section>
      </div>
    );
  }
  if (!authenticated) return <SignIn onAuthenticated={() => setAuthenticated(true)} />;
  return <AuthenticatedApp onSignedOut={() => setAuthenticated(false)} />;
}

function AuthenticatedApp({ onSignedOut }: { onSignedOut: () => void }) {
  const [overview, setOverview] = useState<Overview | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastUpdated, setLastUpdated] = useState<Date | null>(null);
  const [streamError, setStreamError] = useState(false);
  const [reauthRequired, setReauthRequired] = useState(false);
  useEffect(() => onMicrosoftReauthRequired(() => setReauthRequired(true)), []);
  const signOut = async () => {
    try {
      if (hasSession()) {
        await api.logout();
        clearSession();
      }
      await signOutMicrosoft();
      onSignedOut();
    } catch (reason) {
      setError(`Sign-out failed: ${errorMessage(reason)}. Retry to revoke this session.`);
      void reportClientError("session-revocation");
    }
  };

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
      void reportClientError("agent-os-overview");
    }
  }, []);

  useEffect(() => {
    void refresh();
    // Live SSE stream for the posture/overview; polling stays as a fallback.
    const unsubscribe = subscribeOverview(
      (ov) => {
        setOverview(ov);
        setStreamError(false);
        setLastUpdated(new Date());
      },
      () => {
        setStreamError(true);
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
      <button className="btn" onClick={() => void signOut()}>Sign out and revoke session</button>
      <DiagnosticStatus />
      {reauthRequired && (
        <p className="error-banner" role="alert">
          Microsoft 365 needs you to sign in again.{" "}
          <button
            className="btn btn-m365"
            type="button"
            onClick={() =>
              void renewMicrosoftSession().catch((reason) =>
                setError(`Microsoft sign-in failed: ${errorMessage(reason)}`),
              )
            }
          >
            Sign in again with Microsoft 365
          </button>
        </p>
      )}
      {error && <div className="error-banner">Connection issue: {error}</div>}
      {streamError && <p className="error-banner" role="alert">Live stream unavailable or invalid; polling every 15 seconds.</p>}
      {health && (health.trust === "ephemeral-keys" ||
        Object.values(health.memoryBackends).some((value) => value === "InMemoryBackend") ||
        health.eventSinks.every((value) => value === "stdout")) &&
        <p className="error-banner" role="alert">Agent OS persistence, signing or audit transport is degraded. Do not treat its configured posture as verified production readiness.</p>}
      <AuditWorkspace />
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
        <span className="subtitle">Inspector Gadget — Master Quantum Sovereign Global Audit</span>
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
  if (overview.fleet.total === 0) return <p className="posture">No fleet observations recorded; operational posture cannot be determined.</p>;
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
      <div className="metric">{active} recorded active alerts</div>
      {active === 0 && <p className="muted">No active alerts recorded; this does not establish complete threat coverage.</p>}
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
      <div className="metric">{total} recorded checks</div>
      {total === 0 && <p className="muted">No compliance evidence recorded. Absence is not PASS.</p>}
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
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    if (!q.trim()) return;
    setBusy(true);
    setError(null);
    try {
      setResult(await api.graphSearch(q.trim()));
    } catch (reason) {
      setResult(null);
      setError(errorMessage(reason));
      void reportClientError("knowledge-search");
    } finally {
      setBusy(false);
    }
  };

  return (
    <section className="panel search">
      <h2>Global Knowledge Search</h2>
      {error && <p role="alert" className="error-banner">Search unavailable: {error}</p>}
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
