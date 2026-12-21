import React, { useDeferredValue, useEffect, useState } from 'react';
import { BarChart3, CheckCircle2, Database, Filter, Search, ShieldAlert, TowerControl } from 'lucide-react';
import './InstrumentSearchability.css';

type ProviderFilter = 'all' | 'isin' | 'cusip' | 'cins' | 'bloomberg' | 'euroclear' | 'clearstream' | 'binance' | 'okx' | 'exchange' | 'gaps';

interface SearchabilityProviderResult {
  provider: string;
  searchKey: string | null;
  isSearchable: boolean;
  source: 'proof' | 'live' | 'missing' | 'live-error';
  note: string;
  checkedAt?: string | null;
  statusCode?: number | null;
}

interface SearchabilityProviderStatuses {
  isin: SearchabilityProviderResult;
  cusip: SearchabilityProviderResult;
  cins: SearchabilityProviderResult;
  bloomberg: SearchabilityProviderResult;
  euroclear: SearchabilityProviderResult;
  clearstream: SearchabilityProviderResult;
  binance: SearchabilityProviderResult;
  okx: SearchabilityProviderResult;
}

interface SearchabilityRecord {
  isin: string;
  isinImmutable: boolean;
  isinMutabilityNote: string;
  cusip: string;
  cins: string;
  instrumentType: string;
  issuer: string;
  holder: string;
  depositReference: string;
  status: string;
  primaryExchange: string;
  isExchangeTagged: boolean;
  exchangeFlags: string[];
  escalationRequired: boolean;
  missingIdentifiers: string[];
  providerStatuses: SearchabilityProviderStatuses;
}

interface SearchabilitySummary {
  totalRecords: number;
  searchableIsinCount: number;
  cusipCount: number;
  cinsCount: number;
  bloombergCount: number;
  euroclearCount: number;
  clearstreamCount: number;
  binanceCount: number;
  okxCount: number;
  exchangeTaggedCount: number;
  unresolvedCount: number;
}

interface ProviderModes {
  isin: string;
  cusip: string;
  cins: string;
  bloomberg: string;
  euroclear: string;
  clearstream: string;
  binance: string;
  okx: string;
  exchange: string;
}

interface InstrumentSearchabilityResponse {
  generatedAt: string;
  query: string;
  liveVerificationAttempted: boolean;
  summary: SearchabilitySummary;
  providerModes: ProviderModes;
  records: SearchabilityRecord[];
}

interface InstrumentSearchabilityProps {
  user: {
    username: string;
    role: string;
    koreId?: string;
  };
  token: string;
  onUserAction?: (action: string) => void;
}

const providerDescriptors: Record<Exclude<ProviderFilter, 'all' | 'gaps'>, string> = {
  isin: 'ISIN',
  cusip: 'CUSIP',
  cins: 'CINS',
  bloomberg: 'Bloomberg',
  euroclear: 'Euroclear',
  clearstream: 'Clearstream',
  binance: 'Binance',
  okx: 'OKX',
  exchange: 'Exchange',
};

const buildSourceLabel = (source: SearchabilityProviderResult['source']) => {
  switch (source) {
    case 'live':
      return 'Live';
    case 'live-error':
      return 'Live Error';
    case 'missing':
      return 'Missing';
    default:
      return 'Proof';
  }
};

const buildModeLabel = (mode: string) => {
  switch (mode) {
    case 'live-on-query':
      return 'live on search';
    case 'proof-index':
      return 'proof index';
    default:
      return 'proof fallback';
  }
};

