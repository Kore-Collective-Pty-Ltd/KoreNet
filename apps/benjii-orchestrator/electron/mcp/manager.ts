import path from 'node:path';
import fs from 'node:fs';
import { spawn, ChildProcess } from 'node:child_process';
import { setTimeout as delay } from 'node:timers/promises';
import { Client } from '@modelcontextprotocol/sdk/client/index.js';
import { StreamableHTTPClientTransport } from '@modelcontextprotocol/sdk/client/streamableHttp.js';
import { KORENET_MCP_SERVERS, ENV_PASSTHROUGH, McpServerSpec } from '../config/servers.js';

/** Base TCP port; each server gets BASE_PORT + its index in the registry. */
const BASE_PORT = 8790;

export interface McpToolRef {
  serverId: string;
  serverLabel: string;
  name: string;
  description: string;
  inputSchema: unknown;
  gated: boolean;
}

export interface ConnectedServer {
  spec: McpServerSpec;
  client: Client;
  transport?: StreamableHTTPClientTransport;
  child?: ChildProcess;
  port?: number;
  tools: McpToolRef[];
  status: 'connected' | 'error' | 'disconnected';
  error?: string;
}

/**
 * Manages the lifecycle of every KoreNet MCP server Benjii orchestrates.
 * Servers are spawned as `node <entry>` child processes speaking MCP over stdio.
 * This is the single wire between the desktop orchestrator and the live mesh.
 */
export class McpManager {
  private readonly repoRoot: string;
  /** Directory of bundled single-file MCP servers (<id>.cjs), if present. */
  private readonly bundledDir?: string;
  /** Non-secret env defaults (e.g. KORENET_API_BASE_URL) so servers can start. */
  private readonly envDefaults: Record<string, string>;
  private readonly servers = new Map<string, ConnectedServer>();
  private onEvent?: (evt: { type: string; serverId: string; detail?: string }) => void;

  constructor(opts: {
    repoRoot: string;
    bundledDir?: string;
    envDefaults?: Record<string, string>;
    onEvent?: McpManager['onEvent'];
  }) {
    this.repoRoot = opts.repoRoot;
    this.bundledDir = opts.bundledDir;
    this.envDefaults = opts.envDefaults ?? {};
    this.onEvent = opts.onEvent;
  }

  private buildEnv(): NodeJS.ProcessEnv {
    // Start from non-secret config defaults, then let the real environment
    // (Key Vault / Workload Identity injected) override anything it provides.
    const env: NodeJS.ProcessEnv = { ...this.envDefaults };
    for (const key of ENV_PASSTHROUGH) {
      if (process.env[key] !== undefined) env[key] = process.env[key];
    }
    // Ask servers to run in read-only observability mode where supported.
    env.KORENET_MCP_MODE = process.env.KORENET_MCP_MODE ?? 'observability';
    return env;
  }

  async connectAll(): Promise<void> {
    await Promise.allSettled(KORENET_MCP_SERVERS.map((s) => this.connect(s.id)));
  }

  /**
   * Resolve how to launch a server: prefer the bundled single-file .cjs (run via
   * Electron's embedded Node so no system Node is required); otherwise fall back
   * to the repo's built dist entry launched with `node` (dev).
   */
  private resolveLaunch(spec: McpServerSpec): { command: string; args: string[]; cwd: string; extraEnv: Record<string, string> } {
    if (this.bundledDir) {
      const bundle = path.join(this.bundledDir, `${spec.id}.cjs`);
      if (fs.existsSync(bundle)) {
        return {
          command: process.execPath, // Electron binary, run as Node
          args: [bundle, ...(spec.args ?? [])],
          cwd: this.bundledDir,
          extraEnv: { ELECTRON_RUN_AS_NODE: '1' },
        };
      }
    }
    const entryPath = path.resolve(this.repoRoot, spec.entry);
    return { command: 'node', args: [entryPath, ...(spec.args ?? [])], cwd: path.dirname(entryPath), extraEnv: {} };
  }

