import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { RefreshCw, ShieldCheck, PenLine } from 'lucide-react';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';

interface EscrowSignOffPanelProps {
  user: {
    id: string;
    username: string;
    role: string;
  };
  token: string;
}

interface SignOffQueueItem {
  escrowId: string;
  purpose: string;
  amount: number;
  currency: string;
  beneficiaryAccountName: string;
  beneficiaryBankName: string;
  uetr: string;
  initiatedAt: string;
  treasurySigned: boolean;
  treasurySignerName: string;
  legalSigned: boolean;
  legalSignerName: string;
}

interface SignOffQueueResponse {
  count: number;
  callerSignerId?: string;
  callerRole?: 'Treasury_Signer' | 'Legal_Signer' | 'Dual_Signer' | null;
  settlements: SignOffQueueItem[];
}

export const EscrowSignOffPanel: React.FC<EscrowSignOffPanelProps> = ({ user, token }) => {
  const [queue, setQueue] = useState<SignOffQueueItem[]>([]);
  const [callerSignerId, setCallerSignerId] = useState<string | undefined>();
  const [callerRole, setCallerRole] = useState<'Treasury_Signer' | 'Legal_Signer' | 'Dual_Signer' | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState('');
  const [signingId, setSigningId] = useState<string | null>(null);
  const [results, setResults] = useState<Record<string, string>>({});

  const load = useCallback(async () => {
    setIsLoading(true);
    setError('');
    try {
      const response = await fetch(`${API_BASE_URL}/api/escrow-db/settlement/signoff-queue`, {
        headers: { Authorization: `Bearer ${token}` },
      });
      if (!response.ok) throw new Error(`Unable to load sign-off queue: HTTP ${response.status}`);
      const data = await response.json() as SignOffQueueResponse;
      setQueue(data.settlements ?? []);
      setCallerSignerId(data.callerSignerId);
      setCallerRole(data.callerRole ?? null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : 'Unable to load sign-off queue.');
    } finally {
      setIsLoading(false);
    }
  }, [token]);

  useEffect(() => { void load(); }, [load]);

  const metrics = useMemo(() => ({
    awaitingBoth: queue.filter(item => !item.treasurySigned && !item.legalSigned).length,
    awaitingCounter: queue.filter(item => item.treasurySigned !== item.legalSigned).length,
    readyForRelease: queue.filter(item => item.treasurySigned && item.legalSigned).length,
  }), [queue]);

  const sign = async (item: SignOffQueueItem, leg: 'Treasury_Signer' | 'Legal_Signer') => {
    if (!callerRole || !callerSignerId) return;
    setSigningId(`${item.escrowId}:${leg}`);
    setResults(prev => ({ ...prev, [item.escrowId]: '' }));
    try {
      const response = await fetch(`${API_BASE_URL}/api/escrow/ops/settlement/sign-off`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          escrowId: item.escrowId,
          signerName: user.username || callerSignerId,
          signerRole: leg,
          signerEmail: callerSignerId,
          timestamp: Math.floor(Date.now() / 1000).toString(),
          autoApprove: false,
        }),
      });
      const body = await response.json().catch(() => null) as { success?: boolean; errorMessage?: string; error?: string } | null;
      if (!response.ok || body?.success === false) {
        throw new Error(body?.errorMessage || body?.error || `Sign-off rejected: HTTP ${response.status}`);
      }
      setResults(prev => ({ ...prev, [item.escrowId]: 'Signed — recorded on escrow.' }));
      await load();
    } catch (signError) {
      setResults(prev => ({
        ...prev,
        [item.escrowId]: signError instanceof Error ? signError.message : 'Sign-off failed.',
      }));
    } finally {
      setSigningId(null);
    }
  };

  // Which legs this caller may still sign on a given escrow.
  const signableLegs = (item: SignOffQueueItem): ('Treasury_Signer' | 'Legal_Signer')[] => {
    if (callerRole === 'Treasury_Signer') return item.treasurySigned ? [] : ['Treasury_Signer'];
    if (callerRole === 'Legal_Signer') return item.legalSigned ? [] : ['Legal_Signer'];
    if (callerRole === 'Dual_Signer') {
      const legs: ('Treasury_Signer' | 'Legal_Signer')[] = [];
      if (!item.treasurySigned) legs.push('Treasury_Signer');
      if (!item.legalSigned) legs.push('Legal_Signer');
      return legs;
    }
    return [];
  };

  return (
    <div className="approval-console">
      <div className="approval-console__header">
        <div>
          <h1>Escrow Dual Sign-off</h1>
          <p>Escrow-locked settlements awaiting Treasury + Legal signatures. Signing records your signature only — release is a separate governed step.</p>
        </div>
        <div className="approval-console__identity">
          <span className="approval-console__chip">Signer: {callerSignerId ?? user.username}</span>
          <span className={`approval-console__chip ${callerRole ? '' : 'muted'}`}>
            Designation: {callerRole ? callerRole.replace('_', ' ') : 'Not on signer roster'}
          </span>
          <button className="secondary" onClick={() => void load()} disabled={isLoading}>
            <RefreshCw size={14} /> Refresh
          </button>
        </div>
      </div>

      <div className="approval-console__metrics">
        <div className="approval-metric">
          <span className="approval-metric__label">Awaiting Both</span>
          <strong>{metrics.awaitingBoth}</strong>
        </div>
        <div className="approval-metric warning">
          <span className="approval-metric__label">Awaiting Counter-signature</span>
          <strong>{metrics.awaitingCounter}</strong>
        </div>
        <div className="approval-metric success">
          <span className="approval-metric__label">Fully Signed</span>
          <strong>{metrics.readyForRelease}</strong>
        </div>
        <div className="approval-metric">
          <span className="approval-metric__label">Total In Queue</span>
          <strong>{queue.length}</strong>
        </div>
      </div>

      {error && <div className="swift-error">{error}</div>}
      {!callerRole && !isLoading && (
        <div className="approval-banner warning">
          Your account is not on the escrow signer roster — you can view the queue but cannot sign.
        </div>
      )}

      <section className="approval-console__queue" style={{ maxWidth: '100%' }}>
        <div className="approval-queue-list">
          {isLoading && <div className="approval-detail-card empty">Loading sign-off queue...</div>}
          {!isLoading && queue.length === 0 && (
            <div className="approval-detail-card empty">No escrow settlements awaiting sign-off.</div>
          )}
          {queue.map(item => (
            <div key={item.escrowId} className="approval-queue-item" style={{ cursor: 'default', textAlign: 'left', width: '100%' }}>
              <div className="approval-queue-item__row">
                <strong>{item.purpose || item.escrowId}</strong>
                <span className="approval-status pending_checker">
                  {item.amount.toLocaleString(undefined, { minimumFractionDigits: 2 })} {item.currency}
                </span>
              </div>
              <div className="approval-queue-item__meta">
                {item.beneficiaryAccountName} · {item.beneficiaryBankName}
              </div>
              <div className="approval-queue-item__meta" style={{ fontFamily: 'monospace', fontSize: '11px' }}>
                {item.escrowId}
              </div>
              <div className="approval-queue-item__row" style={{ marginTop: 8, gap: 8, display: 'flex' }}>
                <span className={`approval-console__chip ${item.treasurySigned ? '' : 'muted'}`}>
                  {item.treasurySigned ? `Treasury ✓ ${item.treasurySignerName}` : 'Treasury — unsigned'}
                </span>
                <span className={`approval-console__chip ${item.legalSigned ? '' : 'muted'}`}>
                  {item.legalSigned ? `Legal ✓ ${item.legalSignerName}` : 'Legal — unsigned'}
                </span>
                {signableLegs(item).map(leg => (
                  <button
                    key={leg}
                    disabled={signingId !== null}
                    onClick={() => void sign(item, leg)}
                    style={{ marginLeft: 'auto' }}
                  >
                    <PenLine size={14} /> Sign {leg === 'Treasury_Signer' ? 'Treasury' : 'Legal'} leg
                  </button>
                ))}
                {item.treasurySigned && item.legalSigned && (
                  <span className="approval-console__chip" style={{ marginLeft: 'auto', color: '#3fb950' }}>
                    <ShieldCheck size={14} /> Ready for bank confirmation + release
                  </span>
                )}
              </div>
              {results[item.escrowId] && (
                <div className="approval-queue-item__meta" style={{ color: '#58a6ff', marginTop: 4 }}>
                  {results[item.escrowId]}
                </div>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  );
};
