import React, { useCallback, useEffect, useState } from 'react';

/**
 * KCM1 Payroll Readiness Dashboard — READ-ONLY owner visibility view.
 *
 * Implements the owner action card (§3) of runbook
 * docs/runbooks/RB-KCM1-PAYROLL-READINESS-001.yaml:
 *   - Classification banner: KCM1 = internal operational platform at kcm1.korenet.cloud
 *     (NOT the trading application — trading belongs on trading.korenet.cloud).
 *   - Seven readiness tiles (KCM1 Health, Payroll Dependency, Payroll Readiness,
 *     Employee Record, Benefits Link, Mailer Readiness, Receipt/Audit).
 *   - 503 / unavailable STOP CONDITION: payroll readiness is BLOCKED until KCM1 is
 *     restored or an approved contingency exists.
 *   - Audit readiness: a correlation ID is shown for this verification view.
 *
 * READINESS VISIBILITY ONLY. This component performs read-only GET probes and NEVER
 * moves money, executes payroll, or issues any POST/state-change. Actual payroll
 * execution remains solely under the approved payroll workflow controls. Sensitive
 * payroll/card data is never displayed — only safe status.
 */

type TileState = 'green' | 'yellow' | 'red' | 'pending';

interface ReadinessTile {
  id: string;
  label: string;
  state: TileState;
  detail: string;
}

const STATE_META: Record<TileState, { color: string; glyph: string; word: string }> = {
  green: { color: '#1a7f37', glyph: '●', word: 'READY' },
  yellow: { color: '#9a6700', glyph: '●', word: 'DEGRADED' },
  red: { color: '#cf222e', glyph: '●', word: 'BLOCKED' },
  pending: { color: '#57606a', glyph: '○', word: 'PENDING' },
};

// Tiles whose live status is not yet exposed by a dedicated read-only endpoint are shown
// as an honest PENDING state that routes the owner to the governed runbook — never a
// fabricated PASS (accuracy-first).
const RUNBOOK = 'RB-KCM1-PAYROLL-READINESS-001';

const PAYROLL_SITES = [
  { name: 'KCM1', url: 'https://kcm1.korenet.cloud' },
  { name: 'KCM2', url: 'https://kcm2.korenet.cloud' },
] as const;

const INITIAL_TILES: ReadinessTile[] = [
  { id: 'kcm1-health', label: 'KCM1 Health', state: 'pending', detail: 'probing kcm1.korenet.cloud/health…' },
  { id: 'payroll-dependency', label: 'Payroll Dependency', state: 'pending', detail: 'probing KCM1 go-live dependency surface…' },
  { id: 'payroll-readiness', label: 'Payroll Readiness', state: 'pending', detail: `verify via runbook ${RUNBOOK} (approved workflow controls execution)` },
  { id: 'employee-records', label: 'Employee Record', state: 'pending', detail: `verify via runbook ${RUNBOOK} (record counts require auth)` },
  { id: 'benefits-links', label: 'Benefits Link', state: 'pending', detail: `verify via runbook ${RUNBOOK}` },
  { id: 'mailer-readiness', label: 'Mailer Readiness', state: 'pending', detail: `verify via runbook ${RUNBOOK}` },
  { id: 'receipt-audit', label: 'Receipt / Audit', state: 'pending', detail: `verify via runbook ${RUNBOOK} (no receipt = no controlled record)` },
];

function newCorrelationId(): string {
  try {
    if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
      return `KCM1-PRD-${crypto.randomUUID()}`;
    }
  } catch {
    /* fall through */
  }
  return `KCM1-PRD-${Date.now().toString(16)}`;
}

