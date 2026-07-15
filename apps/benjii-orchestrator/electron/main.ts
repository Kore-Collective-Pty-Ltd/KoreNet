import { app, BrowserWindow, ipcMain, dialog, shell } from 'electron';
// electron-updater is CommonJS with `__esModule` set but NO `default` export, so a
// default import compiles to `electron_updater_1.default` which is `undefined` and
// throws "Cannot destructure property 'autoUpdater' of undefined" at module load.
// Use the named import so it binds to the real `autoUpdater` export.
import { autoUpdater } from 'electron-updater';
import path from 'node:path';
import fs from 'node:fs';
import { McpManager } from './mcp/manager.js';
import { LlmClient } from './agent/llm.js';
import { loadBenjiiPersona } from './agent/benjii-persona.js';
import { detectRepoRoot, resolveWorkspaces, WorkspaceConfig, ResolvedWorkspace } from './agent/workspace.js';
import { BenjiiOrchestrator, OrchestratorStep } from './agent/orchestrator.js';
import { MeshBridge, MeshEvent } from './mesh/mesh-bridge.js';
import { m365Login, m365Configured, M365Identity, loadPersistedM365Config, setRuntimeM365Config, setM365Password, getM365Config } from './auth/m365.js';
import { loadPersistedKoreId, setKoreId, koreIdStatus, koreIdSatisfied } from './auth/koreid.js';
import { provisionUserCredentials, credentialStatus, provisionFromEnv } from './auth/credentials.js';
import { lickKeyAvailable } from './agent/lick.js';
import { generateEnvelope, verifyEnvelope, SqgaEnvelope } from './agent/envelope.js';
import { memoryPing, memoryStatus, registerPresence, listPresence, PresenceWindow, MemorySyncEngine, MemoryChange } from './agent/memory.js';
import { runSync } from './agent/sync.js';
import { loadSettings, setSettings, settingsStatus, pullFromKoreConfigSA, provisionFromCache } from './agent/config-store.js';
import { synthesizeSpeech, transcribeAudio } from './agent/speech.js';

let win: BrowserWindow | null = null;
let mcp: McpManager;
let orchestrator: BenjiiOrchestrator;
let mesh: MeshBridge | undefined;
let identity: M365Identity | null = null;
// Cache the latest boot payloads so we can (re)send them once the renderer has
// actually attached its IPC listeners — otherwise a fast bootstrap races the
// renderer and the boot:state message is dropped, leaving an empty scaffold.
let lastBoot: unknown = null;
let lastBootError: string | null = null;
/** Active presence windows (other environments/users on the shared mesh). */
let presenceWindows: PresenceWindow[] = [];

/** Real-time shared-memory + presence sync engine (started after provisioning). */
let memorySync: MemorySyncEngine | undefined;
/**
 * In-memory ring of LICK-signed SQGA envelopes for the auth / credential /
 * settings events (the "above" features). Bounded; audit records only — never
 * carries secrets. Surfaced to the renderer via the `auth:envelopes` IPC.
 */
const authEnvelopes: SqgaEnvelope[] = [];
function recordEnvelope(eventType: string, payload: unknown, correlationId?: string): SqgaEnvelope {
  const env = generateEnvelope(eventType, payload, { correlationId, actor: 'benjii-prime' });
  authEnvelopes.push(env);
  if (authEnvelopes.length > 100) authEnvelopes.shift();
  // Structured, non-secret audit line to stdout (the app log).
  console.log(
    JSON.stringify({
      korenet_event: 'sqga.envelope',
      eventType: env.eventType,
      correlationId: env.correlationId,
      signed: env.signed,
      keySource: env.lick?.keySource,
      payloadSha256: env.payloadSha256,
      ts: env.ts,
    }),
  );
  return env;
}
/** Latest resolved workspaces (so the sync IPC can find the korenet_root path). */
let resolvedWorkspaces: ResolvedWorkspace[] = [];
/** Re-send the current boot state to the renderer (assigned inside bootstrap). */
let refreshBoot: (() => void) | null = null;

const APP_DIR = path.resolve(__dirname, '..');
const repoRoot = detectRepoRoot(APP_DIR);

/** Where the self-contained bundled MCP servers live (packaged vs dev). */
function bundledServersDir(): string | undefined {
  const packaged = path.join(process.resourcesPath ?? '', 'mcp-servers');
  if (process.resourcesPath && fs.existsSync(packaged)) return packaged;
  const dev = path.join(APP_DIR, 'resources', 'mcp-servers');
  if (fs.existsSync(dev)) return dev;
  return undefined;
}

