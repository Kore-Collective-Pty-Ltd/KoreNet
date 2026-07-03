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
  pickKorenetRoot: (): Promise<{ ok: boolean; path?: string }> =>
    ipcRenderer.invoke('workspace:pick-korenet-root'),

  onBootState: (cb: (state: unknown) => void) => ipcRenderer.on('boot:state', (_e, s) => cb(s)),
  onBootError: (cb: (msg: string) => void) => ipcRenderer.on('boot:error', (_e, m) => cb(m)),
  onAgentStep: (cb: (payload: unknown) => void) => ipcRenderer.on('agent:step', (_e, p) => cb(p)),
  onMeshEvent: (cb: (evt: unknown) => void) => ipcRenderer.on('mesh:event', (_e, evt) => cb(evt)),
  onServerEvent: (cb: (evt: unknown) => void) => ipcRenderer.on('mesh:server-event', (_e, evt) => cb(evt)),
});
