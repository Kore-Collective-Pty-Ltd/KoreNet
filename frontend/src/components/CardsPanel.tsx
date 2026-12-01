import React, { useCallback, useEffect, useState } from 'react';

// KCM1 Cards panel — operational presentation of the shared card control
// authority (card.korenet.cloud -> KoreCardAPI). This view is strictly
// read-only: KCM1 renders masked card identity, lifecycle, network,
// spend/limit, funding/reconciliation readiness, exceptions and receipts,
// then deep-links operators to the central card control console for any
// command path. KCM1 must never become a separate card ledger.

type TileState = 'green' | 'yellow' | 'red' | 'grey';

interface ReadinessTile {
  id: string;
  label: string;
  state: TileState;
  detail: string;
}

interface MaskedCard {
  cardId?: string;
  cardToken?: string;
  last4?: string;
  network?: string;
  product?: string;
  programId?: string;
  lifecycleState?: string;
  fundingState?: string;
  status?: string;
  updatedAt?: string;
  [key: string]: unknown;
}

const CARD_CONTROL_URL = 'https://card.korenet.cloud';

const INITIAL_TILES: ReadinessTile[] = [
  { id: 'card-authority', label: 'Card control authority', state: 'grey', detail: 'checking' },
  { id: 'card-registry', label: 'Shared card registry', state: 'grey', detail: 'checking' },
  { id: 'card-reconciliation', label: 'Funding / reconciliation readiness', state: 'grey', detail: 'checking' },
  { id: 'card-audit', label: 'Receipts and audit trail', state: 'grey', detail: 'checking' },
];

function newCorrelationId(): string {
  if (typeof crypto !== 'undefined' && 'randomUUID' in crypto) {
    return crypto.randomUUID();
  }
  return `corr-${Date.now()}`;
}

const stateColor: Record<TileState, string> = {
  green: '#1a7f37',
  yellow: '#9a6700',
  red: '#cf222e',
  grey: '#6e7781',
};

