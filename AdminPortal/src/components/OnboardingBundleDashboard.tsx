import React, { useState } from 'react';
import {
  Archive,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  HelpCircle,
  Copy,
  FileCheck2,
  Search,
  ShieldAlert,
  XCircle,
} from 'lucide-react';
import snapshotJson from '../data/onboardingBundleStatus.json';
import './OnboardingBundleDashboard.css';

type EvidenceStatus = 'PASS' | 'FAIL' | 'MISSING' | 'UNKNOWN';
type StatusFilter = 'ALL' | EvidenceStatus;

type BundleStatuses = {
  accountOpening: EvidenceStatus;
  bundleIntegrity: EvidenceStatus;
  credentialHandoff: EvidenceStatus;
  documentSet: EvidenceStatus;
  koreOneCard: EvidenceStatus;
  productionLaunch: EvidenceStatus;
  sandboxCertification: EvidenceStatus;
};

type Bundle = {
  bank: string;
  bankSlug: string;
  bundleFile: string;
  containsSecretMaterial: boolean;
  issueDate: string;
  nextAction: string;
  overallStatus: EvidenceStatus;
  pdfCount: number;
  sha256: string;
  sizeBytes: number;
  statuses: BundleStatuses;
  version: string;
};

type Snapshot = {
  asOfDate: string;
  bundles: Bundle[];
  limitation: string;
  schema: string;
  source: string;
  statusVocabulary: EvidenceStatus[];
  summary: {
    documentSetsPassed: number;
    integrityPassed: number;
    onboardingComplete: number;
    statusCounts: Record<EvidenceStatus, number>;
    totalBundles: number;
  };
};

const snapshot = snapshotJson as Snapshot;

const gates: Array<{ key: keyof BundleStatuses; label: string }> = [
  { key: 'bundleIntegrity', label: 'Integrity' },
  { key: 'documentSet', label: 'Documents' },
  { key: 'credentialHandoff', label: 'Credentials' },
  { key: 'accountOpening', label: 'Accounts' },
  { key: 'koreOneCard', label: 'KoreOne card' },
  { key: 'sandboxCertification', label: 'Sandbox' },
  { key: 'productionLaunch', label: 'Launch' },
];

const filters: StatusFilter[] = ['ALL', 'PASS', 'FAIL', 'MISSING', 'UNKNOWN'];

const statusIcon = (status: EvidenceStatus) => {
  if (status === 'PASS') return <CheckCircle2 size={14} />;
  if (status === 'FAIL') return <XCircle size={14} />;
  if (status === 'MISSING') return <ShieldAlert size={14} />;
  return <HelpCircle size={14} />;
};

const formatBytes = (bytes: number) => `${(bytes / 1024).toFixed(1)} KB`;

