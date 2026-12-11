/**
 * KoreNet MCP server registry.
 *
 * Maps the KoreNet MCP servers (under <repoRoot>/Tools) that Benjii orchestrates.
 * Each server is spawned as a child process over the MCP stdio transport.
 *
 * Security posture:
 *  - No secrets are embedded here. Servers read their own credentials from the
 *    environment (Key Vault / Workload Identity injected). We only pass through
 *    a curated allow-list of env vars via `envPassthrough`.
 *  - `readOnly` servers are surfaced to the Devin skillset as safe-by-default;
 *    write/gated servers require explicit operator confirmation in the UI.
 */
export interface McpServerSpec {
  id: string;
  label: string;
  /** Path (relative to repoRoot) to the built server entry (node dist/index.js). */
  entry: string;
  /** Node args (defaults to [entry]). */
  args?: string[];
  /** Whether this server only exposes read/observability tools. */
  readOnly: boolean;
  /** Tools that mutate state — require operator confirmation before invocation. */
  gatedTools?: string[];
  /** Short description for the tool palette. */
  description: string;
}

/** Env vars we are willing to forward to spawned MCP servers (never secrets by value). */
export const ENV_PASSTHROUGH = [
  'PATH',
  'SystemRoot',
  'APPDATA',
  'AZURE_CLIENT_ID',
  'AZURE_TENANT_ID',
  'AZURE_FEDERATED_TOKEN_FILE',
  'AZURE_AUTHORITY_HOST',
  'KORENET_MCP_MODE',
  // Non-secret endpoints (may be overridden by the user's environment):
  'KORENET_API_BASE_URL',
  'SERVICE_BUS_NAMESPACE_FQDN',
  'GRAPH_NOTIFICATION_URL',
  'OPS_MAILBOX_UPN',
  'TEAMS_TEAM_ID',
  'TEAMS_CHANNEL_ID',
  'GITHUB_OWNER',
  'GITHUB_REPO',
  'GITHUB_APP_ID',
  'GITHUB_APP_INSTALLATION_ID',
  'KOREORACLE_BASE_URL',
  'KORE_ORACLE_ENDPOINT',
  'PNR_PREFLIGHT_URL',
  // sql-mcp (Azure SQL) non-secret target — AAD/Workload Identity auth, no password:
  'SQL_SERVER',
  'SQL_DATABASE',
  'SQL_AAD_SCOPE',
  // Secrets (forwarded only if the user has them set in their environment):
  'SERVICEBUS_CONNECTION_STRING',
  'KORENET_SQL_CONNECTION_STRING',
  // Legacy: still referenced by runbook-executor managed-DB runbooks until they are
  // ported to Azure SQL (epic #7978). Remove once nothing reads it.
  'KORENET_PG_CONNECTION_STRING',
  'GRAPH_CLIENT_STATE_SECRET',
  'GITHUB_WEBHOOK_SECRET',
  'GITHUB_TOKEN',
  'GITHUB_APP_PRIVATE_KEY',
  'KORE_LICK_HMAC_KEY',
  'BENJII_MTLS_CERT_FILE',
  'BENJII_MTLS_KEY_FILE',
  'BENJII_MTLS_CA_FILE',
  'KORENET_BEARER_TOKEN',
  'SENTINEL_BEARER',
  // Shared-memory / presence (window to the LIVE primary Benjii Prime) + mesh cache:
  'BENJII_MEMORY_URL',
  'BENJII_MEMORY_NAMESPACE',
  'VECTORMESH_URL',
  'VECTORMESH_PATH',
  'REDIS_URL',
  'REDIS_CONNECTION_STRING',
];

