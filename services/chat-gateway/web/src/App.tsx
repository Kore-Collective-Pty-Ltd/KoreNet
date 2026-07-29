import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import {
  api,
  type Agent,
  type BusEvent,
  type ChatMessage,
  type Connector,
  type HubServer,
  type HubAlert,
<<<<<<< HEAD
  type SessionMeta,
=======
>>>>>>> origin/main
  type StatusBoard,
  type StatusView,
  type Rag,
  type StoredFile,
} from './api';

type Panel = 'status' | 'eventbus' | 'tools' | 'connectors' | 'files';

interface Turn extends ChatMessage {
  meta?: { model?: string; provider?: string; usage?: any; memoryStored?: boolean };
  streaming?: boolean;
}

export function App() {
  const [agents, setAgents] = useState<Agent[]>([]);
  const [agentId, setAgentId] = useState('');
  const [twinId, setTwinId] = useState('');
  const [useMemory, setUseMemory] = useState(true);
  const [speak, setSpeak] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState<any>(null);
<<<<<<< HEAD
  const [sessions, setSessions] = useState<SessionMeta[]>([]);
  const [sessionId, setSessionId] = useState<string | null>(null);
=======
>>>>>>> origin/main
  const [board, setBoard] = useState<StatusBoard | null>(null);
  const [statusOpen, setStatusOpen] = useState(false);
  const [live, setLive] = useState(false);
  const [panel, setPanel] = useState<Panel>('status');
  const [events, setEvents] = useState<BusEvent[]>([]);
  const [error, setError] = useState('');
  const scrollRef = useRef<HTMLDivElement>(null);

  const selectedAgent = useMemo(() => agents.find((a) => a.id === agentId), [agents, agentId]);

  // --- bootstrap ----------------------------------------------------------
  useEffect(() => {
    (async () => {
      try {
        const [ag, st] = await Promise.all([api.agents(), api.status()]);
        setAgents(ag.agents);
        setStatus(st);
        const benjii = ag.agents.find((a) => a.id === 'benjii-prime') ?? ag.agents[0];
        if (benjii) setAgentId(benjii.id);
      } catch (e) {
        setError(String(e));
      }
    })();
  }, []);

<<<<<<< HEAD
  // --- sessions -----------------------------------------------------------
  const refreshSessions = useCallback(async () => {
    try {
      const r = await api.sessions();
      setSessions(r.sessions);
    } catch {
      /* fail-open: keep last list */
    }
  }, []);
  useEffect(() => {
    void refreshSessions();
  }, [refreshSessions]);

  const newChat = useCallback(() => {
    setSessionId(null);
    setTurns([]);
    setInput('');
    setError('');
  }, []);

  const openSession = useCallback(
    async (id: string) => {
      if (busy) return;
      setError('');
      try {
        const s = await api.getSession(id);
        setSessionId(s.id);
        if (s.agentId && agents.some((a) => a.id === s.agentId)) setAgentId(s.agentId);
        setTwinId(s.twinId || '');
        setTurns(s.turns.map((t) => ({ role: t.role, content: t.content, meta: t.meta })));
      } catch (e) {
        setError(String(e));
      }
    },
    [busy, agents],
  );

  const renameSession = useCallback(
    async (id: string, current: string) => {
      const title = window.prompt('Rename chat', current);
      if (title == null) return;
      try {
        await api.renameSession(id, title.trim() || current);
        await refreshSessions();
      } catch (e) {
        setError(String(e));
      }
    },
    [refreshSessions],
  );

  const deleteSession = useCallback(
    async (id: string) => {
      if (!window.confirm('Delete this chat session? This cannot be undone.')) return;
      try {
        await api.deleteSession(id);
        if (id === sessionId) newChat();
        await refreshSessions();
      } catch (e) {
        setError(String(e));
      }
    },
    [sessionId, newChat, refreshSessions],
  );

=======
>>>>>>> origin/main
  // --- eventbus live stream ----------------------------------------------
  useEffect(() => {
    const ctrl = new AbortController();
    api.streamEventBus((batch) => {
      if (batch.length) setEvents((prev) => [...batch, ...prev].slice(0, 300));
    }, ctrl.signal);
    return () => ctrl.abort();
  }, []);

  // --- status board (RAG) — poll every 20s -------------------------------
  const refreshBoard = useCallback(async () => {
    try {
      setBoard(await api.statusBoard(live));
    } catch {
      /* fail-open: keep last board */
    }
  }, [live]);
  useEffect(() => {
    void refreshBoard();
    const t = setInterval(() => void refreshBoard(), 20000);
    return () => clearInterval(t);
  }, [refreshBoard]);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
  }, [turns]);

  // --- send ---------------------------------------------------------------
  const send = useCallback(
    async (text: string) => {
      if (!text.trim() || !agentId || busy) return;
      setError('');
<<<<<<< HEAD
      // Ensure a durable session exists so this exchange is persisted.
      let sid = sessionId;
      if (!sid) {
        try {
          const created = await api.createSession(agentId, twinId, text.trim());
          sid = created.id;
          setSessionId(sid);
        } catch (e) {
          // Fail-open: chat still works, just not persisted this turn.
          setError(`Session not created (chat not saved): ${e}`);
        }
      }
=======
>>>>>>> origin/main
      const history = turns.filter((t) => !t.streaming).map((t) => ({ role: t.role, content: t.content }));
      const userTurn: Turn = { role: 'user', content: text };
      const asstTurn: Turn = { role: 'assistant', content: '', streaming: true };
      setTurns((prev) => [...prev, userTurn, asstTurn]);
      setInput('');
      setBusy(true);
      let acc = '';
      await api.streamChat(
        {
          agentId,
          twinInstanceId: twinId || undefined,
          useMemory,
<<<<<<< HEAD
          sessionId: sid || undefined,
=======
>>>>>>> origin/main
          messages: [...history, { role: 'user', content: text }],
        },
        (delta) => {
          acc += delta;
          setTurns((prev) => {
            const copy = [...prev];
            copy[copy.length - 1] = { ...copy[copy.length - 1], content: acc };
            return copy;
          });
        },
        (meta) => {
          setTurns((prev) => {
            const copy = [...prev];
            copy[copy.length - 1] = { role: 'assistant', content: acc, meta, streaming: false };
            return copy;
          });
          setBusy(false);
<<<<<<< HEAD
          void refreshSessions();
=======
>>>>>>> origin/main
          if (speak && acc.trim()) void playTts(acc);
        },
        (msg) => {
          setError(msg);
          setTurns((prev) => {
            const copy = [...prev];
            copy[copy.length - 1] = { role: 'assistant', content: acc || `⚠ ${msg}`, streaming: false };
            return copy;
          });
          setBusy(false);
        },
      );
    },
<<<<<<< HEAD
    [agentId, twinId, useMemory, turns, busy, speak, sessionId, refreshSessions],
=======
    [agentId, twinId, useMemory, turns, busy, speak],
>>>>>>> origin/main
  );

  async function playTts(text: string) {
    try {
      const blob = await api.tts(text.slice(0, 3800));
      const url = URL.createObjectURL(blob);
      const audio = new Audio(url);
      await audio.play();
    } catch (e) {
      setError(`TTS: ${e}`);
    }
  }

  return (
    <div className="app">
      <Header status={status} board={board} onOpenStatus={() => setStatusOpen(true)} />
      {statusOpen && (
        <StatusModal
          board={board}
          live={live}
          onToggleLive={() => setLive((v) => !v)}
          onRefresh={() => void refreshBoard()}
          onClose={() => setStatusOpen(false)}
        />
      )}
      {error && <div className="banner error">{error}</div>}
      <div className="layout">
        <aside className="sidebar">
<<<<<<< HEAD
          <SessionsList
            sessions={sessions}
            currentId={sessionId}
            busy={busy}
            onNew={newChat}
            onOpen={openSession}
            onRename={renameSession}
            onDelete={deleteSession}
          />
=======
>>>>>>> origin/main
          <AgentPicker
            agents={agents}
            agentId={agentId}
            twinId={twinId}
            onAgent={(id) => {
              setAgentId(id);
              setTwinId('');
            }}
            onTwin={setTwinId}
          />
          <div className="toggles">
            <label>
              <input type="checkbox" checked={useMemory} onChange={(e) => setUseMemory(e.target.checked)} /> VectorMesh
              unified memory
            </label>
            <label>
              <input type="checkbox" checked={speak} onChange={(e) => setSpeak(e.target.checked)} /> Speak replies (TTS)
            </label>
          </div>
          {selectedAgent && <AgentCard agent={selectedAgent} />}
        </aside>

        <main className="chat">
          <div className="messages" ref={scrollRef}>
            {turns.length === 0 && (
              <div className="empty">
<<<<<<< HEAD
                Select an agent and start chatting. Powered by <strong>Claude Opus 4.8</strong> with VectorMesh unified
=======
                Select an agent and start chatting. Powered by <strong>Claude Opus 5</strong> with VectorMesh unified
>>>>>>> origin/main
                memory across all agent twins.
              </div>
            )}
            {turns.map((t, i) => (
              <div key={i} className={`turn ${t.role}`}>
                <div className="role">{t.role === 'user' ? 'You' : selectedAgent?.name ?? 'Agent'}</div>
                <div className="content">{t.content || (t.streaming ? '…' : '')}</div>
                {t.meta && (
                  <div className="meta">
                    {t.meta.provider}/{t.meta.model}
                    {t.meta.usage?.totalTokens ? ` · ${t.meta.usage.totalTokens} tok` : ''}
                    {t.meta.memoryStored ? ' · memory ✓' : ''}
                  </div>
                )}
              </div>
            ))}
          </div>
          <Composer input={input} setInput={setInput} onSend={send} busy={busy} onImage={setError} onError={setError} />
        </main>

        <section className="panels">
          <nav className="tabs">
            {(['status', 'eventbus', 'tools', 'connectors', 'files'] as Panel[]).map((p) => (
              <button key={p} className={panel === p ? 'active' : ''} onClick={() => setPanel(p)}>
                {p === 'eventbus' ? 'EventBus' : p === 'status' ? 'Status' : p[0].toUpperCase() + p.slice(1)}
              </button>
            ))}
          </nav>
          <div className="panel-body">
            {panel === 'status' && (
              <StatusBoardView
                board={board}
                live={live}
                onToggleLive={() => setLive((v) => !v)}
                onRefresh={() => void refreshBoard()}
              />
            )}
            {panel === 'eventbus' && <EventBusPanel events={events} topics={status?.eventbus?.topics ?? []} />}
            {panel === 'tools' && <ToolsPanel agents={agents} onReload={async () => setAgents((await api.agents()).agents)} />}
            {panel === 'connectors' && <ConnectorsPanel />}
            {panel === 'files' && <FilesPanel />}
          </div>
        </section>
      </div>
    </div>
  );
}

