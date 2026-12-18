// Typed client for the KoreNet Chat Gateway API (same-origin in production).

import { getAuthHeader } from './auth';

export interface AgentTwin {
  instanceId: string;
  machine: string;
  user: string;
  environment: string;
  version: string;
  status: string;
  drifted: boolean;
  lastSeen: string;
}

export interface Agent {
  id: string;
  name: string;
  description: string;
  model: string;
  version: string;
  sourcePath: string;
  botId: string;
  toolCount: number;
  tools: string[];
  primaryEndpoint: string;
  twins: AgentTwin[];
  twinCount: number;
}

export interface ChatMessage {
  role: 'user' | 'assistant' | 'system';
  content: string;
}

export interface SessionMeta {
  id: string;
  title: string;
  agentId: string;
  twinId: string;
  createdAt: string;
  updatedAt: string;
  turnCount: number;
  preview: string;
}

export interface SessionTurn {
  role: 'user' | 'assistant' | 'system';
  content: string;
  ts?: string;
  meta?: { model?: string; provider?: string; usage?: any; memoryStored?: boolean };
}

export interface Session {
  id: string;
  title: string;
  agentId: string;
  twinId: string;
  createdAt: string;
  updatedAt: string;
  turns: SessionTurn[];
}

export interface BusEvent {
  topic: string;
  messageId: string | null;
  correlationId: string | null;
  subject: string | null;
  enqueuedTime: string | null;
  sequenceNumber: number | null;
  body: unknown;
}

export interface HubServer {
  key: string;
  kind?: string;
  tier?: string;
  deployed?: boolean;
  description?: string;
  writeGated?: boolean;
  transport?: string;
  url?: string;
  required?: boolean;
  surfaces?: string[];
  baseUrl?: string;
  probeUrl?: string;
}

export interface HubAlert {
  severity: string;
  code: string;
  key: string;
  message: string;
}

export interface HubCatalog {
  hubVersion: string;
  status: 'ok' | 'degraded';
  serverCount: number;
  requiredSurfaces: string[];
  requiredMissing: string[];
  alerts: HubAlert[];
  servers: HubServer[];
}

export interface ReconnectResult {
  requested: string;
  hubVersion: string;
  status: 'ok' | 'degraded';
  reconnectedCount: number;
  reconnected: string[];
  unreachableRequired: string[];
  requiredMissing: string[];
  results: { key: string; reachable: boolean | null; probeUrl: string | null; httpStatus?: number; detail?: string }[];
}

export interface Connector {
  id: string;
  name: string;
  type: string;
  baseUrl: string;
  description: string;
  authType: string;
  secretRef: string;
  enabled: boolean;
  createdAt: string;
}

export interface StoredFile {
  id: string;
  name: string;
  size: number;
  relPath: string;
  createdAt: string;
}

export type Rag = 'green' | 'amber' | 'red' | 'grey';

export interface StatusItem {
  id: string;
  label: string;
  rag: Rag;
  detail?: string;
  value?: unknown;
  tier?: string;
  required?: boolean;
  writeGated?: boolean;
  lastRun?: string;
}

export interface StatusView {
  id: string;
  label: string;
  rag: Rag;
  items: StatusItem[];
  pinned?: boolean;
  note?: string;
}

export interface StatusBoard {
  generatedAt: string;
  overallRag: Rag;
  live: boolean;
  summary: { green: number; amber: number; red: number; grey: number };
  views: StatusView[];
}

async function jget<T>(path: string): Promise<T> {
  const r = await fetch(path, { headers: { accept: 'application/json', ...(await getAuthHeader()) } });
  if (!r.ok) throw new Error(`${path} -> ${r.status}`);
  return (await r.json()) as T;
}

