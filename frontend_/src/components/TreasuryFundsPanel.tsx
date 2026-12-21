import React, { useEffect, useState } from 'react';
import {
  FundsAggregate,
  ReconciliationException,
  treasuryControlPlane,
} from '../services/treasuryControlPlane';

/**
 * KCM1 M1-M4 classification display — reads the authoritative aggregates from
 * the Treasury Token Control Plane. KCM1 displays verified balances only; it
 * cannot mint, override or create value (handoff ...-DEPLOYMENT-001).
 */
const TreasuryFundsPanel: React.FC = () => {
  const [aggregates, setAggregates] = useState<FundsAggregate[]>([]);
  const [exceptions, setExceptions] = useState<ReconciliationException[]>([]);
  const [status, setStatus] = useState<'loading' | 'ok' | 'error'>('loading');

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      treasuryControlPlane.fundsAggregates(),
      treasuryControlPlane.reconciliationExceptions(),
    ])
      .then(([agg, exc]) => {
        if (cancelled) return;
        setAggregates(agg.aggregates ?? []);
        setExceptions(exc.exceptions ?? []);
        setStatus('ok');
      })
      .catch(() => { if (!cancelled) setStatus('error'); });
    return () => { cancelled = true; };
  }, []);

  const fmt = (v?: string) => (v === undefined || v === null ? '—' : v);

  return (
    <section className="kcm1-panel kcm1-detail-page">
      <span className="kcm1-section-label">Authoritative classifications</span>
      <h2>M1-M4 funds alignment</h2>
      <p>
        Balances are read from authoritative ledgers via the Treasury Token
        Control Plane. Token supply can never exceed eligible backing; any
        variance freezes minting and affected releases.
      </p>
      {status === 'loading' && <p>Loading classifications…</p>}
      {status === 'error' && (
        <p className="kcm1-error">Control plane unreachable — classifications unavailable.</p>
      )}
      {status === 'ok' && (
        <>
          <div className="kcm1-aggregate-table" role="table" aria-label="M1 to M4 classifications">
            <div role="row" className="kcm1-aggregate-header">
              <strong role="columnheader">Class</strong>
              <strong role="columnheader">Underlying</strong>
              <strong role="columnheader">Eligible</strong>
              <strong role="columnheader">Tokenized</strong>
              <strong role="columnheader">Variance</strong>
              <strong role="columnheader">Status</strong>
            </div>
            {aggregates.map((a) => (
              <div role="row" key={a.classification}>
                <strong role="cell">{a.classification}</strong>
                <span role="cell">{fmt(a.authoritative_underlying_balance)} {a.currency}</span>
                <span role="cell">{fmt(a.eligible_backing)}</span>
                <span role="cell">{fmt(a.tokenized_amount)}</span>
                <span role="cell">{fmt(a.reconciliation_variance)}</span>
                <span role="cell" className={a.reconciliation_status === 'OK' ? '' : 'kcm1-error'}>
                  {a.reconciliation_status}
                  {a.minting_frozen ? ' · FROZEN' : ''}
                </span>
              </div>
            ))}
          </div>
          {exceptions.length > 0 && (
            <>
              <h3>Open reconciliation exceptions</h3>
              <ul>
                {exceptions.map((e) => (
                  <li key={e.exception_id}>
                    <strong>{e.error_code}</strong> ({e.severity}) — {e.detail}
                  </li>
                ))}
              </ul>
            </>
          )}
        </>
      )}
    </section>
  );
};

export default TreasuryFundsPanel;
