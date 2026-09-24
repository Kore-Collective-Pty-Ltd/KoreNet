export interface BootServer {
  id: string;
  label: string;
  status: 'connected' | 'error' | 'disconnected';
  error?: string;
  readOnly: boolean;
  toolCount: number;
}

export interface BootWorkspace {
  id: string;
  label: string;
  path: string;
  writable: boolean;
  exists: boolean;
  collaborators?: string[];
}

export interface BootState {
  persona: {
    name: string;
    description: string;
    model: string;
    sovereigntyTier: string;
    sourcePath: string;
    toolCount: number;
    subAgents: Array<{
      name: string;
      role: string;
      toolsets: string[];
      gatedCommit: boolean;
      kind: 'worker' | 'specialist';
      devinCapable: boolean;
      capabilities: string[];
    }>;
  };
  workspaces: BootWorkspace[];
  servers: BootServer[];
  tools: Array<{ serverId: string; name: string; gated: boolean; description: string }>;
  llm: { provider: string; model: string; configured: boolean };
  desks: Array<{ name: string; focus: string; toolsets: string[]; readOnly: boolean }>;
  identity: { authenticated: boolean; name?: string; username?: string; tenantId?: string; bypass?: boolean; error?: string };
  koreId: { koreId?: string; present: boolean; required: boolean };
  lick: { available: boolean; source?: string };
  credentials: {
    provisioned: boolean;
    disabled: boolean;
    jwt: boolean;
    lick: boolean;
    mtls: boolean;
    expiresAt?: string;
    source?: string;
    error?: string;
  };
  docs: { sharepointUrl: string };
  memory: {
    connected: boolean;
    disabled: boolean;
    shared: boolean;
    linkedToRealBenjii: boolean;
    endpoint: string;
    namespace: string;
    environment: string;
    machine: string;
    error?: string;
  };
  environments: Array<{ upn?: string; machine?: string; environment?: string; agent?: string; lastSeen?: string }>;
}

export interface SqgaEnvelope {
  schemaVersion: string;
  plane: 'SQGA';
  fabric: string;
  eventType: string;
  correlationId: string;
  actor: string;
  ts: string;
  payload: unknown;
  payloadSha256: string;
  signed: boolean;
  lick: { signature: string; timestamp: string; nonce: string; keySource: string; algorithm: string } | null;
  reason?: string;
}

export interface SettingsStatus {
  m365?: { clientId?: string; tenantId?: string; username?: string; hasPassword?: boolean };
  github: { org?: string; user?: string; apiUrl?: string; hasToken: boolean };
  devops: { org?: string; project?: string; apiUrl?: string; hasToken: boolean };
  sharepoint: { url?: string };
  azure: { tenantId?: string; subscriptionId?: string; clientId?: string; hasSecret: boolean };
  koreconfigsa: { account?: string; container?: string; blob?: string; lastPull?: string; lastError?: string };
}

export interface SettingsPatch {
  m365?: { clientId?: string; tenantId?: string; username?: string; password?: string };
  github?: { org?: string; user?: string; apiUrl?: string; token?: string };
  devops?: { org?: string; project?: string; apiUrl?: string; token?: string };
  sharepoint?: { url?: string };
  azure?: { tenantId?: string; subscriptionId?: string; clientId?: string; clientSecret?: string };
  koreconfigsa?: { account?: string; container?: string; blob?: string };
}

export interface AgentStep {
  type: 'thought' | 'tool-call' | 'tool-result' | 'answer' | 'error';
  content: string;
  tool?: string;
  ok?: boolean;
}

export interface MeshEvent {
  ts: string;
  topic: string;
  severity?: string;
  correlationId?: string;
  summary: string;
}

declare global {
  interface Window {
    benjii: {
      run: (message: string) => Promise<{ correlationId: string; answer: string }>;
      reset: () => Promise<{ ok: boolean }>;
      tts: (text: string, voice?: string) => Promise<{ ok: boolean; audioBase64?: string; mimeType?: string; error?: string }>;
      stt: (audioBase64: string, mimeType: string) => Promise<{ ok: boolean; text?: string; error?: string }>;
      pickKorenetRoot: () => Promise<{ ok: boolean; path?: string }>;
      meshCall: (
        serverId: string,
        tool: string,
        args?: Record<string, unknown>,
      ) => Promise<{ ok: boolean; data?: unknown; isError?: boolean; error?: string }>;
      meshServers: () => Promise<
        Array<{
          id: string;
          label: string;
          status: string;
          error?: string;
          readOnly: boolean;
          toolCount: number;
          tools: Array<{ name: string; gated: boolean }>;
        }>
      >;
      onBootState: (cb: (state: BootState) => void) => void;
      onBootError: (cb: (msg: string) => void) => void;
      onAgentStep: (cb: (payload: { correlationId: string; step: AgentStep }) => void) => void;
      onMeshEvent: (cb: (evt: MeshEvent) => void) => void;
      onServerEvent: (cb: (evt: { type: string; serverId: string; detail?: string }) => void) => void;
      onMemoryStatus: (cb: (status: BootState['memory']) => void) => void;
      onMemoryChanges: (
        cb: (
          changes: Array<{
            key: string;
            value?: unknown;
            op?: string;
            author?: string;
            machine?: string;
            environment?: string;
            tags?: string[];
            updatedAt?: string;
          }>,
        ) => void,
      ) => void;
      onPresenceWindows: (cb: (windows: BootState['environments']) => void) => void;
      ready: () => void;
      signIn: () => Promise<{ authenticated: boolean; name?: string; username?: string; tenantId?: string; bypass?: boolean; error?: string }>;
      configureM365: (cfg: { clientId?: string; tenantId?: string; username?: string; password?: string }) => Promise<{ configured: boolean; disabled: boolean }>;
      authStatus: () => Promise<{ configured: boolean; disabled: boolean }>;
      getKoreId: () => Promise<{ koreId?: string; present: boolean; required: boolean }>;
      setKoreId: (id: string) => Promise<{ koreId?: string; present: boolean; required: boolean }>;
      getAuthEnvelopes: () => Promise<SqgaEnvelope[]>;
      verifyEnvelope: (env: SqgaEnvelope) => Promise<{ valid: boolean; checks: Record<string, boolean>; reason?: string }>;
      getSettings: () => Promise<SettingsStatus>;
      saveSettings: (patch: SettingsPatch) => Promise<SettingsStatus>;
      pullKoreConfigSA: () => Promise<{ ok: boolean; pulled: string[]; error?: string; status: SettingsStatus }>;
      openPath: (path: string) => Promise<{ ok: boolean; error?: string }>;
      openExternal: (url: string) => Promise<{ ok: boolean; error?: string }>;
      runSync: (
        target: 'github' | 'sharepoint' | 'both',
      ) => Promise<{ ok: boolean; cancelled?: boolean; results: Array<{ ok: boolean; target: string; log: string[] }> }>;
    };
  }
}