export const InstrumentSearchability: React.FC<InstrumentSearchabilityProps> = ({ user, token, onUserAction }) => {
  const [query, setQuery] = useState('');
  const [providerFilter, setProviderFilter] = useState<ProviderFilter>('all');
  const [data, setData] = useState<InstrumentSearchabilityResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');
  const deferredQuery = useDeferredValue(query);

  useEffect(() => {
    const controller = new AbortController();

    const loadSearchability = async () => {
      setIsLoading(true);
      setError('');

      const apiBase = import.meta.env.VITE_API_BASE_URL || 'https://api.korenet.cloud';
      const params = new URLSearchParams({
        limit: '150',
        provider: providerFilter,
      });

      if (deferredQuery.trim()) {
        params.set('query', deferredQuery.trim());
      }

      try {
        const response = await fetch(`${apiBase}/api/v1/approvals/instrument-searchability?${params.toString()}`, {
          headers: {
            Authorization: `Bearer ${token}`,
          },
          signal: controller.signal,
        });

        if (!response.ok) {
          throw new Error(`Unable to load instrument searchability: HTTP ${response.status}`);
        }

        const payload = await response.json() as InstrumentSearchabilityResponse;
        setData(payload);
      } catch (loadError) {
        if (controller.signal.aborted) {
          return;
        }

        setError(loadError instanceof Error ? loadError.message : 'Unable to load instrument searchability.');
      } finally {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      }
    };

    void loadSearchability();

    return () => controller.abort();
  }, [deferredQuery, providerFilter, token]);

  const summary = data?.summary;
  const records = data?.records ?? [];

  const activeSearchLabel = providerFilter === 'all'
    ? 'all providers'
    : providerFilter === 'gaps'
      ? 'search gaps'
      : providerDescriptors[providerFilter];

  const handleQueryChange = (value: string) => {
    setQuery(value);
    onUserAction?.(`Instrument search query updated: ${value || 'cleared'}`);
  };

  const handleFilterChange = (value: ProviderFilter) => {
    setProviderFilter(value);
    onUserAction?.(`Instrument search provider filter: ${value}`);
  };

  return (
    <div className="instrument-searchability">
      <div className="instrument-searchability__hero">
        <div>
          <div className="instrument-searchability__eyebrow">
            <Database size={14} /> Reference Data Searchability
          </div>
          <h1>ISIN Search Verification</h1>
          <p>
            Verify whether issued instruments are searchable globally by ISIN, CUSIP, CINS, Bloomberg, Euroclear,
            Clearstream, Binance, and OKX references. Exchange and venue tags are merged from the approvals proof
            index and the underlying ISIN registry so cross-market visibility is explicit in one place, while ISINs
            remain immutable by default unless a record explicitly opts into mutation or reissue.
          </p>
        </div>
        <div className="instrument-searchability__identity">
          <span>{user.username}</span>
          <span>{user.role}</span>
          {user.koreId ? <span>{user.koreId}</span> : null}
        </div>
      </div>

      <div className="instrument-searchability__metrics">
        <div className="instrument-searchability__metric">
          <span>Total Records</span>
          <strong>{summary?.totalRecords ?? 0}</strong>
        </div>
        <div className="instrument-searchability__metric success">
          <span>ISIN Indexed</span>
          <strong>{summary?.searchableIsinCount ?? 0}</strong>
        </div>
        <div className="instrument-searchability__metric accent">
          <span>CUSIP + CINS</span>
          <strong>{summary?.cusipCount ?? 0} / {summary?.cinsCount ?? 0}</strong>
        </div>
        <div className="instrument-searchability__metric accent">
          <span>Bloomberg + Euroclear</span>
          <strong>{summary?.bloombergCount ?? 0} / {summary?.euroclearCount ?? 0}</strong>
        </div>
        <div className="instrument-searchability__metric accent">
          <span>Binance + OKX</span>
          <strong>{summary?.binanceCount ?? 0} / {summary?.okxCount ?? 0}</strong>
        </div>
        <div className="instrument-searchability__metric success">
          <span>Exchange Tagged</span>
          <strong>{summary?.exchangeTaggedCount ?? 0}</strong>
        </div>
        <div className="instrument-searchability__metric warning">
          <span>Provider Gaps</span>
          <strong>{summary?.unresolvedCount ?? 0}</strong>
        </div>
      </div>

      <div className="instrument-searchability__controls">
        <label className="instrument-searchability__search">
          <Search size={16} />
          <input
            type="search"
            value={query}
            onChange={event => handleQueryChange(event.target.value)}
            placeholder="Search by ISIN, CUSIP, CINS, issuer, exchange, Binance, OKX, Bloomberg, Euroclear, or Clearstream"
          />
        </label>
        <div className="instrument-searchability__filters" aria-label="Provider filters">
          {(['all', 'isin', 'cusip', 'cins', 'bloomberg', 'euroclear', 'clearstream', 'binance', 'okx', 'exchange', 'gaps'] as ProviderFilter[]).map(filter => (
            <button
              key={filter}
              type="button"
              className={providerFilter === filter ? 'active' : ''}
              onClick={() => handleFilterChange(filter)}
            >
              <Filter size={14} />
              {filter === 'all' ? 'All' : filter === 'gaps' ? 'Needs Follow-Up' : providerDescriptors[filter]}
            </button>
          ))}
        </div>
      </div>

      {error ? <div className="instrument-searchability__banner error">{error}</div> : null}

      {data ? (
        <div className={`instrument-searchability__banner ${data.liveVerificationAttempted ? 'success' : 'info'}`}>
          {data.liveVerificationAttempted
            ? 'Live verification was attempted for the current search query where provider endpoints are configured.'
            : 'Showing proof-backed registry data. Enter a search term to trigger live verification where available.'}
        </div>
      ) : null}

      <div className="instrument-searchability__statusbar">
        <span>
          <BarChart3 size={14} /> {records.length} visible result{records.length === 1 ? '' : 's'} in {activeSearchLabel}
        </span>
        <span>
          <TowerControl size={14} /> CUSIP {buildModeLabel(data?.providerModes.cusip ?? 'registry-merge')} | CINS {buildModeLabel(data?.providerModes.cins ?? 'registry-merge')} | Bloomberg {buildModeLabel(data?.providerModes.bloomberg ?? 'proof-only')} | Binance {buildModeLabel(data?.providerModes.binance ?? 'registry-merge')}
        </span>
      </div>

      <div className="instrument-searchability__results">
        {isLoading && records.length === 0 ? <div className="instrument-searchability__card instrument-searchability__empty">Loading searchability records...</div> : null}
        {!isLoading && records.length === 0 ? <div className="instrument-searchability__card instrument-searchability__empty">No instrument records matched the current search.</div> : null}
        {records.map(record => {
          const hasGlobalCoverage = record.providerStatuses.cusip.isSearchable
            && record.providerStatuses.bloomberg.isSearchable
            && record.providerStatuses.euroclear.isSearchable
            && record.providerStatuses.clearstream.isSearchable
            && record.providerStatuses.binance.isSearchable
            && record.providerStatuses.okx.isSearchable
            && record.isExchangeTagged;

          return (
            <article key={record.isin} className="instrument-searchability__card">
              <div className="instrument-searchability__card-header">
                <div>
                  <h2>{record.isin}</h2>
                  <p>{record.issuer} · {record.holder}</p>
                </div>
                <div className="instrument-searchability__badges">
                  <span>{record.instrumentType}</span>
                  <span>{record.status}</span>
                  {record.primaryExchange ? <span>{record.primaryExchange}</span> : null}
                  <span className={record.isinImmutable ? 'complete' : 'partial'}>
                    {record.isinImmutable ? <CheckCircle2 size={14} /> : <ShieldAlert size={14} />}
                    {record.isinImmutable ? 'ISIN Immutable' : 'ISIN Mutable By Exception'}
                  </span>
                  <span className={hasGlobalCoverage ? 'complete' : 'partial'}>
                    {hasGlobalCoverage ? <CheckCircle2 size={14} /> : <ShieldAlert size={14} />}
                    {hasGlobalCoverage ? 'Globally Searchable' : 'Coverage Gaps'}
                  </span>
                </div>
              </div>

              <div className="instrument-searchability__detail-row">
                <span>Deposit Reference</span>
                <strong>{record.depositReference}</strong>
              </div>

              <div className={`instrument-searchability__detail-row ${record.isinImmutable ? '' : 'warning'}`}>
                <span>ISIN Mutability</span>
                <strong>{record.isinImmutable ? 'IMMUTABLE' : 'MUTABLE BY EXCEPTION'}</strong>
              </div>

              <div className="instrument-searchability__detail-row">
                <span>ISIN Policy Note</span>
                <strong>{record.isinMutabilityNote}</strong>
              </div>

              <div className="instrument-searchability__detail-row">
                <span>CUSIP / CINS</span>
                <strong>{record.cusip || 'MISSING'} / {record.cins || 'MISSING'}</strong>
              </div>

              <div className="instrument-searchability__detail-row">
                <span>Exchange Flags</span>
                <strong>{record.exchangeFlags.length > 0 ? record.exchangeFlags.join(', ') : 'UNFLAGGED'}</strong>
              </div>

              {record.missingIdentifiers.length > 0 ? (
                <div className="instrument-searchability__detail-row warning">
                  <span>Missing Identifiers</span>
                  <strong>{record.missingIdentifiers.join(', ')}</strong>
                </div>
              ) : null}

              <div className="instrument-searchability__provider-grid">
                {(['isin', 'cusip', 'cins', 'bloomberg', 'euroclear', 'clearstream', 'binance', 'okx'] as const).map(provider => {
                  const providerStatus = record.providerStatuses[provider];
                  return (
                    <div key={provider} className={`instrument-searchability__provider ${providerStatus.isSearchable ? 'ready' : 'missing'}`}>
                      <span className="instrument-searchability__provider-label">{providerDescriptors[provider]}</span>
                      <strong>{providerStatus.searchKey ?? 'MISSING'}</strong>
                      <div className="instrument-searchability__provider-meta">
                        <span>{buildSourceLabel(providerStatus.source)}</span>
                        {providerStatus.checkedAt ? <span>{new Date(providerStatus.checkedAt).toLocaleString()}</span> : null}
                      </div>
                      <p>{providerStatus.note}</p>
                    </div>
                  );
                })}
              </div>
            </article>
          );
        })}
      </div>
    </div>
  );
};