async function jsend<T>(path: string, method: string, body?: unknown): Promise<T> {
  const r = await fetch(path, {
    method,
    headers: { 'content-type': 'application/json', accept: 'application/json', ...(await getAuthHeader()) },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  if (!r.ok) throw new Error(`${path} -> ${r.status}: ${(await r.text()).slice(0, 300)}`);
  return (await r.json()) as T;
}

export const api = {
  status: () => jget<any>('/api/status'),
  statusBoard: (live = false) => jget<StatusBoard>(`/api/status/board${live ? '?live=1' : ''}`),
  agents: () => jget<{ agents: Agent[]; count: number }>('/api/agents'),
  reloadAgents: () => jsend<{ reloaded: number }>('/api/agents/reload', 'POST'),

  memoryHealth: () => jget<any>('/api/memory/health'),

  eventbusEvents: (maxPerTopic = 20) =>
    jget<{ events: BusEvent[]; topics: string[] }>(`/api/eventbus/events?maxPerTopic=${maxPerTopic}`),

  toolsCatalog: () => jget<HubCatalog>('/api/tools/catalog'),
  toolsReconnect: (key?: string) => jsend<ReconnectResult>('/api/tools/reconnect', 'POST', key ? { key } : {}),
  toolsHealth: () => jget<{ status: string; hubVersion: string; requiredSurfaces: string[]; requiredMissing: string[]; alerts: HubAlert[] }>('/api/tools/health'),
  toolsScan: (tool?: string) => jget<any>(`/api/tools/scan${tool ? `?tool=${encodeURIComponent(tool)}` : ''}`),
  toolsUpdate: (payload: { add?: string[]; remove?: string[]; agentIds?: string[] }) =>
    jsend<any>('/api/tools/update', 'POST', payload),

  connectors: () => jget<{ connectors: Connector[] }>('/api/connectors'),
  addConnector: (c: Partial<Connector>) => jsend<Connector>('/api/connectors', 'POST', c),
  deleteConnector: (id: string) => jsend<{ deleted: boolean }>(`/api/connectors/${id}`, 'DELETE'),

  // Durable, replica-shared agent chat sessions.
  sessions: () => jget<{ sessions: SessionMeta[]; count: number }>('/api/sessions'),
  createSession: (agentId: string, twinId = '', title = '') =>
    jsend<Session>('/api/sessions', 'POST', { agentId, twinId, title }),
  getSession: (id: string) => jget<Session>(`/api/sessions/${id}`),
  renameSession: (id: string, title: string) => jsend<SessionMeta>(`/api/sessions/${id}`, 'PATCH', { title }),
  clearSession: (id: string) => jsend<SessionMeta>(`/api/sessions/${id}/clear`, 'POST'),
  deleteSession: (id: string) => jsend<{ deleted: boolean }>(`/api/sessions/${id}`, 'DELETE'),

  files: () => jget<{ files: StoredFile[] }>('/api/files'),
  createFile: (name: string, content: string, contentType = 'text/plain') =>
    jsend<StoredFile>('/api/files/create', 'POST', { name, content, contentType }),

  image: (prompt: string, size = '1024x1024', quality = 'standard') =>
    jsend<{ b64_png: string; file: any }>('/api/image', 'POST', { prompt, size, quality }),

  async uploadFile(file: File): Promise<StoredFile> {
    const fd = new FormData();
    fd.append('file', file);
    const r = await fetch('/api/files', { method: 'POST', headers: await getAuthHeader(), body: fd });
    if (!r.ok) throw new Error(`upload -> ${r.status}`);
    return (await r.json()) as StoredFile;
  },

  async tts(text: string, voice?: string): Promise<Blob> {
    const r = await fetch('/api/tts', {
      method: 'POST',
      headers: { 'content-type': 'application/json', ...(await getAuthHeader()) },
      body: JSON.stringify({ text, voice }),
    });
    if (!r.ok) throw new Error(`tts -> ${r.status}`);
    return await r.blob();
  },

  async stt(audio: Blob): Promise<string> {
    const fd = new FormData();
    fd.append('file', audio, 'clip.webm');
    const r = await fetch('/api/stt', { method: 'POST', headers: await getAuthHeader(), body: fd });
    if (!r.ok) throw new Error(`stt -> ${r.status}`);
    return ((await r.json()) as { text: string }).text;
  },

  // Streaming chat via fetch + ReadableStream (SSE frames).
  async streamChat(
    payload: {
      agentId: string;
      messages: ChatMessage[];
      twinInstanceId?: string;
      useMemory?: boolean;
      model?: string;
      sessionId?: string;
    },
    onDelta: (text: string) => void,
    onDone: (meta: any) => void,
    onError: (msg: string) => void,
  ): Promise<void> {
    const r = await fetch('/api/chat', {
      method: 'POST',
      headers: { 'content-type': 'application/json', ...(await getAuthHeader()) },
      body: JSON.stringify(payload),
    });
    if (!r.ok || !r.body) {
      onError(`chat -> ${r.status}`);
      return;
    }
    const reader = r.body.getReader();
    const decoder = new TextDecoder();
    let buf = '';
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buf += decoder.decode(value, { stream: true });
      const frames = buf.split('\n\n');
      buf = frames.pop() ?? '';
      for (const frame of frames) {
        const line = frame.split('\n').find((l) => l.startsWith('data:'));
        if (!line) continue;
        try {
          const evt = JSON.parse(line.slice(5).trim());
          if (evt.type === 'delta') onDelta(evt.text);
          else if (evt.type === 'done') onDone(evt);
          else if (evt.type === 'error') onError(evt.message);
        } catch {
          /* ignore malformed frame */
        }
      }
    }
  },

  // EventBus SSE stream.
  streamEventBus(onEvents: (events: BusEvent[]) => void, signal: AbortSignal): void {
    (async () => {
      try {
        const r = await fetch('/api/eventbus/stream?intervalSeconds=8', {
          headers: await getAuthHeader(),
          signal,
        });
        if (!r.ok || !r.body) return;
        const reader = r.body.getReader();
        const decoder = new TextDecoder();
        let buf = '';
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          buf += decoder.decode(value, { stream: true });
          const frames = buf.split('\n\n');
          buf = frames.pop() ?? '';
          for (const frame of frames) {
            const line = frame.split('\n').find((l) => l.startsWith('data:'));
            if (!line) continue;
            try {
              const evt = JSON.parse(line.slice(5).trim());
              if (evt.type === 'events' && Array.isArray(evt.events)) onEvents(evt.events);
            } catch {
              /* ignore */
            }
          }
        }
      } catch {
        /* aborted or network error — caller restarts */
      }
    })();
  },
};
