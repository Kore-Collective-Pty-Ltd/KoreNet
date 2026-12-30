import type { Request, Response } from 'express';
import { randomUUID } from 'node:crypto';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StreamableHTTPServerTransport } from '@modelcontextprotocol/sdk/server/streamableHttp.js';

/** Optional sessionful transport for native per-chat tool palettes. Requires ingress
 * affinity with >1 replica. Lost/expired sessions return 404 for client reinitialization;
 * they never fall back to another user's palette or silently retry an operation.
 */
export function createSessionfulMcpHandler(options: {
  createServer: () => McpServer;
  principal: () => string | undefined;
  maxSessions?: number;
  idleMs?: number;
  initializationAckMs?: number;
}) {
  type Session = { server: McpServer; transport: StreamableHTTPServerTransport; principal: string; lastSeen: number; pending?: NodeJS.Timeout };
  const sessions = new Map<string, Session>();
  let initializing = 0;
  const max = options.maxSessions ?? 32;
  const ttl = options.idleMs ?? 15 * 60 * 1000;
  // A missing response can strand a freshly allocated session. Only an
  // authenticated follow-up with its session ID proves the caller received it.
  const ackMs = options.initializationAckMs ?? Math.min(ttl, 30000);
  function forget(id: string): void {
    clearTimeout(sessions.get(id)?.pending);
    sessions.delete(id);
  }
  const reap = setInterval(() => {
    for (const [id, session] of sessions) if (Date.now() - session.lastSeen > ttl) {
      forget(id);
      void session.server.close().catch(() => undefined);
    }
  }, Math.min(ttl, 30000));
  reap.unref();
  return async (req: Request, res: Response): Promise<void> => {
    const principal = options.principal();
    if (!principal) { res.status(401).json({ error: 'Entra user identity required for session tools' }); return; }
    const id = req.header('mcp-session-id');
    if (id) {
      const session = sessions.get(id);
      if (!session || Date.now() - session.lastSeen > ttl) {
        if (session) { forget(id); await session.server.close(); }
        res.status(404).json({ jsonrpc: '2.0', error: { code: -32001, message: 'Session expired or unavailable; reinitialize' }, id: null }); return;
      }
      if (session.principal !== principal) { res.status(403).json({ error: 'Session belongs to another authenticated principal' }); return; }
      clearTimeout(session.pending);
      session.pending = undefined;
      session.lastSeen = Date.now();
      await session.transport.handleRequest(req, res, req.body);
      return;
    }
    if (req.method !== 'POST' || req.body?.method !== 'initialize') {
      res.status(400).json({ jsonrpc: '2.0', error: { code: -32000, message: 'Initialize a new MCP session first' }, id: null }); return;
    }
    if (sessions.size + initializing >= max) { res.status(503).json({ error: 'Session capacity reached' }); return; }
    initializing++;
    // Keep both synchronous constructors inside the capacity guard. A
    // registration failure must not strand a slot until the pod restarts.
    let sessionId: string | undefined;
    let created: McpServer | undefined;
    try {
      const server = options.createServer();
      created = server;
      const transport = new StreamableHTTPServerTransport({
        sessionIdGenerator: randomUUID,
        onsessioninitialized: id => {
          sessionId = id;
          const expire = () => {
            const session = sessions.get(id);
            if (session?.server !== server || !session.pending) return;
            forget(id);
            void server.close().catch(() => undefined);
          };
          const pending = setTimeout(expire, ackMs);
          pending.unref();
          sessions.set(id, { server, transport, principal, lastSeen: Date.now(), pending });
          if (res.destroyed && !res.writableFinished) expire();
          else res.once('close', () => { if (!res.writableFinished) expire(); });
        },
      });
      transport.onclose = () => { if (sessionId) forget(sessionId); void server.close().catch(() => undefined); };
      await server.connect(transport);
      await transport.handleRequest(req, res, req.body);
      if (!sessionId) await server.close();
    } catch (error) {
      if (sessionId) forget(sessionId);
      await created?.close();
      throw error;
    } finally { initializing--; }
  };
}