export const OnboardingBundleDashboard: React.FC = () => {
  const [filter, setFilter] = useState<StatusFilter>('ALL');
  const [query, setQuery] = useState('');
  const [expanded, setExpanded] = useState<string | null>(null);
  const [copied, setCopied] = useState<string | null>(null);

  const normalizedQuery = query.trim().toLowerCase();
  const bundles = snapshot.bundles.filter(bundle => {
    const matchesQuery = !normalizedQuery
      || bundle.bank.toLowerCase().includes(normalizedQuery)
      || bundle.bankSlug.toLowerCase().includes(normalizedQuery);
    const matchesFilter = filter === 'ALL'
      || bundle.overallStatus === filter
      || Object.values(bundle.statuses).includes(filter);
    return matchesQuery && matchesFilter;
  });

  const copyDigest = async (bundle: Bundle) => {
    await navigator.clipboard.writeText(bundle.sha256);
    setCopied(bundle.bankSlug);
    window.setTimeout(() => setCopied(current => current === bundle.bankSlug ? null : current), 1500);
  };

  return (
    <section className="onboarding-board" aria-labelledby="onboarding-board-title">
      <header className="onboarding-board__header">
        <div>
          <span className="onboarding-board__eyebrow">Operations / Bank onboarding</span>
          <h1 id="onboarding-board-title">Onboarding bundle status</h1>
          <p>Artifact evidence as of {snapshot.asOfDate}. External bank state is not inferred.</p>
        </div>
        <div className="onboarding-board__source">
          <Archive size={18} />
          <div>
            <span>Evidence source</span>
            <strong>{snapshot.source}</strong>
          </div>
        </div>
      </header>

      <div className="onboarding-board__summary" aria-label="Bundle summary">
        <div className="onboarding-summary-item">
          <span>Total bundles</span>
          <strong>{snapshot.summary.totalBundles}</strong>
        </div>
        <div className="onboarding-summary-item onboarding-summary-item--pass">
          <span>Integrity passed</span>
          <strong>{snapshot.summary.integrityPassed}/{snapshot.summary.totalBundles}</strong>
        </div>
        <div className="onboarding-summary-item onboarding-summary-item--pass">
          <span>Document sets</span>
          <strong>{snapshot.summary.documentSetsPassed}/{snapshot.summary.totalBundles}</strong>
        </div>
        <div className="onboarding-summary-item onboarding-summary-item--missing">
          <span>Missing gates</span>
          <strong>{snapshot.summary.statusCounts.MISSING}</strong>
        </div>
        <div className="onboarding-summary-item onboarding-summary-item--critical">
          <span>Onboarding complete</span>
          <strong>{snapshot.summary.onboardingComplete}/{snapshot.summary.totalBundles}</strong>
        </div>
      </div>

      <div className="onboarding-board__controls">
        <div className="onboarding-board__filters" aria-label="Filter by evidence status">
          {filters.map(status => (
            <button
              key={status}
              type="button"
              className={filter === status ? 'active' : ''}
              onClick={() => setFilter(status)}
              aria-pressed={filter === status}
            >
              {status}
              {status !== 'ALL' && <span>{snapshot.summary.statusCounts[status]}</span>}
            </button>
          ))}
        </div>
        <label className="onboarding-board__search">
          <Search size={15} />
          <span className="sr-only">Search banks</span>
          <input
            value={query}
            onChange={event => setQuery(event.target.value)}
            placeholder="Search bank"
          />
        </label>
      </div>

      <div className="onboarding-board__table-wrap">
        <table className="onboarding-board__table">
          <thead>
            <tr>
              <th scope="col">Bank / bundle</th>
              <th scope="col">Overall</th>
              {gates.map(gate => <th scope="col" key={gate.key}>{gate.label}</th>)}
              <th scope="col" aria-label="Details" />
            </tr>
          </thead>
          <tbody>
            {bundles.map(bundle => {
              const isExpanded = expanded === bundle.bankSlug;
              return (
                <React.Fragment key={bundle.bankSlug}>
                  <tr className={isExpanded ? 'expanded' : ''}>
                    <td>
                      <strong>{bundle.bank}</strong>
                      <span>{bundle.version} · {bundle.pdfCount} PDFs · {formatBytes(bundle.sizeBytes)}</span>
                    </td>
                    <td><span className={`evidence-status evidence-status--${bundle.overallStatus.toLowerCase()}`}>{statusIcon(bundle.overallStatus)}{bundle.overallStatus}</span></td>
                    {gates.map(gate => {
                      const status = bundle.statuses[gate.key];
                      return (
                        <td key={gate.key}>
                          <span className={`evidence-status evidence-status--${status.toLowerCase()}`} title={`${gate.label}: ${status}`}>
                            {statusIcon(status)}<span className="evidence-status__text">{status}</span>
                          </span>
                        </td>
                      );
                    })}
                    <td>
                      <button
                        type="button"
                        className="onboarding-board__expand"
                        onClick={() => setExpanded(isExpanded ? null : bundle.bankSlug)}
                        aria-expanded={isExpanded}
                        aria-label={`${isExpanded ? 'Collapse' : 'Expand'} ${bundle.bank}`}
                      >
                        {isExpanded ? <ChevronDown size={17} /> : <ChevronRight size={17} />}
                      </button>
                    </td>
                  </tr>
                  {isExpanded && (
                    <tr className="onboarding-board__detail-row">
                      <td colSpan={10}>
                        <div className="onboarding-board__detail">
                          <div>
                            <span>Next evidence required</span>
                            <p>{bundle.nextAction}</p>
                          </div>
                          <div>
                            <span>Bundle</span>
                            <p>{bundle.bundleFile}</p>
                          </div>
                          <div>
                            <span>SHA-256</span>
                            <button type="button" className="onboarding-board__digest" onClick={() => copyDigest(bundle)}>
                              <code>{bundle.sha256}</code>
                              <Copy size={14} />
                              <span>{copied === bundle.bankSlug ? 'Copied' : 'Copy'}</span>
                            </button>
                          </div>
                          <div className="onboarding-board__detail-state">
                            <FileCheck2 size={16} />
                            Secret material: {bundle.containsSecretMaterial ? 'FAIL' : 'PASS — none declared'}
                          </div>
                        </div>
                      </td>
                    </tr>
                  )}
                </React.Fragment>
              );
            })}
          </tbody>
        </table>
        {bundles.length === 0 && <div className="onboarding-board__empty">No bundles match this view.</div>}
      </div>

      <footer className="onboarding-board__limitation">
        <HelpCircle size={15} />
        <span>{snapshot.limitation}</span>
      </footer>
    </section>
  );
};
