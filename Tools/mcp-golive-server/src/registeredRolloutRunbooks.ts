export interface RegisteredRolloutRunbook {
  runbookId: string;
  requestedAction: string;
  migrationSha256?: readonly string[];
  maximumHealthTimeoutSeconds?: number;
  parameterProfile?: 'redis-mcp' | 'korenet-api';
}

export const REGISTERED_ROLLOUT_RUNBOOKS: Readonly<Record<string, RegisteredRolloutRunbook>> = {
  'default/korenet-api': {
    runbookId: 'RB-KORENET-API-ROLLOUT-001',
    requestedAction: 'ROLLOUT_KORENET_API',
    parameterProfile: 'korenet-api',
  },
  'korenet/korenet-api': {
    runbookId: 'RB-KORENET-NS-API-ROLLOUT-001',
    requestedAction: 'ROLLOUT_KORENET_NS_API',
    parameterProfile: 'korenet-api',
  },
  'korenet-copilot/mcp-redis': {
    runbookId: 'RB-MCP-REDIS-ROLLOUT-001',
    requestedAction: 'ROLLOUT_MCP_REDIS_IMAGE',
    maximumHealthTimeoutSeconds: 300,
    parameterProfile: 'redis-mcp',
  },
  'korenet-copilot/mcp-golive': {
    runbookId: 'RB-MCP-GOLIVE-ROLLOUT-001',
    requestedAction: 'ROLLOUT_MCP_GOLIVE_IMAGE',
    maximumHealthTimeoutSeconds: 300,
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

export type RolloutProposalInput = {
  service: string;
  image: string;
  namespace?: string;
  healthTimeoutSeconds?: number;
  rollbackImage?: string;
  sourceCommit?: string;
  execute?: boolean;
};

export function buildRegisteredRolloutProposal(input: RolloutProposalInput) {
  const key = `${input.namespace ?? 'default'}/${input.service}`;
  const target = Object.hasOwn(REGISTERED_ROLLOUT_RUNBOOKS, key)
    ? REGISTERED_ROLLOUT_RUNBOOKS[key]
    : undefined;
  if (!target) throw new Error(`No registered fixed-target rollout for ${key}`);
  if (target.parameterProfile === 'redis-mcp') {
    return {
      runbookId: target.runbookId,
      action: 'deployment.rollout',
      executor: 'runbook-executor',
      proposalOnly: true,
      ...createRedisRolloutTemplate(input.image),
    };
  }
  if (target.parameterProfile !== 'korenet-api') {
    throw new Error(`Use the parameter contract for ${target.runbookId}; no generic rollout parameters are supported`);
  }
  const imagePattern = /^korenetsacr\.azurecr\.io\/korenet-api@sha256:[a-f0-9]{64}$/;
  if (!imagePattern.test(input.image) || typeof input.rollbackImage !== 'string' || !imagePattern.test(input.rollbackImage)) {
    throw new Error('API rollout requires exact immutable API image and rollbackImage digests');
  }
  if (input.image === input.rollbackImage) throw new Error('image and rollbackImage must differ');
  if (typeof input.sourceCommit !== 'string' || !/^[a-f0-9]{40}$/.test(input.sourceCommit)) {
    throw new Error('sourceCommit must be a reviewed 40-character lowercase hex commit');
  }
  if (input.healthTimeoutSeconds !== undefined && input.healthTimeoutSeconds !== 600) {
    throw new Error('The registered API dispatcher has a fixed 600-second rollout timeout');
  }
  if (input.execute !== undefined && typeof input.execute !== 'boolean') {
    throw new Error('execute must be boolean');
  }
  return {
    runbookId: target.runbookId,
    action: 'deployment.rollout',
    executor: 'runbook-executor',
    proposalOnly: true,
    parameters: {
      image: input.image,
      rollbackImage: input.rollbackImage,
      sourceCommit: input.sourceCommit,
      rollbackOnFailure: true,
      execute: input.execute ?? false,
      executionIntentObject: {
        runbookId: target.runbookId,
        requestedAction: target.requestedAction,
        verificationOnly: false,
        movesMoney: false,
      },
    },
    confirmationPhrase: `CONFIRM RUNBOOK EXECUTION: ${target.runbookId}`,
    note: 'PROPOSAL ONLY. Verify the dispatcher is registered in the live executor, review image/source provenance and attest the rollback digest from a Ready pod before signing the final parameters. execute=false validates only. Execution requires the exact operator confirmation, RS256 approval, PNR preflight and executor audit gates. The dispatcher verifies rollout health and rolls back on failure.',
  };
}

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