function loadConfig(): WorkspaceConfig & Record<string, any> {
  const p = path.join(APP_DIR, 'config', 'benjii.config.json');
  return JSON.parse(fs.readFileSync(p, 'utf8'));
}

function send(channel: string, payload: unknown): void {
  if (channel === 'boot:state') lastBoot = payload;
  if (channel === 'boot:error') lastBootError = payload as string;
  // On shutdown `win` is still a non-null reference but its webContents is torn
  // down, so a late send() (from timers/updater) throws "Object has been
  // destroyed". A null-check alone is insufficient; check isDestroyed() too.
  if (win && !win.isDestroyed() && !win.webContents.isDestroyed()) {
    win.webContents.send(channel, payload);
  }
}

/** Resend the cached boot state/error to the renderer (after it is ready). */
function resendBoot(): void {
  if (!win || win.isDestroyed() || win.webContents.isDestroyed()) return;
  if (lastBoot) win.webContents.send('boot:state', lastBoot);
  if (lastBootError) win.webContents.send('boot:error', lastBootError);
}

async function bootstrap(): Promise<void> {
  // Idempotent: tear down any previous mesh/bridge before re-wiring (e.g. after
  // the operator connects korenet_root) so we never leak server processes.
  mesh?.stop();
  await mcp?.shutdown();

  const config = loadConfig();
  const persona = loadBenjiiPersona(repoRoot);
  const workspaces = resolveWorkspaces(repoRoot, config);
  resolvedWorkspaces = workspaces;
  const llm = new LlmClient();

  mcp = new McpManager({
    repoRoot,
    bundledDir: bundledServersDir(),
    envDefaults: config.serverEnv ?? {},
    onEvent: (evt) => send('mesh:server-event', evt),
  });

  orchestrator = new BenjiiOrchestrator({
    persona,
    mcp,
    llm,
    workspaces,
    maxSteps: config.devinSkillset?.maxSteps ?? 40,
  });

  if (config.mesh?.eventStream) {
    mesh = new MeshBridge({
      mcp,
      topics: config.mesh.eventStream.topics,
      pollSeconds: config.mesh.eventStream.pollSeconds ?? 15,
      onEvent: (evt: MeshEvent) => send('mesh:event', evt),
    });
  }

  // Build the boot payload from the CURRENT mesh state (servers may still be
  // connecting). This is a snapshot so it can be re-sent as the mesh comes up.
  const buildBootPayload = () => ({
    persona: {
      name: persona.name,
      description: persona.description,
      model: persona.model,
      sovereigntyTier: persona.sovereigntyTier,
      sourcePath: persona.sourcePath,
      toolCount: persona.toolBindings.length,
      subAgents: persona.subAgents.map((a) => ({
        name: a.name,
        role: a.role,
        toolsets: a.toolsets,
        gatedCommit: a.gatedCommit,
        kind: a.kind ?? 'worker',
        devinCapable: Boolean(a.devinCapable),
        capabilities: a.capabilities ?? [],
      })),
    },
    desks: persona.desks.map((d) => ({
      name: d.name,
      focus: d.focus,
      toolsets: d.toolsets,
      readOnly: d.readOnly,
    })),
    workspaces,
    servers: mcp.listServers().map((s) => ({
      id: s.spec.id,
      label: s.spec.label,
      status: s.status,
      error: s.error,
      readOnly: s.spec.readOnly,
      toolCount: s.tools.length,
    })),
    tools: mcp.allTools().map((t) => ({ serverId: t.serverId, name: t.name, gated: t.gated, description: t.description })),
    llm: { provider: llm.config.provider, model: llm.config.model, configured: llm.isConfigured() },
    identity: identity ?? { authenticated: false },
    koreId: koreIdStatus(),
    lick: lickKeyAvailable(),
    credentials: credentialStatus(),
    memory: memoryStatus(),
    environments: presenceWindows,
    docs: {
      sharepointUrl:
        process.env[config.docs?.sharepointUrlEnv ?? 'BENJII_SHAREPOINT_DOCS_URL'] ||
        config.docs?.sharepointUrl ||
        'https://4one7.sharepoint.com/sites/Docs',
    },
  });

  // Env / Key Vault credential fallback: provision LICK / fleet JWT / mTLS from
  // the OS environment up front, so those integrations work even when the M365
  // credential broker is unavailable and before interactive sign-in completes.
  provisionFromEnv();

  // Push initial state to the renderer IMMEDIATELY — never gate the whole UI
  // behind mesh connectivity. The mesh then connects in the background and we
  // refresh the panels as servers come up.
  refreshBoot = () => send('boot:state', buildBootPayload());
  send('boot:state', buildBootPayload());

  // Provision the signed-in user's sovereign credentials + shared memory/presence
  // in the background (skipped for the dev bypass / when not signed in yet).
  void provisionCurrentIdentity();

  void mcp
    .connectAll()
    .then(() => {
      send('boot:state', buildBootPayload());
      mesh?.start();
    })
    .catch((err) => {
      // A mesh failure must not blank the app; surface it and keep the UI live.
      send('boot:state', buildBootPayload());
      send('mesh:server-event', {
        type: 'error',
        serverId: '*',
        detail: err instanceof Error ? err.message : String(err),
      });
    });
}


