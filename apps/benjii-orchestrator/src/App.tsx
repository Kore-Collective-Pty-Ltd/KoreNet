import { useEffect, useRef, useState } from 'react';
import type { AgentStep, BootState, MeshEvent } from './global';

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
  const streamRef = useRef<HTMLDivElement>(null);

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
    // Tell main we've attached listeners so it (re)sends the cached boot state.
    window.benjii.ready?.();
  }, []);

  useEffect(() => {
    streamRef.current?.scrollTo({ top: streamRef.current.scrollHeight });
  }, [steps, chat]);

  async function send(): Promise<void> {
    const message = input.trim();
    if (!message || busy) return;
    setChat((c) => [...c, { kind: 'user', text: message }]);
    setInput('');
    setBusy(true);
    setSteps([]);
    try {
      const { answer } = await window.benjii.run(message);
      setChat((c) => [...c, { kind: 'answer', text: answer }]);
    } finally {
      setBusy(false);
    }
  }

  const korenetRoot = boot?.workspaces.find((w) => w.id === 'korenet_root');

  return (
    <div className="app">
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
          <span className={`pill ${boot.identity.authenticated ? 'ok' : 'err'}`}>
            M365: {boot.identity.authenticated ? (boot.identity.name ?? boot.identity.username ?? 'signed in') : 'not signed in'}
          </span>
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
            <button className="btn primary" disabled={busy} onClick={() => void send()}>
              {busy ? '…' : 'Send'}
            </button>
          </div>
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
