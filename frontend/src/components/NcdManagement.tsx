import React, { useMemo, useState } from 'react';
import { API_BASE_URL } from '../services/api';
import './NcdManagement.css';
import SovereignBinderButton from './SovereignBinderButton';

interface User {
  email: string;
  username: string;
  token: string;
  isVIP: boolean;
  permissions: string[];
}

interface NcdManagementProps {
  user: User;
}

const ncdBadges = [
  'LIVE',
  'NCD',
  'CLEARSTREAM',
  'CORELEDGER',
  'ORCHESTRATED',
  'CROSS_INTEGRATED',
  'VALIDATED',
  'MONITORED',
  'AUTOMATED',
  'GLOBAL_AUDIT',
  'WORLD_EXPERT',
  'GRANDMASTER',
  'QUANTUM',
  'SOVEREIGN',
  'SYMBOLIC',
  'PASSPORT',
  'CELESTIAL'
];

const NcdManagement: React.FC<NcdManagementProps> = ({ user }) => {
  const [lickTs, setLickTs] = useState('');
  const [lickSig, setLickSig] = useState('');
  const [deposits, setDeposits] = useState<any[]>([]);
  const [isins, setIsins] = useState<any[]>([]);
  const [searchResults, setSearchResults] = useState<any[]>([]);
  const [searchQuery, setSearchQuery] = useState('');
  const [loadingDeposits, setLoadingDeposits] = useState(false);
  const [loadingIsins, setLoadingIsins] = useState(false);
  const [searching, setSearching] = useState(false);
  const [submittingDeposit, setSubmittingDeposit] = useState(false);
  const [submittingIsin, setSubmittingIsin] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');
  const [depositForm, setDepositForm] = useState({
    bankId: '',
    bankName: '',
    bankSwift: '',
    bankLei: '',
    bankCountry: '',
    amount: '',
    currency: 'USD',
    ncdIsin: '',
    ncdFaceValue: '',
    ncdMaturityYears: '5',
    ncdInterestRate: '5.25',
    depositorName: '',
    depositorRegistration: '',
    depositorLei: '',
    reference: '',
    clearstreamRegistered: false
  });
  const [isinForm, setIsinForm] = useState({
    isin: '',
    issuerName: '',
    issuerLei: '',
    issuerSwift: '',
    country: '',
    instrumentType: 'NEGOTIABLE_CERTIFICATE_OF_DEPOSIT',
    faceValue: '',
    currency: 'USD',
    interestRate: '',
    participantId: '',
    reference: '',
    holderName: '',
    ncdId: '',
    coreledgerIsin: '',
    depositReference: '',
    csdReference: ''
  });

  const headers = useMemo(() => ({
    Authorization: `Bearer ${user.token}`,
    'Content-Type': 'application/json',
    ...(lickTs ? { 'x-lick-ts': lickTs } : {}),
    ...(lickSig ? { 'x-lick-sig': lickSig } : {})
  }), [user.token, lickTs, lickSig]);

  const hasLickHeaders = Boolean(lickTs.trim() && lickSig.trim());

  const clearMessages = () => {
    setError('');
    setSuccess('');
  };

  const ensureHeaders = () => {
    if (!hasLickHeaders) {
      throw new Error('LICKSigned operator headers are required for live NCD and Clearstream actions. Paste x-lick-ts and x-lick-sig first.');
    }
  };

  const loadDeposits = async () => {
    clearMessages();
    setLoadingDeposits(true);
    try {
      ensureHeaders();
      const response = await fetch(`${API_BASE_URL}/v1/coreledger/deposits`, { headers });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.message || data.error || 'Failed to load CoreLedger deposits.');
      }
      setDeposits(data.deposits || []);
    } catch (err) {
      setDeposits([]);
      setError(err instanceof Error ? err.message : 'Failed to load CoreLedger deposits.');
    } finally {
      setLoadingDeposits(false);
    }
  };

  const loadIsins = async () => {
    clearMessages();
    setLoadingIsins(true);
    try {
      ensureHeaders();
      const response = await fetch(`${API_BASE_URL}/v1/clearstream/isins`, { headers });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.message || data.error || 'Failed to load Clearstream ISINs.');
      }
      setIsins(data.isins || []);
    } catch (err) {
      setIsins([]);
      setError(err instanceof Error ? err.message : 'Failed to load Clearstream ISINs.');
    } finally {
      setLoadingIsins(false);
    }
  };

  const searchIsins = async (event: React.FormEvent) => {
    event.preventDefault();
    clearMessages();
    setSearching(true);
    try {
      ensureHeaders();
      const response = await fetch(`${API_BASE_URL}/v1/clearstream/search?q=${encodeURIComponent(searchQuery)}`, { headers });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.message || data.error || 'Failed to search Clearstream registry.');
      }
      setSearchResults(data.results || []);
    } catch (err) {
      setSearchResults([]);
      setError(err instanceof Error ? err.message : 'Failed to search Clearstream registry.');
    } finally {
      setSearching(false);
    }
  };

  const createDeposit = async (event: React.FormEvent) => {
    event.preventDefault();
    clearMessages();
    setSubmittingDeposit(true);
    try {
      ensureHeaders();
      const response = await fetch(`${API_BASE_URL}/v1/coreledger/deposit`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          ...depositForm,
          amount: parseFloat(depositForm.amount),
          ncdFaceValue: depositForm.ncdFaceValue ? parseFloat(depositForm.ncdFaceValue) : undefined,
          ncdMaturityYears: depositForm.ncdMaturityYears ? parseInt(depositForm.ncdMaturityYears, 10) : undefined,
          ncdInterestRate: depositForm.ncdInterestRate ? parseFloat(depositForm.ncdInterestRate) : undefined,
          clearstreamRegistered: depositForm.clearstreamRegistered
        })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.message || data.error || 'Failed to create CoreLedger courtesy deposit.');
      }
      setSuccess(`CoreLedger deposit ${data.deposit_id || 'created'} recorded for ${depositForm.bankName || depositForm.bankId}.`);
      loadDeposits();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create CoreLedger courtesy deposit.');
    } finally {
      setSubmittingDeposit(false);
    }
  };

  const registerIsin = async (event: React.FormEvent) => {
    event.preventDefault();
    clearMessages();
    setSubmittingIsin(true);
    try {
      ensureHeaders();
      const response = await fetch(`${API_BASE_URL}/v1/clearstream/register-isin`, {
        method: 'POST',
        headers,
        body: JSON.stringify({
          ...isinForm,
          faceValue: parseFloat(isinForm.faceValue),
          interestRate: isinForm.interestRate ? parseFloat(isinForm.interestRate) : undefined
        })
      });
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.message || data.error || 'Failed to register ISIN in Clearstream.');
      }
      setSuccess(`Clearstream ISIN ${data.isin || isinForm.isin} registered with reference ${data.clearstream_reference || 'created'}.`);
      loadIsins();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to register ISIN in Clearstream.');
    } finally {
      setSubmittingIsin(false);
    }
  };

  return (
    <div className="ncd-management-container">
      <div className="ncd-header">
        <div>
          <h1>NCD Control Surface</h1>
          <p>Live CoreLedger and Clearstream operations. No mock mode, no unsigned fallbacks.</p>
        </div>
        <div className="badge-row">
          {ncdBadges.map((badge) => <span key={badge} className="ecosystem-badge">{badge}</span>)}
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {success && <div className="alert alert-success">{success}</div>}

      <section className="panel operator-panel">
        <h2>Operator LICK Headers</h2>
        <p className="panel-copy">These endpoints require signed live headers. Paste them explicitly so the browser uses the same execution contract as the backend operators.</p>
        <div className="field-grid">
          <div className="field-row"><label htmlFor="lick-ts">x-lick-ts</label><input id="lick-ts" value={lickTs} onChange={(e) => setLickTs(e.target.value)} placeholder="Unix timestamp" /></div>
          <div className="field-row"><label htmlFor="lick-sig">x-lick-sig</label><input id="lick-sig" value={lickSig} onChange={(e) => setLickSig(e.target.value)} placeholder="LICK signature" /></div>
        </div>
      </section>

      <div className="ncd-grid two-column">
        <section className="panel">
          <div className="panel-header">
            <h2>CoreLedger Deposits</h2>
            <button onClick={loadDeposits} className="primary-btn" disabled={loadingDeposits}>{loadingDeposits ? 'Loading...' : 'Refresh Deposits'}</button>
          </div>
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Deposit</th>
                  <th>Bank</th>
                  <th>Amount</th>
                  <th>ISIN</th>
                  <th>Status</th>
                  <th>Binder</th>
                </tr>
              </thead>
              <tbody>
                {deposits.map((deposit) => (
                  <tr key={deposit.deposit_id}>
                    <td>{deposit.deposit_id}</td>
                    <td>{deposit.bank_name || deposit.bank_id}</td>
                    <td>{deposit.currency} {deposit.amount}</td>
                    <td>{deposit.ncd_isin || 'Pending'}</td>
                    <td>{deposit.status}</td>
                    <td>
                      <SovereignBinderButton
                        binderType="instrument"
                        title={`${deposit.deposit_id} deposit binder`}
                        primaryId={deposit.deposit_id}
                        subtitle={`CoreLedger courtesy deposit binder for ${deposit.bank_name || deposit.bank_id}`}
                        badges={deposit.badges || ncdBadges}
                        data={deposit}
                        label="Binder"
                      />
                    </td>
                  </tr>
                ))}
                {deposits.length === 0 && (
                  <tr><td colSpan={6} className="empty-state">No live deposits loaded.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </section>

        <section className="panel">
          <div className="panel-header">
            <h2>Clearstream Registry</h2>
            <button onClick={loadIsins} className="primary-btn" disabled={loadingIsins}>{loadingIsins ? 'Loading...' : 'Refresh ISINs'}</button>
          </div>
          <form onSubmit={searchIsins} className="search-row">
            <input value={searchQuery} onChange={(e) => setSearchQuery(e.target.value)} placeholder="Search by ISIN, issuer, holder, reference, anchor" />
            <button type="submit" className="primary-btn" disabled={searching}>{searching ? 'Searching...' : 'Search'}</button>
          </form>
          <div className="data-table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>ISIN</th>
                  <th>Issuer</th>
                  <th>Type</th>
                  <th>Face Value</th>
                  <th>Status</th>
                  <th>Binder</th>
                </tr>
              </thead>
              <tbody>
                {(searchResults.length > 0 ? searchResults : isins).map((isin) => (
                  <tr key={isin.isin}>
                    <td>{isin.isin}</td>
                    <td>{isin.issuer_name}</td>
                    <td>{isin.instrument_type}</td>
                    <td>{isin.currency} {isin.face_value}</td>
                    <td>{isin.status}</td>
                    <td>
                      <SovereignBinderButton
                        binderType="instrument"
                        title={`${isin.isin} ISIN binder`}
                        primaryId={isin.isin}
                        subtitle={`Clearstream registry binder for ${isin.issuer_name}`}
                        badges={isin.badges || ncdBadges}
                        data={isin}
                        label="Binder"
                      />
                    </td>
                  </tr>
                ))}
                {(searchResults.length > 0 ? searchResults : isins).length === 0 && (
                  <tr><td colSpan={6} className="empty-state">No live ISIN records loaded.</td></tr>
                )}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <div className="ncd-grid two-column">
        <section className="panel">
          <h2>Create Courtesy Deposit</h2>
          <form onSubmit={createDeposit} className="form-stack">
            <div className="field-grid">
              <div className="field-row"><label htmlFor="deposit-bank-id">Bank ID</label><input id="deposit-bank-id" value={depositForm.bankId} onChange={(e) => setDepositForm({ ...depositForm, bankId: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="deposit-bank-name">Bank Name</label><input id="deposit-bank-name" value={depositForm.bankName} onChange={(e) => setDepositForm({ ...depositForm, bankName: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="deposit-bank-swift">Bank SWIFT</label><input id="deposit-bank-swift" value={depositForm.bankSwift} onChange={(e) => setDepositForm({ ...depositForm, bankSwift: e.target.value.toUpperCase() })} /></div>
              <div className="field-row"><label htmlFor="deposit-bank-lei">Bank LEI</label><input id="deposit-bank-lei" value={depositForm.bankLei} onChange={(e) => setDepositForm({ ...depositForm, bankLei: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="deposit-country">Country</label><input id="deposit-country" value={depositForm.bankCountry} onChange={(e) => setDepositForm({ ...depositForm, bankCountry: e.target.value.toUpperCase() })} /></div>
              <div className="field-row"><label htmlFor="deposit-amount">Amount</label><input id="deposit-amount" type="number" min="0" step="0.01" value={depositForm.amount} onChange={(e) => setDepositForm({ ...depositForm, amount: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="deposit-currency">Currency</label><input id="deposit-currency" value={depositForm.currency} onChange={(e) => setDepositForm({ ...depositForm, currency: e.target.value.toUpperCase() })} required /></div>
              <div className="field-row"><label htmlFor="deposit-isin">NCD ISIN</label><input id="deposit-isin" value={depositForm.ncdIsin} onChange={(e) => setDepositForm({ ...depositForm, ncdIsin: e.target.value.toUpperCase() })} /></div>
              <div className="field-row"><label htmlFor="deposit-face-value">Face Value</label><input id="deposit-face-value" type="number" min="0" step="0.01" value={depositForm.ncdFaceValue} onChange={(e) => setDepositForm({ ...depositForm, ncdFaceValue: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="deposit-maturity-years">Maturity Years</label><input id="deposit-maturity-years" type="number" min="1" value={depositForm.ncdMaturityYears} onChange={(e) => setDepositForm({ ...depositForm, ncdMaturityYears: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="deposit-interest-rate">Interest Rate</label><input id="deposit-interest-rate" type="number" min="0" step="0.01" value={depositForm.ncdInterestRate} onChange={(e) => setDepositForm({ ...depositForm, ncdInterestRate: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="deposit-depositor-name">Depositor Name</label><input id="deposit-depositor-name" value={depositForm.depositorName} onChange={(e) => setDepositForm({ ...depositForm, depositorName: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="deposit-depositor-registration">Depositor Registration</label><input id="deposit-depositor-registration" value={depositForm.depositorRegistration} onChange={(e) => setDepositForm({ ...depositForm, depositorRegistration: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="deposit-depositor-lei">Depositor LEI</label><input id="deposit-depositor-lei" value={depositForm.depositorLei} onChange={(e) => setDepositForm({ ...depositForm, depositorLei: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="deposit-reference">Reference</label><input id="deposit-reference" value={depositForm.reference} onChange={(e) => setDepositForm({ ...depositForm, reference: e.target.value })} /></div>
            </div>
            <label className="checkbox-row"><input type="checkbox" checked={depositForm.clearstreamRegistered} onChange={(e) => setDepositForm({ ...depositForm, clearstreamRegistered: e.target.checked })} /> Clearstream registered</label>
            <button type="submit" className="primary-btn" disabled={submittingDeposit}>{submittingDeposit ? 'Submitting...' : 'Create Deposit'}</button>
          </form>
        </section>

        <section className="panel">
          <h2>Register ISIN</h2>
          <form onSubmit={registerIsin} className="form-stack">
            <div className="field-grid">
              <div className="field-row"><label htmlFor="isin-code">ISIN</label><input id="isin-code" value={isinForm.isin} onChange={(e) => setIsinForm({ ...isinForm, isin: e.target.value.toUpperCase() })} required /></div>
              <div className="field-row"><label htmlFor="isin-issuer-name">Issuer Name</label><input id="isin-issuer-name" value={isinForm.issuerName} onChange={(e) => setIsinForm({ ...isinForm, issuerName: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="isin-issuer-lei">Issuer LEI</label><input id="isin-issuer-lei" value={isinForm.issuerLei} onChange={(e) => setIsinForm({ ...isinForm, issuerLei: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="isin-issuer-swift">Issuer SWIFT</label><input id="isin-issuer-swift" value={isinForm.issuerSwift} onChange={(e) => setIsinForm({ ...isinForm, issuerSwift: e.target.value.toUpperCase() })} /></div>
              <div className="field-row"><label htmlFor="isin-country">Country</label><input id="isin-country" value={isinForm.country} onChange={(e) => setIsinForm({ ...isinForm, country: e.target.value.toUpperCase() })} required /></div>
              <div className="field-row"><label htmlFor="isin-type">Instrument Type</label><input id="isin-type" value={isinForm.instrumentType} onChange={(e) => setIsinForm({ ...isinForm, instrumentType: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="isin-face-value">Face Value</label><input id="isin-face-value" type="number" min="0" step="0.01" value={isinForm.faceValue} onChange={(e) => setIsinForm({ ...isinForm, faceValue: e.target.value })} required /></div>
              <div className="field-row"><label htmlFor="isin-currency">Currency</label><input id="isin-currency" value={isinForm.currency} onChange={(e) => setIsinForm({ ...isinForm, currency: e.target.value.toUpperCase() })} required /></div>
              <div className="field-row"><label htmlFor="isin-interest-rate">Interest Rate</label><input id="isin-interest-rate" type="number" min="0" step="0.01" value={isinForm.interestRate} onChange={(e) => setIsinForm({ ...isinForm, interestRate: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="isin-participant-id">Participant ID</label><input id="isin-participant-id" value={isinForm.participantId} onChange={(e) => setIsinForm({ ...isinForm, participantId: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="isin-reference">Reference</label><input id="isin-reference" value={isinForm.reference} onChange={(e) => setIsinForm({ ...isinForm, reference: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="isin-holder-name">Holder Name</label><input id="isin-holder-name" value={isinForm.holderName} onChange={(e) => setIsinForm({ ...isinForm, holderName: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="isin-ncd-id">NCD ID</label><input id="isin-ncd-id" value={isinForm.ncdId} onChange={(e) => setIsinForm({ ...isinForm, ncdId: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="isin-coreledger-isin">CoreLedger ISIN</label><input id="isin-coreledger-isin" value={isinForm.coreledgerIsin} onChange={(e) => setIsinForm({ ...isinForm, coreledgerIsin: e.target.value.toUpperCase() })} /></div>
              <div className="field-row"><label htmlFor="isin-deposit-reference">Deposit Reference</label><input id="isin-deposit-reference" value={isinForm.depositReference} onChange={(e) => setIsinForm({ ...isinForm, depositReference: e.target.value })} /></div>
              <div className="field-row"><label htmlFor="isin-csd-reference">CSD Reference</label><input id="isin-csd-reference" value={isinForm.csdReference} onChange={(e) => setIsinForm({ ...isinForm, csdReference: e.target.value })} /></div>
            </div>
            <button type="submit" className="primary-btn" disabled={submittingIsin}>{submittingIsin ? 'Submitting...' : 'Register ISIN'}</button>
          </form>
        </section>
      </div>
    </div>
  );
};

export default NcdManagement;