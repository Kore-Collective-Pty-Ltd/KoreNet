import React, { useCallback, useEffect, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle,
  FileSignature,
  Inbox,
  LockKeyhole,
  RefreshCw,
  ShieldAlert,
} from 'lucide-react';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

type GateState = 'PASS' | 'BLOCKED' | 'UNKNOWN';

interface GateCheck {
  id: string;
  label: string;
  state: GateState;
  detail: string;
  observedAt?: string;
}

interface GovernedAction {
  runbookId: string;
  title: string;
  executable: boolean;
  disabledForExecution: boolean;
  executionIntentRequired: boolean;
  confirmationPhrase: string;
}

interface DlqSummary {
  entity: string;
  deadLetterCount: number;
  oldestEnqueuedAt?: string;
  status: GateState;
}

interface OperatorOverview {
  correlationId: string;
  generatedAt: string;
  mode: 'OBSERVE_AND_AUTHORIZE';
  gates: GateCheck[];
  runbooks: GovernedAction[];
  dlq: DlqSummary[];
}

interface OperatorConsoleProps {
  token: string;
}

const stateIcon = (state: GateState) => {
  if (state === 'PASS') return <CheckCircle size={16} />;
  if (state === 'BLOCKED') return <ShieldAlert size={16} />;
  return <AlertTriangle size={16} />;
};

export const OperatorConsole: React.FC<OperatorConsoleProps> = ({ token }) => {
  const [overview, setOverview] = useState<OperatorOverview | null>(null);
  const [selectedRunbook, setSelectedRunbook] = useState<GovernedAction | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadOverview = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const response = await fetch(`${API_BASE_URL}/api/v1/operator-console/overview`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw new Error(`Operator API unavailable (HTTP ${response.status})`);
      setOverview(await response.json());
    } catch (loadError) {
      setOverview(null);
      setError(loadError instanceof Error ? loadError.message : 'Operator API unavailable');
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadOverview();
  }, [loadOverview]);

  return (
    <div className="operator-console">
      <header className="operator-console__header">
        <div>
          <span className="operator-console__eyebrow">Observe · authorize · verify</span>
          <h1>Operator Console</h1>
          <p>Administration, governed actions, signing evidence, and dead-letter recovery.</p>
        </div>
        <button className="refresh-btn" onClick={() => void loadOverview()} disabled={loading}>
          <RefreshCw size={16} className={loading ? 'spinning' : ''} /> Refresh
        </button>
      </header>

      {error && (
        <div className="operator-console__blocked" role="alert">
          <LockKeyhole size={20} />
          <div><strong>Authorization remains blocked.</strong><span>{error}</span></div>
        </div>
      )}

      <div className="operator-console__grid">
        <section className="operator-panel">
          <h2><ShieldAlert size={18} /> Gate posture</h2>
          {!overview && !loading && <p className="operator-empty">No authoritative gate state available.</p>}
          {overview?.gates.map(gate => (
            <div className={`operator-row state-${gate.state.toLowerCase()}`} key={gate.id}>
              {stateIcon(gate.state)}
              <div><strong>{gate.label}</strong><span>{gate.detail}</span></div>
              <b>{gate.state}</b>
            </div>
          ))}
        </section>

        <section className="operator-panel">
          <h2><FileSignature size={18} /> Governed actions</h2>
          {!overview && !loading && <p className="operator-empty">Registered runbooks cannot be verified.</p>}
          {overview?.runbooks.map(runbook => (
            <button
              className="operator-action"
              key={runbook.runbookId}
              onClick={() => setSelectedRunbook(runbook)}
            >
              <span><strong>{runbook.title}</strong><small>{runbook.runbookId}</small></span>
              <b>{runbook.disabledForExecution || !runbook.executable ? 'BLOCKED' : 'REVIEW'}</b>
            </button>
          ))}
        </section>

        <section className="operator-panel">
          <h2><Inbox size={18} /> Dead-letter queues</h2>
          {!overview && !loading && <p className="operator-empty">DLQ state unavailable; no message action is permitted.</p>}
          {overview?.dlq.map(queue => (
            <div className={`operator-row state-${queue.status.toLowerCase()}`} key={queue.entity}>
              {stateIcon(queue.status)}
              <div><strong>{queue.entity}</strong><span>Oldest: {queue.oldestEnqueuedAt || 'not reported'}</span></div>
              <b>{queue.deadLetterCount}</b>
            </div>
          ))}
          <p className="operator-note">Replay and purge require message inspection, a registered recovery runbook, approval evidence, and a fresh PNR preflight.</p>
        </section>

        <section className="operator-panel operator-panel--evidence">
          <h2><FileSignature size={18} /> Authorization evidence</h2>
          {selectedRunbook ? (
            <dl>
              <div><dt>Runbook</dt><dd>{selectedRunbook.runbookId}</dd></div>
              <div><dt>Execution intent</dt><dd>{selectedRunbook.executionIntentRequired ? 'Required' : 'Not declared'}</dd></div>
              <div><dt>Confirmation</dt><dd><code>{selectedRunbook.confirmationPhrase}</code></dd></div>
              <div><dt>RS256 envelope</dt><dd>Must be issued server-side by a trusted authority and bound to parameters.</dd></div>
              <div><dt>Final action</dt><dd>Unavailable until every gate reports PASS.</dd></div>
            </dl>
          ) : (
            <p className="operator-empty">Select a governed action to inspect its authorization contract.</p>
          )}
        </section>
      </div>

      {overview && (
        <footer className="operator-console__receipt">
          <span>Correlation: <code>{overview.correlationId}</code></span>
          <span>Observed: {new Date(overview.generatedAt).toLocaleString()}</span>
          <span>{overview.mode}</span>
        </footer>
      )}
    </div>
  );
};