const CardsPanel: React.FC = () => {
  const [tiles, setTiles] = useState<ReadinessTile[]>(INITIAL_TILES);
  const [cards, setCards] = useState<MaskedCard[]>([]);
  const [checkedAt, setCheckedAt] = useState<string>('');
  const [authorityUrl, setAuthorityUrl] = useState<string>(CARD_CONTROL_URL);
  const [correlationId] = useState<string>(newCorrelationId);

  const updateTile = useCallback((id: string, patch: Partial<ReadinessTile>) => {
    setTiles((prev) => prev.map((tile) => (tile.id === id ? { ...tile, ...patch } : tile)));
  }, []);

  const runChecks = useCallback(async () => {
    const headers = { 'X-Correlation-Id': correlationId };

    try {
      const res = await fetch('/api/cards/oversight/summary', { method: 'GET', credentials: 'same-origin', headers });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const summary = await res.json();
      const authority = typeof summary?.controlAuthority === 'string' ? summary.controlAuthority : CARD_CONTROL_URL;
      setAuthorityUrl(authority);
      updateTile('card-authority', {
        state: 'green',
        detail: `${summary?.contract ?? 'korenet.card-state.v1'} — authority ${authority}`,
      });
    } catch (error) {
      const detail = error instanceof Error ? error.message : 'authority summary unavailable';
      updateTile('card-authority', { state: 'red', detail });
    }

    try {
      const res = await fetch('/api/cards/oversight/registry', { method: 'GET', credentials: 'same-origin', headers });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      const list: MaskedCard[] = Array.isArray(data) ? data : Array.isArray(data?.cards) ? data.cards : [];
      setCards(list);
      updateTile('card-registry', {
        state: 'green',
        detail: `${list.length} masked card record(s) from shared registry`,
      });
    } catch (error) {
      const detail = error instanceof Error ? error.message : 'registry read unavailable';
      updateTile('card-registry', { state: 'red', detail });
      setCards([]);
    }

    try {
      const res = await fetch('/api/cards/oversight/settlement-report', { method: 'GET', credentials: 'same-origin', headers });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      updateTile('card-reconciliation', {
        state: 'green',
        detail: 'settlement report returned — verify zero unexplained variance before spendability VERIFIED',
      });
    } catch (error) {
      const detail = error instanceof Error ? error.message : 'settlement evidence unavailable';
      updateTile('card-reconciliation', { state: 'yellow', detail });
    }

    try {
      const res = await fetch('/api/cards/oversight/audit?page=1&pageSize=10', { method: 'GET', credentials: 'same-origin', headers });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const logs = await res.json();
      const count = Array.isArray(logs) ? logs.length : Array.isArray(logs?.logs) ? logs.logs.length : 0;
      updateTile('card-audit', { state: 'green', detail: `${count} audit/receipt record(s) returned` });
    } catch (error) {
      const detail = error instanceof Error ? error.message : 'audit trail unavailable';
      updateTile('card-audit', { state: 'yellow', detail });
    }

    setCheckedAt(new Date().toISOString());
  }, [correlationId, updateTile]);

  useEffect(() => {
    void runChecks();
  }, [runChecks]);

  return (
    <div style={{ maxWidth: 1100, margin: '0 auto', padding: '1.5rem', fontFamily: 'Segoe UI, system-ui, sans-serif' }}>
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
        <strong>Card operations presentation:</strong> read-only view of the shared card control authority.
        Lifecycle commands run at{' '}
        <a href={authorityUrl} style={{ color: '#0a3069' }}>
          {authorityUrl}
        </a>{' '}
        under Entra RBAC + MFA. Masked last4/token references only — no PAN, CVV or PIN on this surface.
      </div>

      <h2 style={{ margin: '0 0 0.75rem' }}>Cards</h2>
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.75rem', marginBottom: '1.25rem' }}>
        {tiles.map((tile) => (
          <div key={tile.id} style={{ border: '1px solid #d0d7de', borderRadius: 8, padding: '0.75rem' }}>
            <div style={{ fontWeight: 600, marginBottom: '0.35rem' }}>{tile.label}</div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.4rem', fontSize: '0.85rem' }}>
              <span style={{ width: 10, height: 10, borderRadius: '50%', background: stateColor[tile.state] }} />
              <span>{tile.detail}</span>
            </div>
          </div>
        ))}
      </div>

      <div style={{ border: '1px solid #d0d7de', borderRadius: 8, overflow: 'hidden' }}>
        <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.85rem' }}>
          <thead>
            <tr style={{ background: '#f6f8fa', textAlign: 'left' }}>
              <th style={{ padding: '0.5rem 0.75rem' }}>Card (masked)</th>
              <th style={{ padding: '0.5rem 0.75rem' }}>Network</th>
              <th style={{ padding: '0.5rem 0.75rem' }}>Product / program</th>
              <th style={{ padding: '0.5rem 0.75rem' }}>Lifecycle</th>
              <th style={{ padding: '0.5rem 0.75rem' }}>Funding</th>
              <th style={{ padding: '0.5rem 0.75rem' }}>Updated</th>
            </tr>
          </thead>
          <tbody>
            {cards.length === 0 ? (
              <tr>
                <td colSpan={6} style={{ padding: '0.75rem', color: '#6e7781' }}>
                  No masked card records returned from the shared registry.
                </td>
              </tr>
            ) : (
              cards.map((card, index) => (
                <tr key={card.cardId ?? card.cardToken ?? index} style={{ borderTop: '1px solid #d0d7de' }}>
                  <td style={{ padding: '0.5rem 0.75rem' }}>
                    **** {card.last4 ?? '----'}
                    <div style={{ color: '#6e7781', fontSize: '0.75rem' }}>{card.cardToken ?? card.cardId ?? ''}</div>
                  </td>
                  <td style={{ padding: '0.5rem 0.75rem' }}>{card.network ?? '—'}</td>
                  <td style={{ padding: '0.5rem 0.75rem' }}>{card.product ?? card.programId ?? '—'}</td>
                  <td style={{ padding: '0.5rem 0.75rem' }}>{card.lifecycleState ?? card.status ?? '—'}</td>
                  <td style={{ padding: '0.5rem 0.75rem' }}>{card.fundingState ?? '—'}</td>
                  <td style={{ padding: '0.5rem 0.75rem' }}>{card.updatedAt ?? '—'}</td>
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <p style={{ color: '#6e7781', fontSize: '0.8rem', marginTop: '0.75rem' }}>
        correlationId {correlationId}
        {checkedAt ? ` — checked ${checkedAt}` : ''}
      </p>
    </div>
  );
};

export default CardsPanel;
