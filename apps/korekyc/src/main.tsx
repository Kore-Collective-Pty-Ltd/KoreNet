import React, { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { Capacitor } from '@capacitor/core';
import { ArrowLeft, ArrowRight, Check, ClipboardCheck, Download, FileCheck2, Fingerprint, History,
  Activity, LogIn, LogOut, Plus, RefreshCw, Settings2, ShieldCheck, Trash2, UserRound, WifiOff, X } from 'lucide-react';
import '@fontsource/manrope/400.css';
import '@fontsource/manrope/600.css';
import '@fontsource/manrope/700.css';
import '@fontsource/space-grotesk/600.css';
import { registerSW } from 'virtual:pwa-register';
import { api, apiBase, ApiError, clearPendingRequests, getSessionGeneration, hasAccessToken, kyc, saveApiOrigin, setAccessToken } from './client';
import { initializeAuth, nativeSignIn, signIn, signOut } from './auth';
import { Capture } from './Capture';
import type { AuditEvent, CaseRecord, Configuration, EvidenceKind, OperationsStatus, Profile } from './types';
import './style.css';

const emptyProfile: Profile = { fullName: '', dateOfBirth: '', country: '', address: '', documentType: 'passport', idNumber: '' };
const steps = ['Your details', 'Identity documents', 'Selfie', 'Submit'];
const statusLabel = (value: string) => value === 'approved' ? 'Documentary review approved' : value.replaceAll('_', ' ');
interface InstallEvent extends Event { prompt(): Promise<void>; userChoice: Promise<{ outcome: string }>; }

function KoreKYC() {
  const [config, setConfig] = useState<Configuration | null>(null);
  const [signedIn, setSignedIn] = useState(false);
  const [roles, setRoles] = useState<string[]>([]);
  const [tab, setTab] = useState<'application' | 'cases' | 'review' | 'operations'>('application');
  const [operationsStatus, setOperationsStatus] = useState<OperationsStatus | null>(null);
  const [step, setStep] = useState(0);
  const [record, setRecord] = useState<CaseRecord | null>(null);
  const [profile, setProfile] = useState<Profile>({ ...emptyProfile });
  const [consent, setConsent] = useState(false);
  const [biometricConsent, setBiometricConsent] = useState(false);
  const [cases, setCases] = useState<CaseRecord[]>([]);
  const [events, setEvents] = useState<AuditEvent[]>([]);
  const [showHistory, setShowHistory] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<{ text: string; correlationId?: string; status?: number } | null>(null);
  const [notice, setNotice] = useState('');
  const [online, setOnline] = useState(navigator.onLine);
  const [install, setInstall] = useState<InstallEvent | null>(null);
  const [updateReady, setUpdateReady] = useState(false);
  const [decision, setDecision] = useState('changes_requested');
  const [reason, setReason] = useState('');
  const [acknowledged, setAcknowledged] = useState(false);
  const [loadingConfig, setLoadingConfig] = useState(true);
  const [connectionOpen, setConnectionOpen] = useState(false);
  const [serviceOrigin, setServiceOrigin] = useState(apiBase);
  const [statusFilter, setStatusFilter] = useState('');
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loadedCases, setLoadedCases] = useState(false);
  const [captureVersion, setCaptureVersion] = useState(0);
  const [withdrawOpen, setWithdrawOpen] = useState(false);
  const [withdrawReason, setWithdrawReason] = useState('');
  const [holdReason, setHoldReason] = useState('');
  const pendingPhotos = useRef(new Set<EvidenceKind>());
  const busyAction = useRef(false);
  const updateServiceWorker = useRef<((reloadPage?: boolean) => Promise<void>) | null>(null);
  const mainHeading = useRef<HTMLHeadingElement>(null);
  const generation = getSessionGeneration();

  const fail = (caught: unknown) => {
    const failure = caught instanceof ApiError ? caught : null;
    if (generation !== getSessionGeneration() || failure?.code === 'stale_session') return;
    setError({ text: failure?.message || 'The action could not complete. Check permissions and try again.', correlationId: failure?.correlationId, status: failure?.status });
    if (failure?.status === 401) setAccessToken(null);
  };
  const allowed = Boolean(signedIn && config?.configured && online);
  const editable = !record || (['draft', 'changes_requested'].includes(record.status) && !record.legalHold?.active);
  const applicant = roles.includes('Kyc.Applicant');
  const evidenceReady = (kind: EvidenceKind) => Boolean(record?.evidence.some(item => item.kind === kind));
  const documentsReady = evidenceReady('identity_front') && evidenceReady('address') &&
    (profile.documentType !== 'identity_card' || evidenceReady('identity_back'));
  const profileDirty = JSON.stringify(profile) !== JSON.stringify(record?.profile || emptyProfile);
  const unsaved = profileDirty || (!record && (consent || biometricConsent)) || Boolean(reason || withdrawReason || holdReason) || acknowledged;

  function discardUnsent() {
    pendingPhotos.current.clear(); setCaptureVersion(value => value + 1);
    setProfile({ ...(record?.profile || emptyProfile) });
    if (!record) { setConsent(false); setBiometricConsent(false); }
    setReason(''); setWithdrawReason(''); setHoldReason(''); setAcknowledged(false); setWithdrawOpen(false);
  }
  function mayLeave() {
    if (busyAction.current) return false;
    if ((unsaved || pendingPhotos.current.size > 0) && !window.confirm('Discard unsaved changes and unsent photos?')) return false;
    discardUnsent();
    return true;
  }
  function navigate(next: typeof tab) {
    if (next === tab || !mayLeave()) return;
    setTab(next); setShowHistory(false); setEvents([]); setError(null); setNotice('');
    if (next === 'review' || tab === 'review') { setRecord(null); setProfile({ ...emptyProfile }); setStep(0); }
    if (next === 'operations') { setOperationsStatus(null); void loadOperations(); }
    else if (next !== 'application') { setCases([]); setNextCursor(null); setLoadedCases(false); setStatusFilter(''); void loadCases(next === 'review', '', ''); }
  }
  function moveStep(next: number) { if (mayLeave()) setStep(next); }
  function trackPhotoClick(event: React.MouseEvent, kind: EvidenceKind) {
    const button = (event.target as HTMLElement).closest('button');
    if (!button || button.disabled) return;
    if (button.getAttribute('aria-label') === 'Discard photo') pendingPhotos.current.delete(kind);
    else if (button.textContent?.trim() === 'Camera') pendingPhotos.current.add(kind);
  }

  useEffect(() => {
    const onSessionChanged = () => {
      setSignedIn(hasAccessToken()); setRoles([]); setRecord(null); setProfile({ ...emptyProfile });
      setCases([]); setEvents([]); setShowHistory(false); setConsent(false); setBiometricConsent(false);
      setStep(0); setTab('application'); setReason(''); setAcknowledged(false); setDecision('changes_requested');
      setWithdrawOpen(false); setWithdrawReason(''); setNextCursor(null); setStatusFilter(''); setLoadedCases(false);
      setHoldReason('');
      setOperationsStatus(null);
      pendingPhotos.current.clear(); setCaptureVersion(value => value + 1); busyAction.current = false; setBusy(false);
      setNotice(''); setError(hasAccessToken() ? null : { text: 'Your session ended. Sign in again to continue. Displayed personal data has been cleared.' });
      clearPendingRequests();
    };
    window.addEventListener('korekyc:session-changed', onSessionChanged);
    return () => window.removeEventListener('korekyc:session-changed', onSessionChanged);
  }, []);

  useEffect(() => {
    const beforeUnload = (event: BeforeUnloadEvent) => {
      if (hasAccessToken() && (unsaved || pendingPhotos.current.size > 0 || busyAction.current)) { event.preventDefault(); event.returnValue = ''; }
    };
    window.addEventListener('beforeunload', beforeUnload);
    return () => window.removeEventListener('beforeunload', beforeUnload);
  }, [unsaved]);

  useEffect(() => { mainHeading.current?.focus(); }, [tab, step, signedIn]);

  useEffect(() => {
    const onOnline = () => setOnline(true);
    const onOffline = () => setOnline(false);
    const onInstall = (event: Event) => { event.preventDefault(); setInstall(event as InstallEvent); };
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    window.addEventListener('beforeinstallprompt', onInstall);
    void kyc.config().then(async data => {
      setConfig(data);
      await initializeAuth(data, setSignedIn, fail);
    }).catch(fail).finally(() => setLoadingConfig(false));
    return () => {
      window.removeEventListener('online', onOnline); window.removeEventListener('offline', onOffline);
      window.removeEventListener('beforeinstallprompt', onInstall);
    };
  }, []);

  useEffect(() => {
    let active = true;
    if (signedIn) void kyc.session().then(session => { if (active && generation === getSessionGeneration()) setRoles(session.roles); }).catch(caught => { if (active) fail(caught); });
    else { setRoles([]); setRecord(null); setProfile({ ...emptyProfile }); setCases([]); setEvents([]); setConsent(false); setBiometricConsent(false); setStep(0); clearPendingRequests(); }
    return () => { active = false; };
  }, [signedIn, generation]);

  async function act(action: (current: () => boolean) => Promise<void>): Promise<boolean> {
    if (busyAction.current || generation !== getSessionGeneration()) return false;
    const current = () => generation === getSessionGeneration();
    busyAction.current = true;
    setBusy(true); setError(null); setNotice('');
    try { await action(current); return current(); }
    catch (caught) { if (current()) fail(caught); return false; }
    finally { if (current()) { busyAction.current = false; setBusy(false); } }
  }

  async function loadCases(review = tab === 'review', cursor = '', status = statusFilter) {
    await act(async current => {
      const result = await kyc.page(review, cursor, status);
      if (!current()) return;
      setCases(previous => cursor ? [...previous.filter(value => !result.items.some(item => item.id === value.id)), ...result.items] : result.items);
      setNextCursor(result.nextCursor); setLoadedCases(true);
    });
  }
  async function loadOperations() {
    await act(async current => {
      const result = await api<OperationsStatus>('/api/operations');
      if (current()) setOperationsStatus(result);
    });
  }
  function openCase(value: CaseRecord, review = false) {
    if (!mayLeave()) return;
    setRecord(value); setProfile({ ...value.profile }); setConsent(true); setBiometricConsent(true);
    setStep(0); setReason(''); setAcknowledged(false); setShowHistory(false); setEvents([]);
    if (!review) setTab('application');
  }
  function newCase() {
    if (!mayLeave()) return;
    setRecord(null); setProfile({ ...emptyProfile }); setStep(0); setConsent(false); setBiometricConsent(false);
    setShowHistory(false); setEvents([]); setError(null); setNotice(''); setTab('application');
  }
  async function upload(kind: EvidenceKind, image: Blob) {
    if (!record) return false;
    return act(async current => {
      const result = await kyc.upload(record, kind, image);
      if (!current()) return;
      setRecord(result); pendingPhotos.current.delete(kind); setNotice('Photo received. Verification pending.');
    });
  }
  async function reloadRecord() {
    if (!record || !mayLeave()) return;
    await act(async current => {
      const result = await kyc.get(record.id);
      if (!current()) return;
      setRecord(result); setProfile({ ...result.profile }); setEvents([]); setShowHistory(false); setNotice('Latest application loaded.');
    });
  }

  return <div className="app-shell">
    <a className="skip-link" href="#workspace-main">Skip to main content</a>
    <header className="topbar">
      <a className="brand" href="/" aria-label="KoreKYC home" onClick={event => { event.preventDefault(); navigate('application'); }}><img src="/icon-192.png" alt="" /><span>Kore<span className="brand-accent">KYC</span><small>KORENATION</small></span></a>
      <div className="top-actions">
        {Capacitor.isNativePlatform() && <button className="icon-button" title="Connection settings" aria-label="Connection settings" disabled={busy || signedIn} onClick={() => setConnectionOpen(true)}><Settings2 size={19} /></button>}
        <span className={`connection ${online ? '' : 'offline'}`}><span />{online ? 'Online' : 'Offline'}</span>
        {install && <button className="icon-button" title="Install KoreKYC" aria-label="Install KoreKYC" onClick={() => void act(async () => {
          await install.prompt(); if ((await install.userChoice).outcome === 'accepted') setInstall(null);
        })}><Download size={19} /></button>}
        <button className="secondary" disabled={busy || loadingConfig || !config?.configured} onClick={() => { if (signedIn && !mayLeave()) return; void act(async () => {
          if (signedIn) { await signOut(); }
          else if (Capacitor.isNativePlatform()) await nativeSignIn(config!);
          else await signIn();
        }); }}>{signedIn ? <LogOut size={16} /> : <LogIn size={16} />}{signedIn ? 'Sign out' : 'Sign in'}</button>
      </div>
    </header>
    <div className="workspace">
      <aside className="sidebar">
        <p className="eyebrow">IDENTITY WORKSPACE</p>
        <nav aria-label="Main navigation">
          <button className={tab === 'application' ? 'nav-item active' : 'nav-item'} aria-current={tab === 'application' ? 'page' : undefined} disabled={busy} onClick={() => navigate('application')}><UserRound size={19} />Onboarding</button>
          <button className={tab === 'cases' ? 'nav-item active' : 'nav-item'} aria-current={tab === 'cases' ? 'page' : undefined} disabled={!signedIn || busy} onClick={() => navigate('cases')}><FileCheck2 size={19} />My applications</button>
          {roles.includes('Kyc.Reviewer') && <button className={tab === 'review' ? 'nav-item active' : 'nav-item'} aria-current={tab === 'review' ? 'page' : undefined} disabled={busy} onClick={() => navigate('review')}><ClipboardCheck size={19} />Review queue</button>}
          {roles.includes('Kyc.Reviewer') && <button className={tab === 'operations' ? 'nav-item active' : 'nav-item'} aria-current={tab === 'operations' ? 'page' : undefined} disabled={busy} onClick={() => navigate('operations')}><Activity size={19} />Operations</button>}
        </nav>
        <div className="sidebar-bottom"><ShieldCheck size={23} /><strong>Identity. With evidence.</strong><span>KoreNation Sovereign Grade</span><small>KoreKYC / 77.7.7 · OMEGA_FULL</small></div>
      </aside>
      <main id="workspace-main" tabIndex={-1} aria-busy={busy}>
        {!online && <div className="banner warning" role="status"><WifiOff size={18} />Offline. New photos are unsent and remain in memory until this screen closes.</div>}
        {!loadingConfig && !config?.configured && <div className="banner warning" role="status"><ShieldCheck size={19} />Setup required: sign-in, privacy policy and evidence storage are not configured.</div>}
        {error && <div className="banner error" role="alert"><div>{error.text}{error.status === 409 && <p>This application changed. Reload its latest revision before trying the action again.</p>}{error.correlationId && <small>Reference: {error.correlationId}</small>}</div>
          {allowed && <div className="button-row">{record && <button className="secondary" disabled={busy} onClick={() => void reloadRecord()}><RefreshCw size={17} />Reload application</button>}{tab !== 'application' && <button className="secondary" disabled={busy} onClick={() => void loadCases()}><RefreshCw size={17} />Retry search</button>}</div>}
          <button className="icon-button" title="Dismiss error" aria-label="Dismiss error" onClick={() => setError(null)}><X size={18} /></button></div>}
        {notice && <div className="banner success" role="status"><Check size={18} />{notice}</div>}
        {updateReady && <div className="banner warning" role="status"><span>An app update is available.</span><button className="secondary" disabled={busy} onClick={() => {
          if (!mayLeave()) return;
          void act(async () => { await updateServiceWorker.current?.(true); });
        }}><RefreshCw size={17} />Reload update</button></div>}
        <div className="page-heading"><div><p className="eyebrow">KOREKYC / OMEGA_FULL</p><h1 ref={mainHeading} tabIndex={-1}>{tab === 'operations' ? 'Operational status' : tab === 'review' ? 'Review applications' : tab === 'cases' ? 'My applications' : 'Your identity, on record.'}</h1></div>
          {signedIn && applicant && <button className="secondary" disabled={busy} onClick={newCase}><Plus size={17} />New application</button>}
        </div>
        {tab === 'operations' && roles.includes('Kyc.Reviewer') && <section className="form-section" aria-label="Operational status">
          <div className="section-heading"><h2>Service signals</h2><button className="icon-button" title="Refresh operations" aria-label="Refresh operations" disabled={busy || !allowed} onClick={() => void loadOperations()}><RefreshCw size={18} /></button></div>
          {!operationsStatus ? <p role="status">{busy ? 'Loading signals' : 'Signals unavailable'}</p> : <>
            <dl className="summary-grid"><div><dt>Database</dt><dd>{operationsStatus.database}</dd></div><div><dt>Audit delivery</dt><dd>{operationsStatus.delivery}</dd></div>
              <div><dt>Recent authentication</dt><dd>{operationsStatus.authentication}</dd></div><div><dt>Pending audit events</dt><dd>{operationsStatus.outbox?.pending ?? 'Unknown'}</dd></div>
              <div><dt>Last delivery</dt><dd>{operationsStatus.lastDeliveryAt ? new Date(operationsStatus.lastDeliveryAt).toLocaleString() : 'Not observed'}</dd></div>
              <div><dt>Failure</dt><dd>{operationsStatus.failureCode || 'None recorded'}</dd></div></dl>
            <h2>Downstream integrations</h2><dl className="verification-state">{operationsStatus.downstreamConsumers.map(consumer => <div key={consumer.name}><dt>{consumer.name}</dt><dd>{consumer.state}</dd></div>)}</dl>
            <div className="record-footer"><span className="meta">{operationsStatus.fanOutTopics.length ? operationsStatus.fanOutTopics.join(', ') : 'No optional fan-out configured'}</span></div>
          </>}
        </section>}
        {signedIn && (tab === 'cases' || tab === 'review') && <section className="case-list" aria-label="Application search">
          <div className="section-heading"><h2>{tab === 'review' ? 'Case register' : 'Saved applications'}</h2><button className="icon-button" aria-label="Refresh applications" title="Refresh applications" disabled={busy || !allowed} onClick={() => void loadCases()}><RefreshCw size={18} /></button></div>
          <form className="case-search" onSubmit={event => { event.preventDefault(); if (!mayLeave()) return; setCases([]); setNextCursor(null); setLoadedCases(false); void loadCases(); }}>
            <label>Application status<select value={statusFilter} disabled={busy || !allowed} onChange={event => { setStatusFilter(event.target.value); setNextCursor(null); setCases([]); setLoadedCases(false); }}><option value="">All statuses</option>{['draft', 'submitted', 'changes_requested', 'approved', 'rejected', 'withdrawn'].map(status => <option key={status} value={status}>{statusLabel(status)}</option>)}</select></label>
            <button className="secondary" type="submit" disabled={busy || !allowed}><RefreshCw size={17} />Search applications</button>
          </form>
          {!cases.length ? <div className="empty-state" role="status"><FileCheck2 size={32} /><h3>{busy ? 'Loading applications' : loadedCases ? 'No matching applications' : 'No applications loaded'}</h3></div> :
            <ul className="case-table">{cases.map(value => <li key={value.id}><button className={`case-row ${record?.id === value.id ? 'selected' : ''}`} disabled={busy || !allowed} aria-pressed={record?.id === value.id}
              onClick={() => openCase(value, tab === 'review')}><span><strong>{value.profile.fullName}</strong><small>{value.id}</small></span><span className={`status-tag ${value.status}`}>{statusLabel(value.status)}</span><ArrowRight size={18} /></button></li>)}</ul>}
          {nextCursor && <button className="secondary" disabled={busy || !allowed} onClick={() => void loadCases(tab === 'review', nextCursor)}><ArrowRight size={17} />Load more applications</button>}
        </section>}
        {(tab === 'application' || (tab === 'review' && record)) && <>
          <div className="case-meta"><span>{record ? `Case ${record.id}` : 'New application'}</span><span className={`status-tag ${record?.status || 'draft'}`}>{statusLabel(record?.status || 'draft')}</span></div>
          {record?.decision && <div className="banner warning"><div><strong>{statusLabel(record.decision.outcome)}</strong><p>{record.decision.reason}</p></div></div>}
          {tab === 'application' && editable && <ol className="steps" aria-label="Onboarding progress">{steps.map((label, index) => <li key={label} aria-current={step === index ? 'step' : undefined} className={step === index ? 'current' : step > index ? 'complete' : ''}><span>{step > index ? <Check size={15} /> : String(index + 1).padStart(2, '0')}</span><strong>{label}</strong></li>)}</ol>}
          {(step === 0 || !editable || tab === 'review') && <section className="form-section">
            <div className="section-heading"><h2>Applicant details</h2><UserRound size={20} /></div>
            <form onSubmit={event => { event.preventDefault(); void act(async current => {
              const result = record ? await kyc.update(record, profile) : await kyc.create(profile, config!.noticeVersion!);
              if (!current()) return;
              setRecord(result); setProfile({ ...result.profile }); setStep(1); setNotice('Details saved.');
            }); }}>
              <fieldset disabled={!allowed || !applicant || !editable || tab === 'review' || busy}>
                <div className="field-grid">
                  <label className="wide">Full legal name<input autoComplete="name" name="fullName" maxLength={160} required minLength={2} value={profile.fullName} onChange={event => setProfile({ ...profile, fullName: event.target.value })} /></label>
                  <label>Date of birth<input type="date" autoComplete="bday" required max={new Date(Date.now() - 86400000).toISOString().slice(0, 10)} value={profile.dateOfBirth} onChange={event => setProfile({ ...profile, dateOfBirth: event.target.value })} /></label>
                  <label>Country code<input autoComplete="country" required pattern="[A-Z]{2}" maxLength={2} placeholder="ZA" value={profile.country} onChange={event => setProfile({ ...profile, country: event.target.value.toUpperCase() })} /></label>
                  <label className="wide">Identity number<input autoComplete="off" required minLength={4} maxLength={30} inputMode="numeric"
                    pattern={profile.country === 'ZA' ? '\\d{13}' : '[A-Za-z0-9][A-Za-z0-9 -]{3,29}'}
                    title={profile.country === 'ZA' ? 'South African ID: 13 digits (YYMMDDSSSSCAZ)' : 'Passport or national identity number'}
                    placeholder={profile.country === 'ZA' ? '13-digit ID number' : 'Identity number'}
                    value={profile.idNumber} onChange={event => setProfile({ ...profile, idNumber: event.target.value })} />
                    <small className="field-hint">{profile.country === 'ZA' ? 'The 13-digit number on your green barcoded ID or smart ID card.' : 'The number on your passport or national identity document.'}</small></label>
                  <label className="wide">Residential address<textarea autoComplete="street-address" required minLength={10} maxLength={500} rows={3} value={profile.address} onChange={event => setProfile({ ...profile, address: event.target.value })} /></label>
                  <label className="wide">Identity document<select value={profile.documentType} onChange={event => setProfile({ ...profile, documentType: event.target.value as Profile['documentType'] })}><option value="passport">Passport</option><option value="identity_card">Identity card</option></select></label>
                </div>
                {!record && <div className="consent-section">
                  <details><summary>Privacy notice {config?.noticeVersion || '(not configured)'}</summary><div className="privacy-text">{config?.privacyNotice || 'No approved privacy notice has been configured.'}</div></details>
                  <label className="checkbox-label"><input type="checkbox" required checked={consent} onChange={event => setConsent(event.target.checked)} />I have read the privacy notice and consent to processing my identity documents for this application.</label>
                  <label className="checkbox-label"><input type="checkbox" required checked={biometricConsent} onChange={event => setBiometricConsent(event.target.checked)} />I explicitly consent to collecting and retaining my selfie as described in the privacy notice.</label>
                  {config?.retentionDays && <span className="meta">Evidence retention: {config.retentionDays} days from case creation.</span>}
                </div>}
                {editable && tab === 'application' && <div className="form-footer"><span className="meta">{record ? 'Saved draft' : 'Required fields'}</span><button className="primary" type="submit" disabled={!record && (!consent || !biometricConsent)}>{busy ? 'Saving' : 'Save and continue'}<ArrowRight size={17} /></button></div>}
              </fieldset>
            </form>
          </section>}
          {signedIn && (step === 1 || !editable || tab === 'review') && <section className="form-section">
            <div className="section-heading"><h2>Identity documents</h2><FileCheck2 size={20} /></div>
            <div className="evidence-grid">{(['identity_front', ...(profile.documentType === 'identity_card' ? ['identity_back'] : []), 'address'] as EvidenceKind[]).map(kind =>
              <div key={`${generation}:${captureVersion}:${record?.id}:${kind}`} onChangeCapture={event => { if (event.target instanceof HTMLInputElement && event.target.files?.length) pendingPhotos.current.add(kind); }} onClickCapture={event => trackPhotoClick(event, kind)}><Capture kind={kind} record={record} busy={busy} disabled={!allowed || !applicant || !editable || tab === 'review'} upload={upload} fail={fail} /></div>)}</div>
            {editable && tab === 'application' && <div className="form-footer"><button className="secondary" onClick={() => moveStep(0)} disabled={busy}><ArrowLeft size={17} />Back</button><button className="primary" disabled={!allowed || busy || !documentsReady} onClick={() => moveStep(2)}>Continue<ArrowRight size={17} /></button></div>}
          </section>}
          {signedIn && (step === 2 || !editable || tab === 'review') && <section className="form-section">
            <div className="section-heading"><h2>Selfie evidence</h2><Fingerprint size={21} /></div>
            <div className="selfie-layout"><div key={`${generation}:${captureVersion}:${record?.id}:selfie`} onChangeCapture={event => { if (event.target instanceof HTMLInputElement && event.target.files?.length) pendingPhotos.current.add('selfie'); }} onClickCapture={event => trackPhotoClick(event, 'selfie')}><Capture kind="selfie" record={record} busy={busy} disabled={!allowed || !applicant || !editable || tab === 'review'} upload={upload} fail={fail} /></div>
              <dl className="verification-state"><div><dt>Selfie</dt><dd>{evidenceReady('selfie') ? 'Received' : 'Not received'}</dd></div><div><dt>Liveness</dt><dd>{record?.biometric.liveness === true ? 'Verified by provider' : record?.biometric.liveness === false ? 'Failed' : 'Not verified'}</dd></div><div><dt>Face match</dt><dd>{record?.biometric.faceMatch === true ? 'Verified by provider' : record?.biometric.faceMatch === false ? 'Failed' : 'Not verified'}</dd></div><div><dt>Verification provider</dt><dd>{record?.biometric.provider || (config?.biometricVerification === 'configured_unverified' ? 'Configured, not yet verified' : 'Not configured')}</dd></div></dl></div>
            {record?.status === 'submitted' && tab === 'application' && applicant && config?.biometricVerification === 'configured_unverified' && <div className="form-footer">
              <span className="meta">{statusLabel(record.biometric.status)}</span>
              <button className="secondary" disabled={!allowed || busy || record.legalHold?.active || ['verified', 'failed'].includes(record.biometric.status)} onClick={() => void act(async current => {
                const result = await kyc.verify(record, Boolean(record.biometric.sessionId) || ['pending', 'unavailable'].includes(record.biometric.status));
                if (current()) { setRecord(result); setNotice(`Verification status: ${statusLabel(result.biometric.status)}`); }
              })}><Fingerprint size={17} />{record.biometric.sessionId || ['pending', 'unavailable'].includes(record.biometric.status) ? 'Check verification' : 'Request verification'}</button>
            </div>}
            {editable && tab === 'application' && <div className="form-footer"><button className="secondary" onClick={() => moveStep(1)} disabled={busy}><ArrowLeft size={17} />Back</button><button className="primary" disabled={!allowed || busy || !evidenceReady('selfie')} onClick={() => moveStep(3)}>Continue<ArrowRight size={17} /></button></div>}
          </section>}
          {step === 3 && editable && tab === 'application' && <section className="form-section">
            <div className="section-heading"><h2>Review your application</h2><ClipboardCheck size={21} /></div>
            <dl className="summary-grid"><div><dt>Applicant</dt><dd>{profile.fullName}</dd></div><div><dt>Identity number</dt><dd>{profile.idNumber ? `••••${profile.idNumber.slice(-4)}` : 'Not captured'}</dd></div><div><dt>Document</dt><dd>{profile.documentType === 'passport' ? 'Passport' : 'Identity card'}</dd></div><div><dt>Evidence received</dt><dd>{record?.evidence.length || 0} files</dd></div><div><dt>Biometric verification</dt><dd>Not verified</dd></div></dl>
            <label className="checkbox-label"><input type="checkbox" checked={acknowledged} onChange={event => setAcknowledged(event.target.checked)} />I confirm these details and images are mine and are accurate.</label>
            <div className="form-footer"><button className="secondary" disabled={busy} onClick={() => moveStep(2)}><ArrowLeft size={17} />Back</button><button className="primary" disabled={!allowed || busy || !acknowledged || !documentsReady || !evidenceReady('selfie')} onClick={() => void act(async current => { const result = await kyc.submit(record!); if (!current()) return; setRecord(result); setAcknowledged(false); setNotice('Application submitted for human review.'); })}><Check size={17} />{busy ? 'Submitting' : 'Submit application'}</button></div>
          </section>}
          {tab === 'review' && record?.canReview && record.status === 'submitted' && <section className="form-section">
            <div className="section-heading"><h2>Documentary decision</h2><ClipboardCheck size={21} /></div>
            <label>Decision<select disabled={!allowed || busy} value={decision} onChange={event => setDecision(event.target.value)}><option value="changes_requested">Request changes</option><option value="rejected">Reject</option><option value="approved">Approve documentary review</option></select></label>
            <label>Review reason<textarea disabled={!allowed || busy} minLength={10} maxLength={1000} rows={3} value={reason} onChange={event => setReason(event.target.value)} /></label>
            <label className="checkbox-label"><input type="checkbox" disabled={!allowed || busy} checked={acknowledged} onChange={event => setAcknowledged(event.target.checked)} />This decision records documentary review only. It does not certify liveness or face matching.</label>
            <button className="primary" disabled={!allowed || busy || reason.trim().length < 10 || !acknowledged} onClick={() => void act(async current => {
              const result = await kyc.review(record, decision, reason);
              if (!current()) return;
              setRecord(result); setReason(''); setAcknowledged(false); setNotice('Review decision recorded.');
              const resultPage = await kyc.page(true, '', statusFilter);
              if (!current()) return;
              setCases(resultPage.items); setNextCursor(resultPage.nextCursor);
            })}><Check size={17} />Record decision</button>
          </section>}
          {tab === 'review' && record?.canReview && <section className="form-section">
            <div className="section-heading"><h2>Evidence retention</h2><ShieldCheck size={20} /></div>
            <p>{record.legalHold?.active ? 'Legal hold active' : 'No legal hold'}</p>
            <label>Legal hold reason<textarea minLength={10} maxLength={1000} rows={2} disabled={busy || !allowed} value={holdReason} onChange={event => setHoldReason(event.target.value)} /></label>
            <button className="secondary" disabled={busy || !allowed || holdReason.trim().length < 10} onClick={() => {
              if (!window.confirm(record.legalHold?.active ? 'Release the legal hold? Retention expiry will apply.' : 'Place this evidence on legal hold?')) return;
              void act(async current => {
                const result = await kyc.hold(record, !record.legalHold?.active, holdReason);
                if (current()) { setRecord({ ...record, ...result }); setHoldReason(''); setNotice('Legal hold updated.'); }
              });
            }}><ShieldCheck size={17} />{record.legalHold?.active ? 'Release legal hold' : 'Apply legal hold'}</button>
          </section>}
          {record && <section className="record-footer"><div><span className="meta">KoreID: {record.koreId || 'Not issued'}</span><span className="meta">{record.legalHold?.active ? 'Legal hold active' : `Retention ends ${new Date(record.expiresAt).toLocaleDateString()}`}</span></div><div className="button-row"><button className="secondary" disabled={busy || !allowed} onClick={() => void act(async current => {
            const result = await api<AuditEvent[]>(`/api/cases/${record.id}/history`);
            if (!current()) return;
            setEvents(result); setShowHistory(true);
          })}><History size={17} />Audit history</button>
            {tab === 'application' && applicant && ['draft', 'changes_requested', 'submitted'].includes(record.status) && <button className="secondary" disabled={busy || !allowed} aria-expanded={withdrawOpen} aria-controls="withdraw-application" onClick={() => { if (mayLeave()) setWithdrawOpen(true); }}><X size={17} />Withdraw application</button>}
            {tab === 'application' && applicant && editable && <button className="secondary" disabled={busy || !allowed} onClick={() => {
              if (!window.confirm('Delete this draft and its captured evidence? This cannot be undone.')) return;
              void act(async current => {
                await kyc.deleteDraft(record);
                if (current()) { setRecord(null); setProfile({ ...emptyProfile }); setStep(0); setConsent(false); setBiometricConsent(false); discardUnsent(); setProfile({ ...emptyProfile }); setEvents([]); setShowHistory(false); setNotice('Draft and evidence deleted.'); }
              });
            }}><Trash2 size={17} />Delete draft</button>}
          </div></section>}
          {withdrawOpen && record && <section id="withdraw-application" className="form-section" aria-labelledby="withdraw-heading">
            <h2 id="withdraw-heading">Withdraw this application?</h2><p>The application will leave the review workflow. Retention of existing evidence follows the privacy notice.</p>
            <form onSubmit={event => { event.preventDefault(); if (!window.confirm('Withdraw this application? This cannot be undone here.')) return; void act(async current => {
              const result = await kyc.withdraw(record, withdrawReason.trim());
              if (!current()) return;
              setRecord(result); setProfile({ ...result.profile }); setWithdrawReason(''); setWithdrawOpen(false); setNotice('Application withdrawn.');
            }); }}>
              <label>Withdrawal reason<textarea autoFocus required minLength={10} maxLength={1000} rows={3} disabled={busy || !allowed} value={withdrawReason} onChange={event => setWithdrawReason(event.target.value)} /></label>
              <div className="form-footer"><button className="secondary" type="button" disabled={busy} onClick={() => { setWithdrawOpen(false); setWithdrawReason(''); }}>Cancel withdrawal</button><button className="primary" type="submit" disabled={busy || !allowed || withdrawReason.trim().length < 10}><X size={17} />Confirm withdrawal</button></div>
            </form>
          </section>}
          {showHistory && <section className="audit-section"><h2>Audit history</h2>{events.map(event => <div className="audit-row" key={event.id}><span>{event.eventType}</span><time>{new Date(event.timestampUtc).toLocaleString()}</time><small>{event.correlationId}</small></div>)}</section>}
        </>}
        <footer className="page-footer"><span>KoreKYC</span><span>Biometric verification: {config?.biometricVerification === 'configured_unverified' ? 'provider configured' : 'not configured'}</span></footer>
      </main>
    </div>
    {connectionOpen && <div className="modal-backdrop"><section role="dialog" aria-modal="true" aria-label="Connection settings" className="camera-dialog">
      <div className="section-heading"><h2>Connection</h2><button className="icon-button" title="Close connection settings" aria-label="Close connection settings" onClick={() => setConnectionOpen(false)}><X size={18} /></button></div>
      <form onSubmit={event => { event.preventDefault(); try { saveApiOrigin(serviceOrigin); } catch (caught) { fail(caught); setConnectionOpen(false); } }}>
        <label>KoreKYC service URL<input type="url" required autoFocus placeholder="https://" value={serviceOrigin} onChange={event => setServiceOrigin(event.target.value)} /></label>
        <div className="form-footer"><button className="primary" type="submit"><Check size={17} />Save connection</button></div>
      </form>
    </section></div>}
    <ServiceWorker onUpdate={() => setUpdateReady(true)} onRegister={update => { updateServiceWorker.current = update; }} fail={fail} />
  </div>;
}

function ServiceWorker({ onUpdate, onRegister, fail }: { onUpdate: () => void; onRegister: (update: (reloadPage?: boolean) => Promise<void>) => void; fail: (error: unknown) => void }) {
  useEffect(() => {
    if (!Capacitor.isNativePlatform()) onRegister(registerSW({ onNeedRefresh: onUpdate, onRegisterError: fail }));
  }, []);
  return null;
}

createRoot(document.getElementById('root')!).render(<KoreKYC />);