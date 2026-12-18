export interface RegisteredRolloutRunbook {
  runbookId: string;
  requestedAction: string;
  migrationSha256?: readonly string[];
  maximumHealthTimeoutSeconds?: number;
  parameterProfile?: 'redis-mcp';
}

export const REGISTERED_ROLLOUT_RUNBOOKS: Readonly<Record<string, RegisteredRolloutRunbook>> = {
  'korenet-copilot/mcp-redis': {
    runbookId: 'RB-MCP-REDIS-ROLLOUT-001',
    requestedAction: 'ROLLOUT_MCP_REDIS_IMAGE',
    maximumHealthTimeoutSeconds: 300,
    parameterProfile: 'redis-mcp',
  },
  'default/korenet-korenet-api': {
    runbookId: 'RB-DEFAULT-KORENET-API-ROLLOUT-001',
    requestedAction: 'DEPLOY_DEFAULT_KORENET_API',
  },
  'default/korenet-infrastructure-fastapi': {
    runbookId: 'RB-DEFAULT-KORENET-INFRASTRUCTURE-FASTAPI-ROLLOUT-001',
    requestedAction: 'DEPLOY_DEFAULT_KORENET_INFRASTRUCTURE_FASTAPI',
  },
  'korenet/korenet-akskoreneet-korenet-api': {
    runbookId: 'RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03',
    requestedAction: 'DEPLOY_KORENET_API',
  },
  'default/bank-proxy': {
    runbookId: 'RB-GOLIVE-ROLLOUT-BANK-PROXY',
    requestedAction: 'ROLLOUT_BANK_PROXY_IMAGE',
  },
  'default/finalisation-orchestrator': {
    runbookId: 'RB-GOLIVE-ROLLOUT-FINALISATION-ORCHESTRATOR',
    requestedAction: 'ROLLOUT_FINALISATION_ORCHESTRATOR_IMAGE',
  },
  'default/payment-confirmation-reconciler': {
    runbookId: 'RB-GOLIVE-ROLLOUT-PAYMENT-CONFIRMATION-RECONCILER',
    requestedAction: 'ROLLOUT_PAYMENT_CONFIRMATION_RECONCILER_IMAGE',
  },
  'default/payment-confirmation-ledger-bridge': {
    runbookId: 'RB-GOLIVE-ROLLOUT-PAYMENT-CONFIRMATION-LEDGER-BRIDGE',
    requestedAction: 'ROLLOUT_PAYMENT_CONFIRMATION_LEDGER_BRIDGE_IMAGE',
  },
  'default/koreone-chip': {
    runbookId: 'RB-KOREONE-CHIP-ROLLOUT-001',
    requestedAction: 'DEPLOY_KOREONE_CHIP_SQL_ONLY',
    maximumHealthTimeoutSeconds: 900,
    migrationSha256: [
      'b33fa0cc841e5f453f7187c78e12d2152ba8489a6ad9d291d21aa7fd1f7a5528',
      'e4d2fa5faa47c8c42dcc23929ef74d81acaa71a5bf943a130d1935a5d9f60342',
    ],
  },
};

export function createRedisRolloutTemplate(image: string) {
  if (!/^korenetsacr\.azurecr\.io\/mcp\/redis@sha256:[a-f0-9]{64}$/.test(image)) {
    throw new Error('Redis rollout proposal requires an immutable Redis MCP digest');
  }
  return {
    executable: false,
    parameters: {
      image,
      sourceSha: null,
      verificationReceiptSha256: null,
      expectedCurrentImage: null,
      expectedDeploymentUid: null,
      expectedGeneration: null,
      executionIntentObject: {
        runbookId: 'RB-MCP-REDIS-ROLLOUT-001',
        requestedAction: 'ROLLOUT_MCP_REDIS_IMAGE',
        movesMoney: false,
        setsCustomerVisible: true,
      },
      execute: false,
    },
    note: 'Redis-only template, not executable. Verify the fixed-target dispatcher is live, supply attested source/receipt hashes and the exact current image, deployment UID and generation, then sign the complete parameters and obtain the exact runbook confirmation. No baseline or approval is inferred.',
  };
}