/**
 * Start (or re-point) the real-time shared-memory + presence sync engine so the
 * primary identity stays PRESENT across every user and shared memories stream
 * live to this window. Idempotent and fail-closed.
 */
function startMemorySync(): void {
  // Fail-closed: no presence/sync until the operator's KoreID is entered up front.
  if (!koreIdSatisfied()) return;
  if (!memorySync) {
    memorySync = new MemorySyncEngine({
      onStatus: (status) => {
        send('memory:status', status);
        refreshBoot?.();
      },
      onPresence: (windows: PresenceWindow[]) => {
        presenceWindows = windows;
        send('presence:windows', windows);
        refreshBoot?.();
      },
      onMemory: (changes: MemoryChange[]) => send('memory:changes', changes),
    });
  }
  memorySync.setIdentity(identity);
  if (!memorySync.isRunning()) memorySync.start(identity);
}

/**
 * Provision the current identity's sovereign credentials (LICK / fleet JWT /
 * mTLS) + connect shared memory + register presence, refreshing the boot state.
 * Fail-closed and a no-op when not signed in or on the dev bypass.
 */
async function provisionCurrentIdentity(): Promise<void> {
  try {
    // Auto-load the sovereign identity + secrets from the ENCRYPTED local cache
    // (written by the last successful koreconfigsa pull) so LICK/JWT/mTLS +
    // GitHub creds are available IMMEDIATELY on this launch, before/without a
    // live broker or koreconfigsa round-trip. Fail-closed: no cache = no-op.
    try {
      const cached = provisionFromCache();
      if (cached.ok && cached.pulled.length) {
        await mcp?.connectAll();
        refreshBoot?.();
      }
    } catch {
      /* fail-closed: cache miss/decrypt failure leaves creds unprovisioned */
    }
    if (identity?.authenticated && !identity.bypass) {
      await provisionUserCredentials(identity);
      refreshBoot?.();
      // Credentials (LICK signing key / GitHub token) are now in the process
      // environment. Any MCP server that fail-closed at first boot — before the
      // koreconfigsa blob was pulled (e.g. koreoracle needs KORE_LICK_HMAC_KEY,
      // github needs a token) — is retried now that its secret is available.
      // connectAll() is idempotent: already-connected servers are skipped.
      try {
        await mcp?.connectAll();
        refreshBoot?.();
      } catch {
        /* fail-open: a reconnect failure is surfaced via server events */
      }
      await memoryPing();
      if (koreIdSatisfied()) {
        await registerPresence(identity);
        presenceWindows = (await listPresence()).windows;
        startMemorySync();
      }
      const cs = credentialStatus();
      recordEnvelope('credentials.provisioned', {
        upn: identity.username,
        hasLick: cs.lick,
        hasJwt: cs.jwt,
        hasMtls: cs.mtls,
        source: cs.source,
      });
    }
  } catch {
    /* fail-closed: leave credentials/memory unprovisioned */
  }
  refreshBoot?.();
}

/** Run the M365 sign-in on demand (from the UI), then provision. */
async function signInAndProvision(): Promise<M365Identity> {
  identity = await m365Login();
  recordEnvelope(identity.authenticated ? 'm365.signin.success' : 'm365.signin.failure', {
    authenticated: identity.authenticated,
    upn: identity.username,
    tenantId: identity.tenantId,
    bypass: Boolean(identity.bypass),
    error: identity.error,
  });
  await provisionCurrentIdentity();
  return identity;
}

