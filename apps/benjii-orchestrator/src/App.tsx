import { useEffect, useRef, useState, type CSSProperties, type ChangeEvent } from 'react';
import type { AgentStep, BootState, MeshEvent, SettingsStatus, SettingsPatch } from './global';

interface ChatEntry {
  kind: 'user' | 'answer';
  text: string;
}

export function App(): JSX.Element {
  const [boot, setBoot] = useState<BootState | null>(null);
  const [bootError, setBootError] = useState<string | null>(null);
  const [chat, setChat] = useState<ChatEntry[]>([]);
  const [steps, setSteps] = useState<AgentStep[]>([]);
  const [mesh, setMesh] = useState<MeshEvent[]>([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [syncBusy, setSyncBusy] = useState(false);
  const [syncLog, setSyncLog] = useState('');
  const [signingIn, setSigningIn] = useState(false);
  const [showSettings, setShowSettings] = useState(false);
  const [koreIdInput, setKoreIdInput] = useState('');
  const streamRef = useRef<HTMLDivElement>(null);
  // Voice (TTS/STT) + file upload for the chat.
  const [speakOn, setSpeakOn] = useState(false);
  const [recording, setRecording] = useState(false);
  const [attachment, setAttachment] = useState<{ name: string; text: string } | null>(null);
  const mediaRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const fileRef = useRef<HTMLInputElement>(null);

  function blobToBase64(blob: Blob): Promise<string> {
    return new Promise((resolve, reject) => {
      const fr = new FileReader();
      fr.onload = () => resolve(String(fr.result).split(',')[1] || '');
      fr.onerror = reject;
      fr.readAsDataURL(blob);
    });
  }

  async function speak(text: string): Promise<void> {
    try {
      const r = await window.benjii.tts(text);
      if (r.ok && r.audioBase64) {
        const audio = new Audio(`data:${r.mimeType || 'audio/mpeg'};base64,${r.audioBase64}`);
        void audio.play();
      }
    } catch {
      /* voice is best-effort */
    }
  }

  async function toggleRecord(): Promise<void> {
    if (recording) {
      mediaRef.current?.stop();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      chunksRef.current = [];
      mr.ondataavailable = (e) => { if (e.data.size) chunksRef.current.push(e.data); };
      mr.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        const blob = new Blob(chunksRef.current, { type: mr.mimeType || 'audio/webm' });
        const b64 = await blobToBase64(blob);
        const r = await window.benjii.stt(b64, blob.type);
        if (r.ok && r.text) setInput((v) => (v ? v + ' ' : '') + r.text);
      };
      mr.start();
      mediaRef.current = mr;
      setRecording(true);
    } catch {
      setRecording(false);
    }
  }

  async function onFile(e: ChangeEvent<HTMLInputElement>): Promise<void> {
    const f = e.target.files?.[0];
    if (!f) return;
    const text = await f.text().catch(() => '');
    setAttachment({ name: f.name, text: text.slice(0, 200_000) });
    e.target.value = '';
  }

  async function submitKoreId(): Promise<void> {
    const id = koreIdInput.trim();
    if (!id) return;
    await window.benjii.setKoreId(id);
    setKoreIdInput('');
  }

  async function submitKoreId(): Promise<void> {
    const id = koreIdInput.trim();
    if (!id) return;
    await window.benjii.setKoreId(id);
    setKoreIdInput('');
  }

  async function doSignIn(): Promise<void> {
    const st = await window.benjii.authStatus();
    if (!st.configured && !st.disabled) {
      // No client id configured yet — send the operator to Settings to enter it.
      setShowSettings(true);
      return;
    }
    setSigningIn(true);
    try {
      await window.benjii.signIn();
    } finally {
      setSigningIn(false);
    }
  }

  async function doSync(target: 'github' | 'sharepoint' | 'both'): Promise<void> {
    setSyncBusy(true);
    setSyncLog(`Syncing ${target}…`);
    try {
      const r = await window.benjii.runSync(target);
      if (r.cancelled) { setSyncLog('Sync cancelled.'); return; }
      const lines = r.results
        .map((res) => `[${res.ok ? 'OK' : 'FAIL'}] ${res.target}\n  ${res.log.join('\n  ')}`)
        .join('\n\n');
      setSyncLog(lines || (r.ok ? 'Sync complete.' : 'Sync failed.'));
    } catch (e) {
      setSyncLog('Sync error: ' + String(e));
    } finally {
      setSyncBusy(false);
    }
  }

  async function doSignIn(): Promise<void> {
    const st = await window.benjii.authStatus();
    if (!st.configured && !st.disabled) {
      // No client id configured yet — send the operator to Settings to enter it.
      setShowSettings(true);
      return;
    }
    setSigningIn(true);
    try {
      await window.benjii.signIn();
    } finally {
      setSigningIn(false);
    }
  }

  async function doSync(target: 'github' | 'sharepoint' | 'both'): Promise<void> {
    setSyncBusy(true);
    setSyncLog(`Syncing ${target}…`);
    try {
      const r = await window.benjii.runSync(target);
      if (r.cancelled) { setSyncLog('Sync cancelled.'); return; }
      const lines = r.results
        .map((res) => `[${res.ok ? 'OK' : 'FAIL'}] ${res.target}\n  ${res.log.join('\n  ')}`)
        .join('\n\n');
      setSyncLog(lines || (r.ok ? 'Sync complete.' : 'Sync failed.'));
    } catch (e) {
      setSyncLog('Sync error: ' + String(e));
    } finally {
      setSyncBusy(false);
    }
  }

  useEffect(() => {
    window.benjii.onBootState((s) => setBoot(s));
    window.benjii.onBootError((m) => setBootError(m));
    window.benjii.onAgentStep(({ step }) => setSteps((prev) => [...prev, step]));
    window.benjii.onMeshEvent((evt) => setMesh((prev) => [evt, ...prev].slice(0, 100)));
    // Real-time primary-identity awareness: live shared-memory status + presence.
    window.benjii.onMemoryStatus?.((memory) => setBoot((b) => (b ? { ...b, memory } : b)));
    window.benjii.onPresenceWindows?.((environments) => setBoot((b) => (b ? { ...b, environments } : b)));
    // Tell main we've attached listeners so it (re)sends the cached boot state.
    window.benjii.ready?.();
  }, []);

  useEffect(() => {
    streamRef.current?.scrollTo({ top: streamRef.current.scrollHeight });
  }, [steps, chat]);

  async function send(): Promise<void> {
    const message = input.trim();
    if ((!message && !attachment) || busy) return;
    const full = attachment
      ? `${message}\n\n[Attached file: ${attachment.name}]\n${attachment.text}`
      : message;
    setChat((c) => [...c, { kind: 'user', text: attachment ? `${message} \uD83D\uDCCE ${attachment.name}` : message }]);
    setInput('');
    setAttachment(null);
    setBusy(true);
    setSteps([]);
    try {
      const { answer } = await window.benjii.run(full);
      setChat((c) => [...c, { kind: 'answer', text: answer }]);
      if (speakOn) void speak(answer);
    } finally {
      setBusy(false);
    }
  }

  const korenetRoot = boot?.workspaces.find((w) => w.id === 'korenet_root');

  return (
    <div className="app">
      {showSettings && (
        <SettingsModal
          boot={boot}
          onClose={() => setShowSettings(false)}
          onSignIn={() => void doSignIn()}
        />
      )}
      <div className="topbar">
        <div className="brand">
          KoreNation · Benjii Prime <span className="q">Quantum Sovereign</span> Orchestrator
        </div>
        {boot && <span className="tier">{boot.persona.sovereigntyTier}</span>}
        {boot && (
          <span className={`pill ${boot.llm.configured ? 'ok' : 'err'}`}>
            LLM: {boot.llm.provider}/{boot.llm.model} {boot.llm.configured ? '●' : '○ not configured'}
          </span>
        )}
        {boot && (
          boot.identity.authenticated ? (
            <span className="pill ok">
              M365: {boot.identity.name ?? boot.identity.username ?? (boot.identity.bypass ? 'dev bypass' : 'signed in')}
            </span>
          ) : (
            <button className="btn primary" disabled={signingIn} onClick={() => void doSignIn()}>
              {signingIn ? 'Signing in…' : 'Sign in with Microsoft 365'}
            </button>
          )
        )}
        {boot && boot.koreId.required && !boot.koreId.present && (
          <span style={{ display: 'inline-flex', gap: 6, alignItems: 'center' }} title="Enter your KoreID to self-register to the sovereign mesh (presence + shared memory).">
            <input
              placeholder="Enter your KoreID…"
              value={koreIdInput}
              onChange={(e) => setKoreIdInput(e.target.value)}
              onKeyDown={(e) => { if (e.key === 'Enter') void submitKoreId(); }}
              style={{ fontSize: 12, padding: '3px 8px', borderRadius: 8, width: 150 }}
            />
            <button className="btn primary" style={{ padding: '3px 10px', fontSize: 12 }} onClick={() => void submitKoreId()}>Register</button>
          </span>
        )}
        {boot && boot.koreId.present && (
          <span className="pill ok" title={`KoreID: ${boot.koreId.koreId}`}>KoreID ●</span>
        )}
        {boot && (
          <span className={`pill ${boot.lick.available ? 'ok' : 'err'}`}>
            LICK {boot.lick.available ? '● signing' : '○ no key'}
          </span>
        )}
        {boot && (
          <span className={`pill ${boot.credentials.jwt ? 'ok' : 'err'}`} title={boot.credentials.error ?? boot.credentials.source ?? ''}>
            JWT {boot.credentials.jwt ? '●' : '○'}
          </span>
        )}
        {boot && (
          <span className={`pill ${boot.credentials.mtls ? 'ok' : 'err'}`} title={boot.credentials.expiresAt ? `expires ${boot.credentials.expiresAt}` : ''}>
            mTLS {boot.credentials.mtls ? '●' : '○'}
          </span>
        )}
        {boot && (
          <span
            className={`pill ${boot.memory.connected && boot.memory.linkedToRealBenjii ? 'ok' : 'err'}`}
            title={
              boot.memory.connected && boot.memory.linkedToRealBenjii
                ? `Connected to the LIVE primary Benjii Prime · ${boot.environments?.length ?? 0} window(s) present · ${boot.memory.namespace}`
                : (boot.memory.error ?? 'Not linked to the live primary Benjii Prime')
            }
          >
            Benjii Prime{' '}
            {boot.memory.connected && boot.memory.linkedToRealBenjii
              ? `● LIVE (${boot.environments?.length ?? 0})`
              : boot.memory.disabled
                ? '○ local'
                : '○ offline'}
          </span>
        )}
        {boot && (
          <span
            className={`pill ${boot.memory.connected ? 'ok' : 'err'}`}
            title={boot.memory.error ?? `${boot.memory.namespace} @ ${boot.memory.endpoint}`}
          >
            Mesh Mem {boot.memory.connected ? '● shared' : boot.memory.disabled ? '○ off' : '○'}
          </span>
        )}
        <div className="spacer" />
        {boot && (
          <span className="pill ok">
            {boot.servers.filter((s) => s.status === 'connected').length}/{boot.servers.length} mesh servers
          </span>
        )}
        <button className="btn" title="Settings" onClick={() => setShowSettings(true)}>⚙ Settings</button>
      </div>

      <div className="layout">
        {/* LEFT: workspaces + fleet */}
        <div className="col">
          <div className="section-title">Persona</div>
          {boot ? (
            <div className="card">
              <div className="row">
                <span className="label">{boot.persona.name}</span>
                <span className="sub">{boot.persona.model}</span>
              </div>
              <div className="sub" style={{ marginTop: 4 }}>{boot.persona.description}</div>
              <div className="sub" style={{ marginTop: 6 }}>
                Linked to real Benjii · {boot.persona.toolCount} tool bindings
              </div>
            </div>
          ) : (
            <div className="muted">Booting…</div>
          )}

          <div className="section-title">Sub-agent swarm ({boot?.persona.subAgents.filter((a) => a.kind === 'worker').length ?? 8})</div>
          {boot?.persona.subAgents.filter((a) => a.kind === 'worker').map((a) => (
            <div key={a.name} className="card">
              <div className="row">
                <span className="label">{a.name}</span>
                <span className="sub">{a.gatedCommit ? 'gated commit' : 'read-only'}</span>
              </div>
              <div className="sub" style={{ marginTop: 4 }}>{a.role}</div>
              <div className="sub" style={{ marginTop: 2 }}>toolsets: {a.toolsets.join(', ')}</div>
            </div>
          ))}

          {(boot?.persona.subAgents.some((a) => a.kind === 'specialist')) && (
            <div className="section-title">Fleet specialists</div>
          )}
          {boot?.persona.subAgents.filter((a) => a.kind === 'specialist').map((a) => (
            <div key={a.name} className="card">
              <div className="row">
                <span className="label">{a.name}{a.devinCapable ? ' ⚡' : ''}</span>
                <span className="sub">{a.devinCapable ? 'devin' : a.gatedCommit ? 'gated commit' : 'read-only'}</span>
              </div>
              <div className="sub" style={{ marginTop: 4 }}>{a.role}</div>
              {a.capabilities.length > 0 && (
                <div className="sub" style={{ marginTop: 2 }}>commands: {a.capabilities.join(', ')}</div>
              )}
            </div>
          ))}

          {(boot?.desks?.length ?? 0) > 0 && <div className="section-title">Desks ({boot?.desks.length})</div>}
          {boot?.desks?.map((d) => (
            <div key={d.name} className="card">
              <div className="row">
                <span className="label">{d.name}</span>
                <span className="sub">{d.readOnly ? 'observe' : 'rw'}</span>
              </div>
              <div className="sub" style={{ marginTop: 4 }}>{d.focus}</div>
            </div>
          ))}

          <div className="section-title">Workspaces</div>
          {boot?.workspaces.map((w) => (
            <div key={w.id} className={`card ws ${w.collaborators ? 'shared' : ''} ${w.exists ? '' : 'missing'}`}>
              <div className="row">
                <span className="label">{w.label}</span>
                <span className="sub">{w.writable ? 'rw' : 'ro'}</span>
              </div>
              <div className="sub" style={{ marginTop: 4, wordBreak: 'break-all' }}>{w.path || '(path not set)'}</div>
              {w.collaborators && <div className="sub">shared with {w.collaborators.join(', ')}</div>}
              {w.exists && w.path && (
                <button className="btn" style={{ marginTop: 6 }} onClick={() => void window.benjii.openPath(w.path)}>
                  Open folder
                </button>
              )}
              {!w.exists && (
                <button className="btn" style={{ marginTop: 6 }} onClick={() => window.benjii.pickKorenetRoot()}>
                  Connect korenet_root…
                </button>
              )}
            </div>
          ))}
          {korenetRoot && !korenetRoot.exists && (
            <div className="warnbox">
              Set <b>BENJII_KORENET_ROOT</b> (or click Connect) to the shared folder guy works in so Benjii stays in sync.
            </div>
          )}

          <div className="section-title">Documents</div>
          <div className="card">
            <div className="row">
              <span className="label">KoreNet Docs</span>
              <span className="sub">SharePoint</span>
            </div>
            <div className="sub" style={{ marginTop: 4 }}>
              Benjii mirrors korenet_root + generated documents to the sovereign SharePoint store.
            </div>
            {korenetRoot?.exists && korenetRoot.path && (
              <button className="btn" style={{ marginTop: 6 }} onClick={() => void window.benjii.openPath(korenetRoot.path)}>
                Open korenet_root folder
              </button>
            )}
            {boot?.docs?.sharepointUrl && (
              <button
                className="btn"
                style={{ marginTop: 6 }}
                onClick={() => void window.benjii.openExternal(boot.docs.sharepointUrl)}
              >
                Open KoreNet Docs (SharePoint) ↗
              </button>
            )}
            <div style={{ marginTop: 8, display: 'flex', gap: 6, flexWrap: 'wrap' }}>
              <button className="btn" disabled={syncBusy} onClick={() => void doSync('github')}>Sync ↔ GitHub</button>
              <button className="btn" disabled={syncBusy} onClick={() => void doSync('sharepoint')}>Sync → SharePoint</button>
              <button className="btn primary" disabled={syncBusy} onClick={() => void doSync('both')}>
                {syncBusy ? 'Syncing…' : 'Sync all'}
              </button>
            </div>
            {syncLog && (
              <pre className="sub" style={{ marginTop: 6, whiteSpace: 'pre-wrap', maxHeight: 180, overflow: 'auto' }}>{syncLog}</pre>
            )}
          </div>

          <div className="section-title">Environments ({boot?.environments?.length ?? 0})</div>
          {boot && (
            <div className="card">
              <div className="row">
                <span className="label">This window</span>
                <span className="sub">{boot.memory.environment}</span>
              </div>
              <div className="sub" style={{ marginTop: 4 }}>
                {boot.memory.machine} · shared memory{' '}
                {boot.memory.connected ? (
                  <span style={{ color: 'var(--ok)' }}>● shared &amp; linked to real Benjii ({boot.memory.namespace})</span>
                ) : (
                  <span style={{ color: 'var(--err)' }}>○ {boot.memory.disabled ? 'disabled' : 'not connected'}</span>
                )}
              </div>
            </div>
          )}
          {boot?.environments?.map((e, i) => (
            <div key={i} className="card">
              <div className="row">
                <span className="label">{e.upn ?? 'operator'}</span>
                <span className="sub">{e.environment ?? '?'}</span>
              </div>
              <div className="sub" style={{ marginTop: 4 }}>
                {e.machine ?? '?'}{e.lastSeen ? ` · last seen ${new Date(e.lastSeen).toLocaleTimeString()}` : ''}
              </div>
            </div>
          ))}
          {(boot?.environments?.length ?? 0) === 0 && boot && (
            <div className="muted">
              {boot.memory.connected ? 'No other Benjii windows currently connected.' : 'Environment presence appears once the shared mesh is connected.'}
            </div>
          )}

          <div className="section-title">Mesh servers</div>
          {boot?.servers.map((s) => (
            <div key={s.id} className="card">
              <div className="row">
                <span className="label">
                  <span className={`status-dot dot-${s.status}`} />
                  {s.label}
                </span>
                <span className="sub">{s.toolCount} tools {s.readOnly ? '· ro' : ''}</span>
              </div>
              {s.error && <div className="sub" style={{ color: 'var(--err)' }}>{s.error}</div>}
            </div>
          ))}
        </div>

        {/* CENTER: chat / autonomous run */}
        <div className="chat">
          <div className="stream" ref={streamRef}>
            {bootError && <div className="warnbox">Boot error: {bootError}</div>}
            {chat.length === 0 && !steps.length && (
              <div className="muted">
                Ask Benjii to orchestrate — e.g. “Summarize settlement SLA and pending exceptions”, “Read korenet_root and
                reconcile guy’s latest changes with the repo”, or “Draft a runbook to retry stuck settlements (dry-run)”.
              </div>
            )}
            {chat.map((c, i) => (
              <div key={i} className={`msg ${c.kind}`}>{c.text}</div>
            ))}
            {steps.map((s, i) => (
              <StepView key={i} step={s} />
            ))}
            {busy && <div className="step thought">Benjii is working…</div>}
          </div>
          <div className="composer">
            <textarea
              value={input}
              placeholder="Direct Benjii…  (Enter to send, Shift+Enter for newline)"
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  void send();
                }
              }}
            />
            <input ref={fileRef} type="file" style={{ display: 'none' }} onChange={(e) => void onFile(e)} />
            <button className="btn" title="Attach a file" disabled={busy} onClick={() => fileRef.current?.click()}>
              {'\uD83D\uDCCE'}
            </button>
            <button className={`btn ${recording ? 'primary' : ''}`} title="Voice input (speech-to-text)" onClick={() => void toggleRecord()}>
              {recording ? '\u23FA' : '\uD83C\uDFA4'}
            </button>
            <button className={`btn ${speakOn ? 'primary' : ''}`} title="Speak replies (text-to-speech)" onClick={() => setSpeakOn((v) => !v)}>
              {speakOn ? '\uD83D\uDD0A' : '\uD83D\uDD08'}
            </button>
            <button className="btn primary" disabled={busy} onClick={() => void send()}>
              {busy ? '\u2026' : 'Send'}
            </button>
          </div>
          {attachment && (
            <div className="muted" style={{ padding: '4px 8px' }}>
              {'\uD83D\uDCCE'} {attachment.name} attached {'\u2014'}{' '}
              <a href="#" onClick={(e) => { e.preventDefault(); setAttachment(null); }}>remove</a>
            </div>
          )}
        </div>

        {/* RIGHT: live mesh events + toolset */}
        <div className="col">
          <div className="section-title">Live mesh events</div>
          {mesh.length === 0 && <div className="muted">Peeking EventBus / Graph topics…</div>}
          {mesh.map((e, i) => (
            <div key={i} className="mesh-event">
              <div>
                <span className="topic">{e.topic}</span> <span className="ts">{new Date(e.ts).toLocaleTimeString()}</span>
              </div>
              <div>{e.summary}</div>
            </div>
          ))}

          <div className="section-title">Toolset ({boot?.tools.length ?? 0})</div>
          {boot?.tools.slice(0, 200).map((t, i) => (
            <div key={i} className="tool-item">
              <span className="name">{t.serverId}.{t.name}</span>
              {t.gated && <span className="gated-tag">GATED</span>}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

function StepView({ step }: { step: AgentStep }): JSX.Element {
  if (step.type === 'tool-call') {
    return (
      <div className="step tool-call">
        <span className="tool-name">→ {step.tool}</span> {step.content}
      </div>
    );
  }
  if (step.type === 'tool-result') {
    return (
      <div className={`step tool-result ${step.ok ? '' : 'err'}`}>
        <span className="tool-name">{step.ok ? '✓' : '✗'} {step.tool}</span>
        <div>{step.content.slice(0, 1500)}</div>
      </div>
    );
  }
  if (step.type === 'answer') return <div className="msg answer">{step.content}</div>;
  return <div className={`step ${step.type}`}>{step.content}</div>;
}

function SettingsModal({
  boot,
  onClose,
  onSignIn,
}: {
  boot: BootState | null;
  onClose: () => void;
  onSignIn: () => void;
}): JSX.Element {
  const [s, setS] = useState<SettingsStatus | null>(null);
  const [d, setD] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');

  useEffect(() => {
    void (async () => {
      const st = await window.benjii.getSettings();
      setS(st);
      // Prepopulate the M365 fields with the effective config (tenant + client id
      // have KoreNet defaults). The password is never prepopulated (secret).
      setD((p) => ({
        ...p,
        'm365.clientId': p['m365.clientId'] ?? st?.m365?.clientId ?? '',
        'm365.tenantId': p['m365.tenantId'] ?? st?.m365?.tenantId ?? '',
        'm365.username': p['m365.username'] ?? st?.m365?.username ?? '',
      }));
    })();
  }, []);

  const set = (k: string, v: string) => setD((p) => ({ ...p, [k]: v }));
  const korenetRoot = boot?.workspaces.find((w) => w.id === 'korenet_root');

  function buildPatch(): SettingsPatch {
    const p: Record<string, Record<string, string>> = {};
    const add = (section: string, field: string, key: string) => {
      if (key in d) {
        p[section] = p[section] ?? {};
        p[section][field] = d[key];
      }
    };
    add('m365', 'clientId', 'm365.clientId');
    add('m365', 'tenantId', 'm365.tenantId');
    add('m365', 'username', 'm365.username');
    add('m365', 'password', 'm365.password');
    add('github', 'org', 'gh.org');
    add('github', 'user', 'gh.user');
    add('github', 'apiUrl', 'gh.apiUrl');
    add('github', 'token', 'gh.token');
    add('devops', 'org', 'dv.org');
    add('devops', 'project', 'dv.project');
    add('devops', 'apiUrl', 'dv.apiUrl');
    add('devops', 'token', 'dv.token');
    add('sharepoint', 'url', 'sp.url');
    add('azure', 'tenantId', 'az.tenantId');
    add('azure', 'subscriptionId', 'az.subscriptionId');
    add('azure', 'clientId', 'az.clientId');
    add('azure', 'clientSecret', 'az.clientSecret');
    add('koreconfigsa', 'account', 'sa.account');
    add('koreconfigsa', 'container', 'sa.container');
    add('koreconfigsa', 'blob', 'sa.blob');
    return p as SettingsPatch;
  }

  async function save(): Promise<void> {
    setBusy(true);
    setMsg('Saving…');
    try {
      const r = await window.benjii.saveSettings(buildPatch());
      setS(r);
      setD({});
      setMsg('Saved.');
    } finally {
      setBusy(false);
    }
  }

  async function pull(): Promise<void> {
    setBusy(true);
    setMsg('Pulling secrets from KoreConfigSA…');
    try {
      const r = await window.benjii.pullKoreConfigSA();
      setS(r.status);
      setMsg(r.ok ? `Pulled: ${r.pulled.join(', ') || '(none found)'}` : `Failed (fail-closed): ${r.error}`);
    } finally {
      setBusy(false);
    }
  }

  const field = (label: string, key: string, placeholder: string, secret = false) => (
    <label style={{ display: 'flex', flexDirection: 'column', gap: 3, flex: '1 1 240px', minWidth: 200 }}>
      <span className="sub">{label}</span>
      <input
        value={d[key] ?? ''}
        type={secret ? 'password' : 'text'}
        onChange={(e) => set(key, e.target.value)}
        placeholder={placeholder}
        style={{ background: '#0c1322', color: 'var(--text)', border: '1px solid var(--border)', borderRadius: 8, padding: '6px 10px' }}
      />
    </label>
  );

  const sectionStyle: CSSProperties = { border: '1px solid var(--border)', borderRadius: 10, padding: 12, marginBottom: 12, background: 'var(--panel)' };
  const rowStyle: CSSProperties = { display: 'flex', gap: 10, flexWrap: 'wrap', marginTop: 8 };

  return (
    <div
      style={{ position: 'fixed', inset: 0, zIndex: 100, background: 'rgba(4,8,18,0.72)', display: 'flex', justifyContent: 'center', alignItems: 'flex-start', overflow: 'auto', padding: 24 }}
      onClick={onClose}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{ width: 'min(880px, 96vw)', background: 'var(--panel-2)', border: '1px solid var(--accent)', borderRadius: 12, padding: 18 }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 }}>
          <h2 style={{ margin: 0, fontSize: 18 }}>Settings</h2>
          <button className="btn" onClick={onClose}>Close</button>
        </div>
        <div className="sub" style={{ marginBottom: 12 }}>
          Non-secret pointers are saved on this machine. Tokens/secrets are kept in memory for this session only
          (never written to disk) — pull them from KoreConfigSA, or paste for the session.
        </div>

        <div style={sectionStyle}>
          <div className="row"><span className="label">Microsoft 365</span><span className="sub">{boot?.identity.authenticated ? 'signed in' : 'not signed in'}</span></div>
          <div style={rowStyle}>
            {field('Application (client) ID', 'm365.clientId', s?.m365?.clientId ?? 'entra app (client) id')}
            {field('Tenant ID', 'm365.tenantId', s?.m365?.tenantId ?? 'organizations')}
          </div>
          <div style={rowStyle}>
            {field('Username (UPN)', 'm365.username', s?.m365?.username ?? 'you@korenet.cloud')}
            {field('Password', 'm365.password', s?.m365?.hasPassword ? '•••• set (session)' : 'password — optional (ROPC)', true)}
          </div>
          <div className="sub" style={{ marginTop: 6 }}>
            Tenant and client id are prepopulated. Enter a username + password to sign in directly (ROPC — no MFA);
            leave the password blank to use the interactive Microsoft browser sign-in. The password is kept in memory
            for this session only (never written to disk).
          </div>
          <div style={{ marginTop: 8 }}>
            <button className="btn primary" disabled={busy} onClick={async () => { await save(); onSignIn(); }}>Save &amp; Sign in with M365</button>
          </div>
        </div>

        <div style={sectionStyle}>
          <div className="row"><span className="label">GitHub</span><span className="sub">{s?.github.hasToken ? '● token set' : '○ no token'}</span></div>
          <div style={rowStyle}>
            {field('Org', 'gh.org', s?.github.org ?? 'organization')}
            {field('User', 'gh.user', s?.github.user ?? 'username')}
            {field('API URL', 'gh.apiUrl', s?.github.apiUrl ?? 'https://api.github.com')}
            {field('Token (PAT)', 'gh.token', s?.github.hasToken ? '•••• set' : 'personal access token', true)}
          </div>
        </div>

        <div style={sectionStyle}>
          <div className="row"><span className="label">Azure DevOps</span><span className="sub">{s?.devops.hasToken ? '● token set' : '○ no token'}</span></div>
          <div style={rowStyle}>
            {field('Org', 'dv.org', s?.devops.org ?? 'devops org')}
            {field('Project', 'dv.project', s?.devops.project ?? 'project')}
            {field('API URL', 'dv.apiUrl', s?.devops.apiUrl ?? 'https://dev.azure.com')}
            {field('Token (PAT)', 'dv.token', s?.devops.hasToken ? '•••• set' : 'personal access token', true)}
          </div>
        </div>

        <div style={sectionStyle}>
          <div className="row"><span className="label">SharePoint</span></div>
          <div style={rowStyle}>{field('KoreNet Docs site URL', 'sp.url', s?.sharepoint.url ?? 'https://4one7.sharepoint.com/sites/Docs')}</div>
        </div>

        <div style={sectionStyle}>
          <div className="row"><span className="label">Azure</span><span className="sub">{s?.azure.hasSecret ? '● secret set' : '○ no secret'}</span></div>
          <div style={rowStyle}>
            {field('Tenant ID', 'az.tenantId', s?.azure.tenantId ?? 'tenant id')}
            {field('Subscription ID', 'az.subscriptionId', s?.azure.subscriptionId ?? 'subscription id')}
            {field('Client ID', 'az.clientId', s?.azure.clientId ?? 'client id')}
            {field('Client Secret', 'az.clientSecret', s?.azure.hasSecret ? '•••• set' : 'client secret', true)}
          </div>
        </div>

        <div style={sectionStyle}>
          <div className="row"><span className="label">KoreConfigSA (config store)</span></div>
          <div style={rowStyle}>
            {field('Storage account', 'sa.account', s?.koreconfigsa.account ?? 'koreconfigsa')}
            {field('Container', 'sa.container', s?.koreconfigsa.container ?? 'benjii')}
            {field('Secrets blob', 'sa.blob', s?.koreconfigsa.blob ?? 'benjii-secrets.json')}
          </div>
          <div style={{ marginTop: 8, display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <button className="btn" disabled={busy} onClick={() => void pull()}>Pull secrets from KoreConfigSA</button>
            {s?.koreconfigsa.lastPull && <span className="sub">last pull: {new Date(s.koreconfigsa.lastPull).toLocaleString()}</span>}
            {s?.koreconfigsa.lastError && <span className="sub" style={{ color: 'var(--err)' }}>{s.koreconfigsa.lastError}</span>}
          </div>
        </div>

        <div style={sectionStyle}>
          <div className="row"><span className="label">Local folder (korenet_root)</span></div>
          <div className="sub" style={{ marginTop: 4, wordBreak: 'break-all' }}>{korenetRoot?.path || '(not connected)'}</div>
          <div style={{ marginTop: 8, display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button className="btn" onClick={() => window.benjii.pickKorenetRoot()}>{korenetRoot?.exists ? 'Change folder…' : 'Connect folder…'}</button>
            {korenetRoot?.exists && korenetRoot.path && (
              <button className="btn" onClick={() => void window.benjii.openPath(korenetRoot.path)}>Open folder</button>
            )}
          </div>
        </div>

        <div style={{ display: 'flex', gap: 10, alignItems: 'center', marginTop: 4 }}>
          <button className="btn primary" disabled={busy} onClick={() => void save()}>{busy ? 'Working…' : 'Save settings'}</button>
          <button className="btn" onClick={onClose}>Done</button>
          {msg && <span className="sub">{msg}</span>}
        </div>
      </div>
    </div>
  );
}
