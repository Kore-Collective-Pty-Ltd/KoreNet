import { contextBridge, ipcRenderer } from 'electron';

/**
 * Secure IPC bridge. The renderer never gets Node/Electron internals — only
 * this curated surface. All privileged work (MCP mesh, files, terminal, git,
 * runbooks) happens in the main process behind operator-confirmation gates.
 */
contextBridge.exposeInMainWorld('benjii', {
  run: (message: string): Promise<{ correlationId: string; answer: string }> =>
    ipcRenderer.invoke('agent:run', message),
  reset: (): Promise<{ ok: boolean }> => ipcRenderer.invoke('agent:reset'),

  // Voice — TTS (gpt-4o-mini-tts) + STT (whisper) via the sovereign OpenAI
  // deployment. Available to every agent the orchestrator drives.
  tts: (text: string, voice?: string): Promise<{ ok: boolean; audioBase64?: string; mimeType?: string; error?: string }> =>
    ipcRenderer.invoke('speech:tts', text, voice),
  stt: (audioBase64: string, mimeType: string): Promise<{ ok: boolean; text?: string; error?: string }> =>
    ipcRenderer.invoke('speech:stt', audioBase64, mimeType),
  pickKorenetRoot: (): Promise<{ ok: boolean; path?: string }> =>
    ipcRenderer.invoke('workspace:pick-korenet-root'),

  // Read-only mesh panel data. Only non-gated READ tools are callable here;
  // gated/state-changing tools are rejected and must go through chat with the
  // operator-confirmation dialog.
  meshCall: (
    serverId: string,
    tool: string,
    args: Record<string, unknown> = {},
  ): Promise<{ ok: boolean; data?: unknown; isError?: boolean; error?: string }> =>
    ipcRenderer.invoke('mesh:call', serverId, tool, args),
  meshServers: (): Promise<
    Array<{
      id: string;
      label: string;
      status: string;
      error?: string;
      readOnly: boolean;
      toolCount: number;
      tools: Array<{ name: string; gated: boolean }>;
    }>
  > => ipcRenderer.invoke('mesh:servers'),

  onBootState: (cb: (state: unknown) => void) => ipcRenderer.on('boot:state', (_e, s) => cb(s)),
  onBootError: (cb: (msg: string) => void) => ipcRenderer.on('boot:error', (_e, m) => cb(m)),
  onAgentStep: (cb: (payload: unknown) => void) => ipcRenderer.on('agent:step', (_e, p) => cb(p)),
  onMeshEvent: (cb: (evt: unknown) => void) => ipcRenderer.on('mesh:event', (_e, evt) => cb(evt)),
  onServerEvent: (cb: (evt: unknown) => void) => ipcRenderer.on('mesh:server-event', (_e, evt) => cb(evt)),
  // Real-time shared-memory + presence sync (primary-identity awareness).
  onMemoryStatus: (cb: (status: unknown) => void) => ipcRenderer.on('memory:status', (_e, s) => cb(s)),
  onMemoryChanges: (cb: (changes: unknown) => void) => ipcRenderer.on('memory:changes', (_e, c) => cb(c)),
  onPresenceWindows: (cb: (windows: unknown) => void) => ipcRenderer.on('presence:windows', (_e, w) => cb(w)),
  // Auto-update lifecycle (sovereign install feed).
  onUpdateAvailable: (cb: (info: { version: string }) => void) => ipcRenderer.on('update:available', (_e, i) => cb(i)),
  onUpdateReady: (cb: (info: { version: string }) => void) => ipcRenderer.on('update:ready', (_e, i) => cb(i)),

  // Signals the main process that the renderer has mounted and attached its IPC
  // listeners, so it can (re)send the cached boot state without a race.
  ready: (): void => ipcRenderer.send('renderer:ready'),

  // Microsoft 365 sign-in from the UI.
  signIn: (): Promise<{ authenticated: boolean; name?: string; username?: string; tenantId?: string; bypass?: boolean; error?: string }> =>
    ipcRenderer.invoke('auth:signin'),
  configureM365: (cfg: { clientId?: string; tenantId?: string; username?: string; password?: string }): Promise<{ configured: boolean; disabled: boolean }> =>
    ipcRenderer.invoke('auth:configure', cfg),
  authStatus: (): Promise<{ configured: boolean; disabled: boolean }> => ipcRenderer.invoke('auth:status'),
  getKoreId: (): Promise<{ koreId?: string; present: boolean; required: boolean }> => ipcRenderer.invoke('koreid:get'),
  setKoreId: (id: string): Promise<{ koreId?: string; present: boolean; required: boolean }> => ipcRenderer.invoke('koreid:set', id),

  // LICK-signed SQGA envelopes for the auth/credential/settings events.
  getAuthEnvelopes: (): Promise<unknown[]> => ipcRenderer.invoke('auth:envelopes'),
  verifyEnvelope: (env: unknown): Promise<{ valid: boolean; checks: Record<string, boolean>; reason?: string }> =>
    ipcRenderer.invoke('auth:verify-envelope', env),

  // Settings window: read status, save config, pull secrets from KoreConfigSA.
  getSettings: (): Promise<Record<string, unknown>> => ipcRenderer.invoke('settings:get'),
  saveSettings: (patch: Record<string, unknown>): Promise<Record<string, unknown>> => ipcRenderer.invoke('settings:set', patch),
  pullKoreConfigSA: (): Promise<{ ok: boolean; pulled: string[]; error?: string; status: Record<string, unknown> }> =>
    ipcRenderer.invoke('settings:pull-koreconfigsa'),

  // Open the local korenet_root folder in the OS file explorer.
  openPath: (path: string): Promise<{ ok: boolean; error?: string }> => ipcRenderer.invoke('shell:open-path', path),
  // Open an external https link (e.g. the SharePoint docs site) in the browser.
  openExternal: (url: string): Promise<{ ok: boolean; error?: string }> => ipcRenderer.invoke('shell:open-external', url),
  // Sync korenet_root between the local machine, GitHub, and SharePoint (gated).
  runSync: (
    target: 'github' | 'sharepoint' | 'both',
  ): Promise<{ ok: boolean; cancelled?: boolean; results: Array<{ ok: boolean; target: string; log: string[] }> }> =>
    ipcRenderer.invoke('sync:run', target),
});