function registerIpc(): void {
  // Renderer handshake: once React has mounted and attached its IPC listeners it
  // calls this, and we (re)send the cached boot state so nothing is lost to the race.
  ipcMain.on('renderer:ready', () => resendBoot());

  // On-demand Microsoft 365 sign-in from the UI (returns the identity result).
  ipcMain.handle('auth:signin', async () => {
    const id = await signInAndProvision();
    return { authenticated: id.authenticated, name: id.name, username: id.username, tenantId: id.tenantId, bypass: id.bypass, error: id.error };
  });

  // Configure (and persist) the M365 client id / tenant / username the operator
  // entered, plus the session password (held in main-process memory only).
  ipcMain.handle(
    'auth:configure',
    async (_e, cfg: { clientId?: string; tenantId?: string; username?: string; password?: string }) => {
      setRuntimeM365Config(cfg?.clientId, cfg?.tenantId, cfg?.username);
      if (cfg?.password !== undefined) setM365Password(cfg.password);
      recordEnvelope('m365.config.changed', {
        clientIdSet: Boolean(cfg?.clientId),
        tenantIdSet: Boolean(cfg?.tenantId),
        usernameSet: Boolean(cfg?.username),
        passwordSet: Boolean(cfg?.password),
      });
      return m365Configured();
    },
  );

  // Return the recent LICK-signed SQGA envelopes (audit records, no secrets).
  ipcMain.handle('auth:envelopes', async () => authEnvelopes.slice(-50).reverse());
  // Verify a LICK-signed SQGA envelope (recompute digest + verify HMAC).
  ipcMain.handle('auth:verify-envelope', async (_e, env: SqgaEnvelope) => verifyEnvelope(env));

  // Report whether M365 is configured (a client id is present) / disabled.
  ipcMain.handle('auth:status', async () => m365Configured());

  // KoreID (entered up front): read status; set + self-register presence/sync.
  ipcMain.handle('koreid:get', async () => koreIdStatus());
  ipcMain.handle('koreid:set', async (_e, id: string) => {
    setKoreId(id);
    // Now a KoreID is present: provision presence + start real-time sync (fail-open on errors).
    void provisionCurrentIdentity();
    startMemorySync();
    refreshBoot?.();
    return koreIdStatus();
  });

  // Settings window: read status, save config, and pull secrets from KoreConfigSA.
  ipcMain.handle('settings:get', async () => ({ ...settingsStatus(), m365: getM365Config() }));
  ipcMain.handle('settings:set', async (_e, patch: Record<string, unknown>) => {
    const p = patch as {
      m365?: { clientId?: string; tenantId?: string; username?: string; password?: string };
      github?: { org?: string; user?: string; apiUrl?: string; token?: string };
      devops?: { org?: string; project?: string; apiUrl?: string; token?: string };
      sharepoint?: { url?: string };
      azure?: { tenantId?: string; subscriptionId?: string; clientId?: string; clientSecret?: string };
      koreconfigsa?: { account?: string; container?: string; blob?: string };
    };
    if (p.m365) {
      setRuntimeM365Config(p.m365.clientId, p.m365.tenantId, p.m365.username);
      if (p.m365.password !== undefined) setM365Password(p.m365.password);
    }
    setSettings(p);
    refreshBoot?.();
    return { ...settingsStatus(), m365: getM365Config() };
  });
  ipcMain.handle('settings:pull-koreconfigsa', async () => {
    const r = await pullFromKoreConfigSA();
    refreshBoot?.();
    return { ...r, status: { ...settingsStatus(), m365: getM365Config() } };
  });

  // Open the local korenet_root folder in the OS file explorer.
  ipcMain.handle('shell:open-path', async (_e, p: string) => {
    if (!p || typeof p !== 'string') return { ok: false, error: 'no path' };
    const err = await shell.openPath(p);
    return err ? { ok: false, error: err } : { ok: true };
  });

  // Open an external https link (e.g. the SharePoint docs site) in the browser.
  // Only http(s) is permitted — never file:, javascript:, or other schemes.
  ipcMain.handle('shell:open-external', async (_e, url: string) => {
    if (!/^https?:\/\//i.test(url ?? '')) return { ok: false, error: 'only http(s) links are allowed' };
    await shell.openExternal(url);
    return { ok: true };
  });

  // Sync korenet_root between the local machine, GitHub, and SharePoint. This is
  // state-changing (git push + SharePoint docs-sync) so it is operator-gated.
  ipcMain.handle('sync:run', async (_e, target: 'github' | 'sharepoint' | 'both') => {
    const ws = resolvedWorkspaces.find((w) => w.id === 'korenet_root');
    const root = ws?.path;
    const res = await dialog.showMessageBox(win!, {
      type: 'warning',
      buttons: ['Sync', 'Cancel'],
      defaultId: 1,
      cancelId: 1,
      title: `Sync korenet_root → ${target}`,
      message: `Sync the shared korenet_root folder to ${target === 'both' ? 'GitHub and SharePoint' : target}?`,
      detail: `Folder: ${root ?? '(not resolved / not connected)'}\n\nGitHub: two-way git sync (pull --rebase, then commit + push).\nSharePoint: triggers the KoreNet docs-sync service.\nBoth are state-changing.`,
    });
    if (res.response !== 0) return { ok: false, cancelled: true, results: [] };
    const results = await runSync(target, root);
    return { ok: results.length > 0 && results.every((r) => r.ok), results };
  });

  ipcMain.handle('agent:run', async (_e, message: string) => {
    const correlationId = BenjiiOrchestrator.newCorrelationId();
    send('agent:step', { correlationId, step: { type: 'thought', content: `Correlation ${correlationId}` } as OrchestratorStep });
    const answer = await orchestrator.run(message, {
      correlationId,
      onStep: (step) => send('agent:step', { correlationId, step }),
      confirm: async (request) => {
        const res = await dialog.showMessageBox(win!, {
          type: 'warning',
          buttons: ['Approve', 'Decline'],
          defaultId: 1,
          cancelId: 1,
          title: `Confirm: ${request.kind}`,
          message: request.title,
          detail: request.detail,
        });
        return res.response === 0;
      },
    });
    return { correlationId, answer };
  });

  ipcMain.handle('agent:reset', async () => {
    orchestrator.reset();
    return { ok: true };
  });

  // Voice: TTS (gpt-4o-mini-tts) + STT (whisper) on the sovereign OpenAI
  // deployment. Fail-closed: a provider error is returned to the renderer, never
  // fabricated audio/text.
  ipcMain.handle('speech:tts', async (_e, text: string, voice?: string) => {
    try {
      const r = await synthesizeSpeech(text, voice);
      return { ok: true, audioBase64: r.audioBase64, mimeType: r.mimeType };
    } catch (e) {
      return { ok: false, error: e instanceof Error ? e.message : String(e) };
    }
  });
  ipcMain.handle('speech:stt', async (_e, audioBase64: string, mimeType: string) => {
    try {
      const r = await transcribeAudio(audioBase64, mimeType);
      return { ok: true, text: r.text };
    } catch (e) {
      return { ok: false, error: e instanceof Error ? e.message : String(e) };
    }
  });

  // Live read-only mesh panel data. Only non-gated READ tools are callable here;
  // any gated/state-changing tool is rejected (those must go through chat with
  // the operator confirmation dialog). Returns real backend data or a precise
  // diagnostic so panels are never blank templates.
  ipcMain.handle('mesh:call', async (_e, serverId: string, tool: string, args: Record<string, unknown> = {}) => {
    const server = mcp.listServers().find((s) => s.spec.id === serverId);
    if (!server) return { ok: false, error: `server '${serverId}' is not registered` };
    if (server.status !== 'connected') {
      return { ok: false, error: `server '${serverId}' is ${server.status}${server.error ? `: ${server.error}` : ''}` };
    }
    const ref = mcp.findTool(serverId, tool);
    if (!ref) return { ok: false, error: `tool '${serverId}.${tool}' is not available` };
    if (ref.gated) return { ok: false, error: `tool '${serverId}.${tool}' is gated — direct Benjii in chat to run it with confirmation` };
    try {
      const raw = (await mcp.callTool(serverId, tool, args)) as { content?: Array<{ type: string; text?: string }>; isError?: boolean };
      const text = (raw?.content ?? []).filter((c) => c.type === 'text').map((c) => c.text ?? '').join('\n');
      let data: unknown = text;
      try {
        data = JSON.parse(text);
      } catch {
        /* keep as text */
      }
      return { ok: !raw?.isError, data, isError: !!raw?.isError };
    } catch (err) {
      return { ok: false, error: err instanceof Error ? err.message : String(err) };
    }
  });

  // Snapshot of current mesh server connection state (for panel headers/refresh).
  ipcMain.handle('mesh:servers', async () => {
    return mcp.listServers().map((s) => ({
      id: s.spec.id,
      label: s.spec.label,
      status: s.status,
      error: s.error,
      readOnly: s.spec.readOnly,
      toolCount: s.tools.length,
      tools: s.tools.map((t) => ({ name: t.name, gated: t.gated })),
    }));
  });

  ipcMain.handle('workspace:pick-korenet-root', async () => {
    const res = await dialog.showOpenDialog(win!, {
      title: 'Select the shared korenet_root folder (the one guy works in)',
      properties: ['openDirectory'],
    });
    if (res.canceled || !res.filePaths[0]) return { ok: false };
    process.env.BENJII_KORENET_ROOT = res.filePaths[0];
    await bootstrap(); // re-resolve workspaces with the new shared root
    return { ok: true, path: res.filePaths[0] };
  });
}

/**
 * Self-updating client: check the sovereign install feed for a newer build and
 * download it in the background. Fail-safe — update problems NEVER block the app,
 * and it is a no-op in dev (unpackaged) or when BENJII_AUTO_UPDATE=off.
 */
function initAutoUpdate(): void {
  if (process.env.BENJII_AUTO_UPDATE === 'off' || !app.isPackaged) return;
  try {
    autoUpdater.autoDownload = true;
    autoUpdater.autoInstallOnAppQuit = true;
    autoUpdater.on('update-available', (info) => send('update:available', { version: info.version }));
    autoUpdater.on('update-downloaded', (info) => send('update:ready', { version: info.version }));
    autoUpdater.on('error', (err) => send('update:error', err instanceof Error ? err.message : String(err)));
    // checkForUpdatesAndNotify() both emits 'error' AND rejects its promise; the
    // rejection MUST be caught or a packaged app shows the native "A JavaScript
    // error occurred in the main process" dialog on first launch (transient
    // network, unreachable feed, or signature/hash edge cases). Fail-soft: the
    // updater is best-effort and never blocks or crashes app startup.
    autoUpdater.checkForUpdatesAndNotify().catch((err) => {
      send('update:error', err instanceof Error ? err.message : String(err));
    });
  } catch (err) {
    send('update:error', err instanceof Error ? err.message : String(err));
  }
}

function createWindow(): void {
  win = new BrowserWindow({
    width: 1440,
    height: 900,
    backgroundColor: '#0a1628',
    title: 'KoreNation · Benjii Prime Quantum Sovereign Orchestrator',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  const devUrl = process.env.VITE_DEV_SERVER_URL;
  if (devUrl) void win.loadURL(devUrl);
  else void win.loadFile(path.join(APP_DIR, 'dist', 'index.html'));

  // Belt-and-suspenders: as soon as the page finishes loading, push the cached
  // boot state (covers the case where bootstrap finished before the window did).
  win.webContents.on('did-finish-load', () => resendBoot());

  // Null out the reference on close so any late timer/updater send() no-ops
  // instead of touching a destroyed webContents ("Object has been destroyed").
  win.on('closed', () => {
    win = null;
  });
}

app.whenReady().then(async () => {
  // M365 authentication — attempt sign-in up front if a client id is configured.
  // We do NOT hard-quit when it is unconfigured or cancelled: the app opens and
  // the operator can sign in from the UI (the 'Sign in with Microsoft 365'
  // button). Every privileged action stays credential-gated / fail-closed until
  // sign-in provisions the LICK key / fleet JWT / mTLS cert.
  loadPersistedM365Config();
  loadPersistedKoreId();
  loadSettings();
  const authCfg = m365Configured();
  if (authCfg.configured && !authCfg.disabled) {
    identity = await m365Login();
  } else if (authCfg.disabled) {
    identity = await m365Login(); // dev bypass -> authenticated:true, bypass:true
  } else {
    identity = { authenticated: false, error: 'Sign in with Microsoft 365 to provision your sovereign credentials.' };
  }
  registerIpc();
  createWindow();
  initAutoUpdate();
  try {
    await bootstrap();
  } catch (err) {
    send('boot:error', err instanceof Error ? err.message : String(err));
  }
  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on('window-all-closed', async () => {
  memorySync?.stop();
  mesh?.stop();
  await mcp?.shutdown();
  if (process.platform !== 'darwin') app.quit();
});
