import React, { useState, useEffect, useCallback } from 'react';
import { RefreshCw, Activity, GitBranch, AlertTriangle, CheckCircle,
         Radio, Layers, FileSearch } from 'lucide-react';
import { onboardingClient, CommandCentreSummary, IntegrationGatewayStatus } from '../services/onboardingClient';
import { ErrorBoundary } from './ErrorBoundary';

interface OnboardingCommandCentreProps {
  user: { username: string; role: string; koreId?: string };
  token?: string | null;
}

/**
 * Universal Onboarding command centre — live pipeline snapshot, drift
 * board, lifecycle event stream and integration gateway posture from the
 * UniversalOnboarding.Module API. Fail-closed UI: unreachable module shows
 * an explicit error, never synthetic data.
 */
export const OnboardingCommandCentre: React.FC<OnboardingCommandCentreProps> = ({ user }) => {
  const [summary, setSummary] = useState<CommandCentreSummary | null>(null);
  const [drift, setDrift] = useState<unknown>(null);
  const [events, setEvents] = useState<unknown>(null);
  const [pending, setPending] = useState<number | null>(null);
  const [gateways, setGateways] = useState<IntegrationGatewayStatus[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    onboardingClient.setActor(user.username);
    try {
      const [s, d, e, p, i] = await Promise.all([
        onboardingClient.superadmin(),
        onboardingClient.driftBoard(),
        onboardingClient.events(25),
        onboardingClient.pendingCount(),
        onboardingClient.integrationStatus(),
      ]);
      setSummary(s as CommandCentreSummary);
      setDrift(d);
      setEvents(e);
      setPending(typeof p === 'number' ? p : (p as { pending: number }).pending);
      setGateways(i.gateways);
    } catch (err) {
      setError(`onboarding module unreachable: ${(err as Error).message}`);
    } finally {
      setLoading(false);
    }
  }, [user.username]);

  useEffect(() => { load(); }, [load]);

  const stateEntries = summary ? Object.entries(summary.byState) : [];

  return (
    <ErrorBoundary>
      <div className="onboarding-command-centre" style={{ padding: '1.5rem' }}>
        <header style={{ display: 'flex', alignItems: 'center', gap: '0.75rem', marginBottom: '1.25rem' }}>
          <Layers size={22} />
          <h1 style={{ margin: 0, fontSize: '1.25rem' }}>Universal Onboarding — Command Centre</h1>
          <button onClick={load} disabled={loading}
                  style={{ marginLeft: 'auto', display: 'inline-flex', alignItems: 'center', gap: 6 }}>
            <RefreshCw size={14} className={loading ? 'spin' : ''} />
            {loading ? 'Refreshing…' : 'Refresh'}
          </button>
        </header>

        {error && (
          <div role="alert" style={{ padding: '1rem', border: '1px solid #c33', borderRadius: 8, marginBottom: '1rem' }}>
            <AlertTriangle size={16} /> {error} — no synthetic fallback; check VITE_ONBOARDING_API_BASE_URL.
          </div>
        )}

        {summary && (
          <section style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '0.75rem', marginBottom: '1.25rem' }}>
            <StatCard icon={<Activity size={16} />} label="Applications" value={String(summary.total)} />
            <StatCard icon={<CheckCircle size={16} />} label="Pending Approvals" value={String(summary.pendingApprovals)} />
            <StatCard icon={<GitBranch size={16} />} label="Drifted" value={String(summary.drifted)} />
            <StatCard icon={<Radio size={16} />} label="Outbox Pending" value={pending !== null ? String(pending) : '—'} />
          </section>
        )}

        {summary && (
          <section style={{ marginBottom: '1.25rem' }}>
            <h2 style={{ fontSize: '1rem' }}>Pipeline by state</h2>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
              {stateEntries.map(([state, count]) => (
                <span key={state} style={{ padding: '0.25rem 0.6rem', border: '1px solid currentColor', borderRadius: 999, fontSize: '0.8rem' }}>
                  {state}: <strong>{count}</strong>
                </span>
              ))}
            </div>
          </section>
        )}

        <section style={{ marginBottom: '1.25rem' }}>
          <h2 style={{ fontSize: '1rem' }}><FileSearch size={14} /> Drift board</h2>
          <pre style={{ fontSize: '0.75rem', maxHeight: 200, overflow: 'auto', padding: '0.75rem', border: '1px solid #4443', borderRadius: 8 }}>
            {drift ? JSON.stringify(drift, null, 2) : '—'}
          </pre>
        </section>

        <section style={{ marginBottom: '1.25rem' }}>
          <h2 style={{ fontSize: '1rem' }}><Radio size={14} /> Recent lifecycle events</h2>
          <pre style={{ fontSize: '0.75rem', maxHeight: 240, overflow: 'auto', padding: '0.75rem', border: '1px solid #4443', borderRadius: 8 }}>
            {events ? JSON.stringify(events, null, 2) : '—'}
          </pre>
        </section>

        <section>
          <h2 style={{ fontSize: '1rem' }}>Integration gateways</h2>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            {gateways.map(g => (
              <span key={g.gateway} title={g.behavior}
                    style={{ padding: '0.3rem 0.7rem', borderRadius: 8, fontSize: '0.8rem',
                             border: `1px solid ${g.configured ? '#2a7' : '#c33'}` }}>
                {g.gateway}: {g.configured ? 'live' : 'fail-closed'}
              </span>
            ))}
          </div>
        </section>
      </div>
    </ErrorBoundary>
  );
};

const StatCard: React.FC<{ icon: React.ReactNode; label: string; value: string }> = ({ icon, label, value }) => (
  <div style={{ padding: '0.9rem', border: '1px solid #4443', borderRadius: 10 }}>
    <div style={{ display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.75rem', opacity: 0.8 }}>{icon}{label}</div>
    <div style={{ fontSize: '1.6rem', fontWeight: 700 }}>{value}</div>
  </div>
);

export default OnboardingCommandCentre;