export const KORENET_MCP_SERVERS: McpServerSpec[] = [
  {
    id: 'korenet',
    label: 'KoreNet Observability',
    entry: 'Tools/mcp-korenet-server/dist/index.js',
    readOnly: true,
    description: 'Settlement totals, pending queue, reconciliation, exceptions, SLA status.',
  },
  {
    id: 'settlement',
    label: 'Settlement',
    entry: 'Tools/mcp-settlement-server/dist/index.js',
    readOnly: true,
    description: 'Settlement service metrics, pending-for-post, released-to-beneficiary, runbook proposals.',
  },
  {
    id: 'atomic-settlement',
    label: 'Atomic Settlement',
    entry: 'Tools/mcp-atomic-settlement-server/dist/index.js',
    readOnly: true,
    description: 'Active swaps, atomic module health, cross-integration status, document status.',
  },
  {
    id: 'ull',
    label: 'Universal Ledger (ULL)',
    entry: 'Tools/mcp-ull-server/dist/index.js',
    readOnly: true,
    description: 'Liquidity snapshot, validator network, system status, compliance validation.',
  },
  {
    id: 'koreoracle',
    label: 'KoreOracle',
    entry: 'Tools/mcp-koreoracle-server/dist/index.js',
    readOnly: true,
    description: 'LICK-anchored price feeds, FX cross-rates, market data, blockchain, provenance.',
  },
  {
    id: 'golive',
    label: 'Go-Live / Deployment Orchestration',
    entry: 'Tools/mcp-golive-server/dist/index.js',
    readOnly: false,
    gatedTools: ['golive.proposeRolloutRunbook'],
    description:
      'Go-live readiness, deployment/rollout status, and a gated health-gated rollout PROPOSAL (propose-only; execution runs via runbook-executor after human confirmation).',
  },
  {
    id: 'payments',
    label: 'Payments',
    entry: 'Tools/mcp-payments-server/dist/index.js',
    readOnly: false,
    gatedTools: ['*'],
    description: 'Payment operations (gated — operator confirmation required).',
  },
  {
    id: 'control-plane',
    label: 'Control Plane',
    entry: 'Tools/mcp-control-plane-server/dist/index.js',
    readOnly: false,
    gatedTools: ['*'],
    description: 'Control-plane operations (gated).',
  },
  {
    id: 'escrow',
    label: 'Escrow Smart Contracts',
    entry: 'Tools/mcp-escrow-smart-contracts-server/dist/index.js',
    readOnly: false,
    gatedTools: ['*'],
    description: 'Escrow smart-contract operations (gated).',
  },
  {
    id: 'eventbus',
    label: 'EventBus (Service Bus)',
    entry: 'Tools/mcp-eventbus-server/dist/index.js',
    readOnly: false,
    gatedTools: ['eventbus_publish', 'eventbus_complete', 'eventbus_abandon', 'eventbus_deadletter'],
    description: 'Peek/receive/complete/abandon/deadletter + publish (publish/ack gated).',
  },
  {
    id: 'graph',
    label: 'Microsoft Graph / Teams',
    entry: 'Tools/mcp-graph-server/dist/index.js',
    readOnly: false,
    gatedTools: ['msgraph_postTeamsMessage', 'msgraph_subscribeToChannel', 'msgraph_subscribeToOpsMailbox', 'msgraph_deleteSubscription'],
    description: 'Two-way mesh: post Teams messages, manage Graph subscriptions.',
  },
  {
    id: 'github',
    label: 'GitHub',
    entry: 'Tools/mcp-github-server/dist/index.js',
    readOnly: false,
    gatedTools: ['github_commentOnIssue'],
    description: 'Repo/PR/issue/workflow reads; issue comments gated.',
  },
  {
    id: 'runbook-executor',
    label: 'Runbook Executor',
    entry: 'Tools/runbook-executor/dist/index.js',
    readOnly: false,
    gatedTools: ['*'],
    description: 'Gated state-changing runbooks — requires CONFIRM RUNBOOK EXECUTION phrase + PNR preflight.',
  },
  {
    id: 'sql',
    label: 'Azure SQL — sql-mcp (read-only)',
    entry: 'Tools/mcp-sql-server/dist/index.js',
    readOnly: true,
    description: 'Read-only parameterized SELECT + schema discovery against KoreNetProd (query/listSchemas/listTables/describeTable). Replaces retired mcp-postgres.',
  },
  {
    id: 'fabric-proxy',
    label: 'Fabric Proxy (write path)',
    entry: 'Tools/mcp-fabric-proxy-server/dist/index.js',
    readOnly: false,
    gatedTools: ['fabric.execute', 'fabric.sqlExecute', 'fabric.confirmRoute'],
    description: 'Microsoft Fabric write-back proxy — all mesh mutations routed here, gated.',
  },
  {
    id: 'foundry-toolkit',
    label: 'Foundry Toolkit',
    entry: 'Tools/mcp-foundry-toolkit-server/dist/index.js',
    readOnly: false,
    gatedTools: ['foundry.invoke'],
    description: 'Azure AI Foundry model invocation + eval status (unthrottled model access; gates intact).',
  },
  {
    id: 'redis',
    label: 'Redis Cache',
    entry: 'Tools/mcp-redis-server/dist/index.js',
    readOnly: false,
    description: 'Low-latency cache tier fronting the durable mesh persistence (VectorMesh/Azure SQL/Cosmos).',
  },
  {
    id: 'devin',
    label: 'Devin Automation',
    entry: 'Tools/mcp-devin-server/dist/index.js',
    readOnly: false,
    gatedTools: ['devin.createSession', 'devin.postMessage'],
    description: 'Autonomous engineering sessions — spawn/drive gated; getSession read-only.',
  },
];

export function getServer(id: string): McpServerSpec | undefined {
  return KORENET_MCP_SERVERS.find((s) => s.id === id);
}