<<<<<<< HEAD
function SessionsList({
  sessions,
  currentId,
  busy,
  onNew,
  onOpen,
  onRename,
  onDelete,
}: {
  sessions: SessionMeta[];
  currentId: string | null;
  busy: boolean;
  onNew: () => void;
  onOpen: (id: string) => void;
  onRename: (id: string, current: string) => void;
  onDelete: (id: string) => void;
}) {
  return (
    <div className="sessions">
      <div className="sessions-head">
        <span className="lbl">Chats</span>
        <button className="new-chat" onClick={onNew} disabled={busy} title="Start a new chat">
          + New
        </button>
      </div>
      <div className="sessions-list">
        {sessions.length === 0 && <div className="muted small">No saved chats yet.</div>}
        {sessions.map((s) => (
          <div
            key={s.id}
            className={`session-item ${s.id === currentId ? 'active' : ''}`}
            onClick={() => onOpen(s.id)}
            title={s.preview || s.title}
          >
            <div className="session-main">
              <div className="session-title">{s.title}</div>
              <div className="session-sub muted small">
                {s.agentId ? `${s.agentId} · ` : ''}
                {s.turnCount} msg{s.turnCount === 1 ? '' : 's'}
              </div>
            </div>
            <div className="session-actions">
              <button
                className="icon"
                onClick={(e) => {
                  e.stopPropagation();
                  onRename(s.id, s.title);
                }}
                title="Rename"
              >
                ✎
              </button>
              <button
                className="icon danger"
                onClick={(e) => {
                  e.stopPropagation();
                  onDelete(s.id);
                }}
                title="Delete"
              >
                🗑
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

=======
>>>>>>> origin/main
function Header({
  status,
  board,
  onOpenStatus,
}: {
  status: any;
  board: StatusBoard | null;
  onOpenStatus: () => void;
}) {
  const active = status?.llm?.active ?? '…';
  const mem = status?.memory?.connected;
  const bus = status?.eventbus?.configured;
  const rag: Rag = board?.overallRag ?? 'grey';
  const s = board?.summary;
  return (
    <header className="topbar">
      <div className="brand">
        KoreNet Chat — Sovereign Multi-Agent Console
        <span className="ver">v3.0.0</span>
      </div>
      <div className="pills">
        <button
          className={`rag-control ${rag}`}
          onClick={onOpenStatus}
          title="Open the RAG status board (modules, services, control plane, comms/mesh, cron, metrics)"
        >
          <span className="dot" />
          RAG: {rag.toUpperCase()}
          {s && (
            <span className="rag-counts">
              <span className="rc red">{s.red}</span>
              <span className="rc amber">{s.amber}</span>
              <span className="rc green">{s.green}</span>
              {s.grey ? <span className="rc grey">{s.grey}</span> : null}
            </span>
          )}
        </button>
<<<<<<< HEAD
        <span className="pill">model: {status?.llm?.primary?.model ?? 'opus-4.8'}</span>
=======
        <span className="pill">model: {status?.llm?.primary?.model ?? 'opus-5'}</span>
>>>>>>> origin/main
        <span className={`pill ${active === 'anthropic' ? 'ok' : ''}`}>llm: {active}</span>
        <span className={`pill ${mem ? 'ok' : 'warn'}`}>memory: {mem ? 'connected' : 'offline'}</span>
        <span className={`pill ${bus ? 'ok' : 'warn'}`}>eventbus: {bus ? 'live' : 'unconfigured'}</span>
      </div>
    </header>
  );
}

// --- RAG status board (shared by the Status tab + the modal) --------------
function ragTitle(rag: Rag): string {
  return { green: 'healthy', amber: 'degraded', red: 'down', grey: 'unknown' }[rag] ?? rag;
}

function StatusGroup({ view }: { view: StatusView }) {
  return (
    <div className="sb-group">
      <div className="sb-group-title">
        <span className={`dot ${view.rag}`} title={ragTitle(view.rag)} />
        <strong>{view.label}</strong>
        {view.pinned ? <span className="sb-pin">pinned</span> : null}
        {view.note ? <span className="muted small"> · {view.note}</span> : null}
      </div>
      <div className="sb-items">
        {view.items.map((it) => (
          <div key={it.id} className={`sb-item ${it.rag}`} title={it.detail || ''}>
            <span className={`dot ${it.rag}`} />
            <span className="sb-item-label">
              {it.label}
              {it.required ? <span className="sb-req" title="required surface"> *</span> : null}
              {it.writeGated ? <span className="sb-gated" title="write-gated"> ⛔</span> : null}
            </span>
            <span className="sb-item-detail">{it.detail}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

function StatusBoardView({
  board,
  live,
  onToggleLive,
  onRefresh,
}: {
  board: StatusBoard | null;
  live: boolean;
  onToggleLive: () => void;
  onRefresh: () => void;
}) {
  const [viewId, setViewId] = useState('');
  if (!board) return <div className="muted">Loading status…</div>;
  const pinned = board.views.filter((v) => v.pinned);
  const rest = board.views.filter((v) => !v.pinned);
  const sel = rest.find((v) => v.id === viewId) ?? rest[0];
  const s = board.summary;
  return (
    <div className="statusboard">
      <div className="sb-head">
        <span className={`dot dot-lg ${board.overallRag}`} title={ragTitle(board.overallRag)} />
        <strong>Overall: {board.overallRag.toUpperCase()}</strong>
        <span className="sb-counts">
          <span className="rc red">{s.red} down</span>
          <span className="rc amber">{s.amber} degraded</span>
          <span className="rc green">{s.green} ok</span>
          <span className="rc grey">{s.grey} unknown</span>
        </span>
        <label className="sb-live" title="Actively probe MCP endpoints (slower)">
          <input type="checkbox" checked={live} onChange={onToggleLive} /> live probe
        </label>
        <button className="sb-refresh" onClick={onRefresh} title="Refresh now">
          ↻
        </button>
      </div>
      <div className="sb-updated muted small">
        updated {board.generatedAt?.replace('T', ' ').slice(0, 19)} UTC{board.live ? ' · live-probed' : ''}
      </div>

      {/* Comms & mesh + any other pinned views are ALWAYS visible. */}
      {pinned.map((v) => (
        <StatusGroup key={v.id} view={v} />
      ))}

      {/* Remaining views selected via dropdown. */}
      {rest.length > 0 && (
        <>
          <div className="sb-picker">
            <label className="lbl">View</label>
            <select value={sel?.id ?? ''} onChange={(e) => setViewId(e.target.value)}>
              {rest.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.label} — {v.rag.toUpperCase()}
                </option>
              ))}
            </select>
          </div>
          {sel && <StatusGroup view={sel} />}
        </>
      )}
    </div>
  );
}

function StatusModal({
  board,
  live,
  onToggleLive,
  onRefresh,
  onClose,
}: {
  board: StatusBoard | null;
  live: boolean;
  onToggleLive: () => void;
  onRefresh: () => void;
  onClose: () => void;
}) {
  return (
    <div className="modal-overlay" onClick={onClose}>
      <div className="modal status-modal" onClick={(e) => e.stopPropagation()}>
        <div className="modal-head">
          <h3>KoreNet — System Status</h3>
          <button className="modal-close" onClick={onClose} title="Close">
            ✕
          </button>
        </div>
        <div className="modal-body">
          <StatusBoardView board={board} live={live} onToggleLive={onToggleLive} onRefresh={onRefresh} />
        </div>
      </div>
    </div>
  );
}

function AgentPicker({
  agents,
  agentId,
  twinId,
  onAgent,
  onTwin,
}: {
  agents: Agent[];
  agentId: string;
  twinId: string;
  onAgent: (id: string) => void;
  onTwin: (id: string) => void;
}) {
  const agent = agents.find((a) => a.id === agentId);
  return (
    <div className="picker">
      <label className="lbl">Agent</label>
      <select value={agentId} onChange={(e) => onAgent(e.target.value)}>
        {agents.map((a) => (
          <option key={a.id} value={a.id}>
            {a.name}
            {a.version ? ` (${a.version})` : ''}
            {a.twinCount ? ` · ${a.twinCount} twin${a.twinCount > 1 ? 's' : ''}` : ''}
          </option>
        ))}
      </select>
      <label className="lbl">Instance / digital twin</label>
      <select value={twinId} onChange={(e) => onTwin(e.target.value)}>
        <option value="">Primary ({agent?.version || 'latest'})</option>
        {agent?.twins.map((t) => (
          <option key={t.instanceId} value={t.instanceId}>
            {(t.environment || 'twin')} · {t.version || '?'} · {t.machine || t.instanceId.slice(0, 8)}
            {t.drifted ? ' ⚠drift' : ''}
          </option>
        ))}
      </select>
    </div>
  );
}

function AgentCard({ agent }: { agent: Agent }) {
  return (
    <div className="agent-card">
      <div className="ac-name">{agent.name}</div>
      <div className="ac-desc">{agent.description.slice(0, 260)}</div>
      <div className="ac-facts">
        <span>model: {agent.model || 'n/a'}</span>
        <span>tools: {agent.toolCount}</span>
        <span>twins: {agent.twinCount}</span>
      </div>
    </div>
  );
}

function Composer({
  input,
  setInput,
  onSend,
  busy,
  onError,
}: {
  input: string;
  setInput: (v: string) => void;
  onSend: (text: string) => void;
  busy: boolean;
  onImage: (v: string) => void;
  onError: (v: string) => void;
}) {
  const [recording, setRecording] = useState(false);
  const recRef = useRef<MediaRecorder | null>(null);
  const chunksRef = useRef<Blob[]>([]);
  const fileRef = useRef<HTMLInputElement>(null);

  async function toggleRecord() {
    if (recording) {
      recRef.current?.stop();
      return;
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const rec = new MediaRecorder(stream);
      chunksRef.current = [];
      rec.ondataavailable = (e) => e.data.size && chunksRef.current.push(e.data);
      rec.onstop = async () => {
        stream.getTracks().forEach((t) => t.stop());
        setRecording(false);
        try {
          const blob = new Blob(chunksRef.current, { type: 'audio/webm' });
          const text = await api.stt(blob);
          if (text) setInput(input ? `${input} ${text}` : text);
        } catch (e) {
          onError(`STT: ${e}`);
        }
      };
      rec.start();
      recRef.current = rec;
      setRecording(true);
    } catch (e) {
      onError(`mic: ${e}`);
    }
  }

  async function upload(e: React.ChangeEvent<HTMLInputElement>) {
    const f = e.target.files?.[0];
    if (!f) return;
    try {
      const stored = await api.uploadFile(f);
      setInput(`${input}\n[attached file: ${stored.name} (${stored.size} bytes, id ${stored.id})]`);
    } catch (err) {
      onError(`upload: ${err}`);
    } finally {
      if (fileRef.current) fileRef.current.value = '';
    }
  }

  async function makeImage() {
    const prompt = window.prompt('Image prompt:');
    if (!prompt) return;
    try {
      const res = await api.image(prompt);
      const w = window.open();
      if (w) w.document.write(`<img src="data:image/png;base64,${res.b64_png}" style="max-width:100%"/>`);
    } catch (e) {
      onError(`image: ${e}`);
    }
  }

  return (
    <div className="composer">
      <textarea
        value={input}
        placeholder="Message the agent…  (Shift+Enter for newline)"
        onChange={(e) => setInput(e.target.value)}
        onKeyDown={(e) => {
          if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            onSend(input);
          }
        }}
      />
      <div className="composer-actions">
        <button title="Attach file" onClick={() => fileRef.current?.click()}>
          📎
        </button>
        <input ref={fileRef} type="file" hidden onChange={upload} />
        <button title="Voice input (STT)" className={recording ? 'rec' : ''} onClick={toggleRecord}>
          {recording ? '■' : '🎤'}
        </button>
        <button title="Generate image" onClick={makeImage}>
          🖼
        </button>
        <button className="send" disabled={busy} onClick={() => onSend(input)}>
          {busy ? '…' : 'Send'}
        </button>
      </div>
    </div>
  );
}

function EventBusPanel({ events, topics }: { events: BusEvent[]; topics: string[] }) {
  const [filter, setFilter] = useState('');
  const shown = events.filter((e) => !filter || e.topic === filter);
  return (
    <div className="eventbus">
      <div className="eb-head">
        <select value={filter} onChange={(e) => setFilter(e.target.value)}>
          <option value="">all topics ({events.length})</option>
          {topics.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>
      </div>
      <div className="eb-list">
        {shown.length === 0 && <div className="muted">No events observed yet (peeking every 8s).</div>}
        {shown.map((e, i) => (
          <div key={`${e.topic}-${e.sequenceNumber}-${i}`} className="eb-item">
            <div className="eb-topic">{e.topic}</div>
            <div className="eb-time">{e.enqueuedTime?.replace('T', ' ').slice(0, 19)}</div>
            {e.subject && <div className="eb-subject">{e.subject}</div>}
            <pre className="eb-body">{typeof e.body === 'string' ? e.body.slice(0, 800) : JSON.stringify(e.body, null, 2).slice(0, 800)}</pre>
          </div>
        ))}
      </div>
    </div>
  );
}

function ToolsPanel({ agents, onReload }: { agents: Agent[]; onReload: () => void }) {
  const [catalog, setCatalog] = useState<HubServer[]>([]);
  const [hub, setHub] = useState<{ version: string; status: string; requiredMissing: string[]; alerts: HubAlert[] }>({
    version: '', status: 'ok', requiredMissing: [], alerts: [],
  });
  const [busy, setBusy] = useState('');
  const [tool, setTool] = useState('');
  const [scan, setScan] = useState<any>(null);
  const [addTool, setAddTool] = useState('');
  const [msg, setMsg] = useState('');

  const refresh = useCallback(() => {
    api.toolsCatalog()
      .then((c) => {
        setCatalog(c.servers);
        setHub({ version: c.hubVersion, status: c.status, requiredMissing: c.requiredMissing, alerts: c.alerts });
      })
      .catch(() => {});
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  async function reconnect(key?: string) {
    setBusy(key ?? 'all');
    try {
      const res = await api.toolsReconnect(key);
      setMsg(
        `reconnect ${res.requested}: ${res.reconnectedCount} reachable` +
          (res.unreachableRequired.length ? ` \u2014 REQUIRED unreachable: ${res.unreachableRequired.join(', ')}` : ''),
      );
      refresh();
    } catch (e) {
      setMsg(`reconnect failed: ${String(e)}`);
    } finally {
      setBusy('');
    }
  }

  async function doScan() {
    setScan(await api.toolsScan(tool || undefined));
  }
  async function applyUpdate(remove: boolean) {
    if (!addTool.trim()) return;
    setMsg('applying…');
    const res = await api.toolsUpdate(remove ? { remove: [addTool] } : { add: [addTool] });
    setMsg(`${remove ? 'removed from' : 'added to'} ${res.changed?.length ?? 0} agents`);
    onReload();
  }

  return (
    <div className="tools">
      {hub.status === 'degraded' && (
        <div className="hub-alert" role="alert">
          <strong>{'\u26a0'} Required hub surface dropped.</strong>{' '}
          Missing/undeployed: {hub.requiredMissing.join(', ')}. This surface must be available in
          copilot/teams/windows/web. A CRITICAL alert has been raised.{' '}
          <button disabled={busy !== ''} onClick={() => reconnect()}>Reconnect all</button>
        </div>
      )}
      <div className="tools-head">
        <h4>MCP hub catalog ({catalog.length} servers){hub.version ? ` \u00b7 v${hub.version}` : ''}</h4>
        <button disabled={busy !== ''} onClick={() => reconnect()}>
          {busy === 'all' ? 'Reconnecting\u2026' : 'Reconnect all'}
        </button>
      </div>
      <div className="hub-list">
        {catalog.map((s) => (
          <div key={s.key} className={`hub ${s.writeGated ? 'gated' : ''} ${s.deployed === false ? 'undeployed' : ''} ${s.required ? 'required' : ''}`}>
            <span className="hub-key">{s.key}</span>
            <span className="hub-tier">{s.tier ?? s.kind}</span>
            {s.required && <span className="hub-badge req">required</span>}
            {s.writeGated && <span className="hub-badge">write-gated</span>}
            <button className="hub-reconnect" disabled={busy !== ''} onClick={() => reconnect(s.key)}>
              {busy === s.key ? '\u2026' : 'reconnect'}
            </button>
          </div>
        ))}
      </div>
      <h4>Scan &amp; update agent tool grants ({agents.length} agents)</h4>
      <div className="scan-row">
        <input placeholder="tool key (e.g. eventbus-mcp/*)" value={tool} onChange={(e) => setTool(e.target.value)} />
        <button onClick={doScan}>Scan</button>
      </div>
      {scan?.granted && (
        <div className="scan-result">
          <div>granted: {scan.granted.length} · missing: {scan.missing.length}</div>
          <div className="muted small">missing: {scan.missing.slice(0, 20).join(', ')}</div>
        </div>
      )}
      <div className="scan-row">
        <input placeholder="tool to add/remove across all agents" value={addTool} onChange={(e) => setAddTool(e.target.value)} />
        <button onClick={() => applyUpdate(false)}>Add to all</button>
        <button onClick={() => applyUpdate(true)}>Remove from all</button>
      </div>
      {msg && <div className="muted small">{msg}</div>}
    </div>
  );
}

function ConnectorsPanel() {
  const [items, setItems] = useState<Connector[]>([]);
  const [form, setForm] = useState({ name: '', type: 'mcp', baseUrl: '', description: '', secretRef: '' });
  const [msg, setMsg] = useState('');

  const load = useCallback(() => api.connectors().then((c) => setItems(c.connectors)).catch(() => {}), []);
  useEffect(() => {
    void load();
  }, [load]);

  async function add() {
    if (!form.name.trim()) return;
    try {
      await api.addConnector(form);
      setForm({ name: '', type: 'mcp', baseUrl: '', description: '', secretRef: '' });
      setMsg('added');
      void load();
    } catch (e) {
      setMsg(String(e));
    }
  }

  return (
    <div className="connectors">
      <h4>Connectors ({items.length})</h4>
      {items.map((c) => (
        <div key={c.id} className="conn">
          <div>
            <strong>{c.name}</strong> <span className="muted">[{c.type}]</span>
          </div>
          <div className="muted small">{c.baseUrl}</div>
          <button
            className="link"
            onClick={async () => {
              await api.deleteConnector(c.id);
              void load();
            }}
          >
            remove
          </button>
        </div>
      ))}
      <h4>Add connector</h4>
      <input placeholder="name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
      <select value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })}>
        {['mcp', 'http', 'webhook', 'eventgrid', 'servicebus', 'graph', 'custom'].map((t) => (
          <option key={t} value={t}>
            {t}
          </option>
        ))}
      </select>
      <input placeholder="baseUrl (https://…)" value={form.baseUrl} onChange={(e) => setForm({ ...form, baseUrl: e.target.value })} />
      <input placeholder="secret ref (Key Vault secret NAME)" value={form.secretRef} onChange={(e) => setForm({ ...form, secretRef: e.target.value })} />
      <input placeholder="description" value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} />
      <button onClick={add}>Add connector</button>
      {msg && <div className="muted small">{msg}</div>}
    </div>
  );
}

function FilesPanel() {
  const [items, setItems] = useState<StoredFile[]>([]);
  const load = useCallback(() => api.files().then((f) => setItems(f.files)).catch(() => {}), []);
  useEffect(() => {
    void load();
  }, [load]);

  async function create() {
    const name = window.prompt('File name:', 'note.txt');
    if (!name) return;
    const content = window.prompt('Content:') ?? '';
    await api.createFile(name, content);
    void load();
  }

  return (
    <div className="files">
      <div className="scan-row">
        <button onClick={create}>Create file</button>
        <button onClick={load}>Refresh</button>
      </div>
      {items.map((f) => (
        <div key={f.id} className="file-item">
          <a href={`/api/files/${encodeURIComponent(f.relPath)}`} target="_blank" rel="noreferrer">
            {f.name}
          </a>
          <span className="muted small">{f.size} bytes</span>
        </div>
      ))}
      {items.length === 0 && <div className="muted">No files yet.</div>}
    </div>
  );
}