  async connect(serverId: string): Promise<ConnectedServer | undefined> {
    const index = KORENET_MCP_SERVERS.findIndex((s) => s.id === serverId);
    const spec = index >= 0 ? KORENET_MCP_SERVERS[index] : undefined;
    if (!spec) return undefined;
    if (this.servers.get(serverId)?.status === 'connected') return this.servers.get(serverId);

    const port = BASE_PORT + index;
    const launch = this.resolveLaunch(spec);
    let child: ChildProcess | undefined;
    try {
      // Launch the server in its intended HTTP mode (stdio path logs to stdout
      // and would corrupt the JSON-RPC stream). Each server binds a unique port.
      child = spawn(launch.command, launch.args, {
        cwd: launch.cwd,
        env: {
          ...(this.buildEnv() as Record<string, string>),
          ...launch.extraEnv,
          MCP_HTTP_ENABLED: 'true',
          HEALTH_PORT: String(port),
          PORT: String(port),
        },
        stdio: ['ignore', 'pipe', 'pipe'],
        windowsHide: true,
      });
      child.stderr?.on('data', (d) =>
        this.onEvent?.({ type: 'server-log', serverId, detail: String(d).slice(0, 300) }),
      );
      child.on('exit', (code) => {
        const cur = this.servers.get(serverId);
        if (cur) cur.status = 'disconnected';
        this.onEvent?.({ type: 'server-exit', serverId, detail: `exit ${code}` });
      });

      const baseUrl = `http://127.0.0.1:${port}`;
      await this.waitForHealth(baseUrl, 20_000);

      const transport = new StreamableHTTPClientTransport(new URL(`${baseUrl}/mcp`));
      const client = new Client(
        { name: 'benjii-orchestrator', version: '1.0.0' },
        { capabilities: {} },
      );
      await client.connect(transport);

      const list = await client.listTools();
      const tools: McpToolRef[] = list.tools.map((t) => ({
        serverId: spec.id,
        serverLabel: spec.label,
        name: t.name,
        description: t.description ?? '',
        inputSchema: t.inputSchema,
        gated: this.isGated(spec, t.name),
      }));

      const connected: ConnectedServer = {
        spec,
        client,
        transport,
        child,
        port,
        tools,
        status: 'connected',
      };
      this.servers.set(serverId, connected);
      this.onEvent?.({ type: 'server-connected', serverId, detail: `${tools.length} tools on :${port}` });
      return connected;
    } catch (err) {
      const message = err instanceof Error ? err.message : String(err);
      try {
        child?.kill();
      } catch {
        /* best-effort */
      }
      this.servers.set(serverId, {
        spec,
        client: undefined as unknown as Client,
        child,
        port,
        tools: [],
        status: 'error',
        error: message,
      });
      this.onEvent?.({ type: 'server-error', serverId, detail: message });
      return this.servers.get(serverId);
    }
  }

  private isGated(spec: McpServerSpec, toolName: string): boolean {
    if (!spec.gatedTools) return false;
    return spec.gatedTools.includes('*') || spec.gatedTools.includes(toolName);
  }

  /** Poll the server's /healthz (or /health) until it responds 200 or times out. */
  private async waitForHealth(baseUrl: string, timeoutMs: number): Promise<void> {
    const deadline = Date.now() + timeoutMs;
    let lastErr = 'no response';
    while (Date.now() < deadline) {
      for (const p of ['/healthz', '/health']) {
        try {
          const res = await fetch(`${baseUrl}${p}`, { method: 'GET' });
          if (res.ok) return;
          lastErr = `HTTP ${res.status}`;
        } catch (e) {
          lastErr = e instanceof Error ? e.message : String(e);
        }
      }
      await delay(300);
    }
    throw new Error(`health check timed out (${lastErr})`);
  }

  listServers(): ConnectedServer[] {
    return Array.from(this.servers.values());
  }

  allTools(): McpToolRef[] {
    return this.listServers().flatMap((s) => s.tools);
  }

  findTool(serverId: string, name: string): McpToolRef | undefined {
    return this.servers.get(serverId)?.tools.find((t) => t.name === name);
  }

  async callTool(serverId: string, name: string, args: Record<string, unknown>): Promise<unknown> {
    const server = this.servers.get(serverId);
    if (!server || server.status !== 'connected') {
      throw new Error(`MCP server '${serverId}' is not connected`);
    }
    const result = await server.client.callTool({ name, arguments: args });
    return result;
  }

  async shutdown(): Promise<void> {
    for (const s of this.servers.values()) {
      try {
        await s.client?.close?.();
      } catch {
        /* best-effort */
      }
      try {
        await s.transport?.close?.();
      } catch {
        /* best-effort */
      }
      try {
        s.child?.kill();
      } catch {
        /* best-effort */
      }
    }
    this.servers.clear();
  }
}