const PayrollReadinessDashboard: React.FC = () => {
  const [tiles, setTiles] = useState<ReadinessTile[]>(INITIAL_TILES);
  const [blocked, setBlocked] = useState<boolean>(false);
  const [checkedAt, setCheckedAt] = useState<string>('');
  const [correlationId] = useState<string>(newCorrelationId);

  const updateTile = useCallback((id: string, patch: Partial<ReadinessTile>) => {
    setTiles((prev) => prev.map((t) => (t.id === id ? { ...t, ...patch } : t)));
  }, []);

  const runChecks = useCallback(async () => {
    // ---- KCM1 Health (same-origin GET /health). 200 + "healthy" => green; 503/other => red. ----
    try {
      const res = await fetch('/health', { method: 'GET', headers: { 'X-Correlation-Id': correlationId } });
      const body = (await res.text()).trim().toLowerCase();
      if (res.ok && body.includes('healthy')) {
        updateTile('kcm1-health', { state: 'green', detail: `reachable — HTTP ${res.status} "healthy"` });
        setBlocked(false);
      } else {
        updateTile('kcm1-health', { state: 'red', detail: `HTTP ${res.status} — not healthy (stop condition)` });
        setBlocked(true);
      }
    } catch {
      updateTile('kcm1-health', { state: 'red', detail: 'unreachable — stop condition (503/unavailable)' });
      setBlocked(true);
    }

    // ---- Payroll Dependency (KCM1 go-live dependency surface, read-only). ----
    try {
      const res = await fetch('/api/korenet/orchestrator/kcm1-go-live/health', {
        method: 'GET',
        headers: { 'X-Correlation-Id': correlationId },
      });
      if (res.ok) {
        const data = await res.json();
        const phases = Array.isArray(data?.phases) ? data.phases.length : 0;
        const gated = typeof data?.gate === 'string' ? data.gate : 'pnr-preflight';
        updateTile('payroll-dependency', {
          state: 'green',
          detail: `dependency surface reachable — ${phases} phase(s), gate: ${gated}`,
        });
      } else {
        updateTile('payroll-dependency', { state: 'yellow', detail: `dependency surface HTTP ${res.status}` });
      }
    } catch {
      updateTile('payroll-dependency', { state: 'yellow', detail: 'dependency surface not reachable from this view' });
    }

    try {
      const res = await fetch('/api/kcm2/payroll/readiness-summary', {
        method: 'GET',
        credentials: 'same-origin',
        headers: { 'X-Correlation-Id': correlationId },
      });
      if (!res.ok) throw new Error(`CRM payroll readiness HTTP ${res.status}`);
      const data = await res.json();
      const crmTiles = Array.isArray(data?.tiles) ? data.tiles : [];
      for (const tile of crmTiles) {
        const state: TileState = tile.status === 'AVAILABLE' ? 'green' : tile.status === 'DEGRADED' ? 'yellow' : 'red';
        updateTile(tile.id, { state, detail: tile.detail });
      }
      if (crmTiles.some((tile: { status?: string }) => tile.status === 'BLOCKED')) setBlocked(true);
    } catch (error) {
      const detail = error instanceof Error ? error.message : 'CRM payroll readiness unavailable';
      for (const id of ['payroll-readiness', 'employee-records', 'benefits-links', 'mailer-readiness', 'receipt-audit']) {
        updateTile(id, { state: 'red', detail });
      }
      setBlocked(true);
    }

    setCheckedAt(new Date().toISOString());
  }, [correlationId, updateTile]);

  useEffect(() => {
    void runChecks();
  }, [runChecks]);

  return (
    <div style={{ maxWidth: 1100, margin: '0 auto', padding: '1.5rem', fontFamily: 'Segoe UI, system-ui, sans-serif' }}>
      {/* Classification banner (runbook §3) */}
      <div
        style={{
          border: '1px solid #0969da',
          background: '#ddf4ff',
          color: '#0a3069',
          borderRadius: 8,
          padding: '0.85rem 1rem',
          marginBottom: '1rem',
          fontSize: '0.95rem',
        }}
      >
        <strong>Payroll readiness sites:</strong>{' '}
        {PAYROLL_SITES.map((site, index) => (
          <React.Fragment key={site.name}>
            {index > 0 ? ' · ' : ''}
            <a href={site.url} style={{ color: '#0969da' }}>{site.name}</a>
            {' '}<code>{new URL(site.url).host}</code>
          </React.Fragment>
        ))}
        . No other site is part of this payroll-readiness dashboard.
      </div>

      <h1 style={{ fontSize: '1.5rem', margin: '0 0 0.25rem' }}>KCM1 &amp; KCM2 Payroll Readiness</h1>
      <p style={{ color: '#57606a', margin: '0 0 1rem', fontSize: '0.9rem' }}>
        Read-only readiness visibility. This view performs no payroll execution and moves no money — actual payroll
        runs solely under the approved payroll workflow. Governed by runbook <code>{RUNBOOK}</code>.
      </p>

      {/* 503 / unavailable STOP CONDITION */}
      {blocked && (
        <div
          style={{
            border: '1px solid #cf222e',
            background: '#ffebe9',
            color: '#82071e',
            borderRadius: 8,
            padding: '0.85rem 1rem',
            marginBottom: '1rem',
            fontWeight: 600,
          }}
        >
          STOP CONDITION — Payroll readiness is BLOCKED until KCM1 is restored or an approved contingency exists.
          Do NOT initiate payroll execution from this site. Route to KCM1 Health + 503 diagnostics.
        </div>
      )}

      {/* Seven readiness tiles */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))', gap: '0.85rem' }}>
        {tiles.map((t) => {
          const meta = STATE_META[t.state];
          return (
            <div
              key={t.id}
              style={{
                border: '1px solid #d0d7de',
                borderLeft: `4px solid ${meta.color}`,
                borderRadius: 8,
                padding: '0.85rem 1rem',
                background: '#fff',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontWeight: 600 }}>{t.label}</span>
                <span style={{ color: meta.color, fontWeight: 700, fontSize: '0.8rem' }}>
                  {meta.glyph} {meta.word}
                </span>
              </div>
              <div style={{ color: '#57606a', fontSize: '0.82rem', marginTop: '0.4rem' }}>{t.detail}</div>
            </div>
          );
        })}
      </div>

      {/* Privacy + audit readiness (runbook §3) */}
      <div style={{ marginTop: '1.25rem', fontSize: '0.8rem', color: '#57606a', lineHeight: 1.6 }}>
        <div>
          <strong>Data handling:</strong> only safe status and masked/last-four references are shown. Full card number,
          CVV/CVC/CCV, PIN, magnetic-stripe, chip, and sensitive authentication data are never displayed.
        </div>
        <div>
          <strong>Audit readiness:</strong> correlationId <code>{correlationId}</code>
          {checkedAt ? ` · checked ${checkedAt}` : ''}
        </div>
        <div style={{ marginTop: '0.5rem' }}>
          <button
            onClick={() => void runChecks()}
            style={{
              border: '1px solid #d0d7de',
              background: '#f6f8fa',
              borderRadius: 6,
              padding: '0.4rem 0.9rem',
              cursor: 'pointer',
              fontSize: '0.82rem',
            }}
          >
            Re-check readiness
          </button>
        </div>
      </div>
    </div>
  );
};

export default PayrollReadinessDashboard;
