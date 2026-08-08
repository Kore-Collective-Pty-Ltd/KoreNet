export const UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID = 'RB-UNIVERSAL-SOVEREIGN-CASCADE-001';

const VECTOR_ZULU_PROPOSAL_RUNBOOK_ID = 'RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1';
const BLOCKED_RAIL_ADAPTERS = new Set(['RB-TRUELAYER-PAYMENT-INITIATE-001']);

export type UniversalCascadeStage = {
  order: number;
  runbookId: string;
  name: string;
  tier: 0 | 1 | 2;
  requiresOwnApproval: boolean;
  stageType: 'BOOTSTRAP' | 'CONTROL' | 'VAULT' | 'RAIL' | 'VERIFY' | 'MASTER' | 'LIVE';
};

const FIXED_PREFIX_STAGES: UniversalCascadeStage[] = [
  {
    order: 1,
    runbookId: 'RB-PHASE0-EXECUTOR-BRINGUP-001',
    name: 'Executor bootstrap rollout',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'BOOTSTRAP',
  },
  {
    order: 2,
    runbookId: 'RB-BRYAN-FINAL-LAUNCH-COMPLETE-001',
    name: 'Bryan complete launch control register',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'CONTROL',
  },
  {
    order: 3,
    runbookId: 'RB-LIFE-KORENET-KORENATIONS-LAUNCH-001',
    name: 'LIFE KoreNet KoreNations control register',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'CONTROL',
  },
  {
    order: 4,
    runbookId: 'RB-ARKS-MICROSOFT-LEDGER-ADDENDUM-001',
    name: 'ARKS Microsoft Ledger control register',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'CONTROL',
  },
  {
    order: 5,
    runbookId: 'RB-GLOBAL-VAULT-PAIR-MIRROR-001',
    name: 'Global vault pair and mirror only',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'VAULT',
  },
  {
    order: 6,
    runbookId: VECTOR_ZULU_PROPOSAL_RUNBOOK_ID,
    name: 'Vector Zulu proposal and instruction validation',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'RAIL',
  },
];

const FIXED_SUFFIX_STAGES: Omit<UniversalCascadeStage, 'order'>[] = [
  {
    runbookId: 'RB-GODMODE-ORCH-DRYVERIFY-001',
    name: 'Godmode autonomous orchestrator dry verification',
    tier: 0,
    requiresOwnApproval: true,
    stageType: 'VERIFY',
  },
  {
    runbookId: 'RB-GODMODE-ORCH-PRODVERIFY-002',
    name: 'Godmode autonomous orchestrator production verification',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'VERIFY',
  },
  {
    runbookId: 'RB-MASTER-SOVEREIGN-FULL-STACK-V1',
    name: 'Master sovereign full-stack shadow run',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'MASTER',
  },
  {
    runbookId: 'RB-MASTER-SOVEREIGN-FULL-STACK-V1-ARMABLE',
    name: 'Master sovereign armable readiness',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'MASTER',
  },
  {
    runbookId: 'RB-MASTER-SOVEREIGN-ARMED-V1',
    name: 'Master sovereign arming',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'MASTER',
  },
  {
    runbookId: 'RB-UNIFIED-ORCH-LIVE-ENABLE-001',
    name: 'Unified orchestrator live enablement',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'LIVE',
  },
];

export type CascadeStageReceipt = {
  runbookId: string;
  correlationId: string;
  status: 'COMPLETED';
  receiptSha256: string;
  completedAt: string;
};

export type UniversalSovereignCascadeResult = {
  status: 'COMPLETED';
  cascadeStatus: 'BLOCKED' | 'READY_FOR_NEXT_STAGE' | 'CASCADE_COMPLETE';
  runbookId: typeof UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID;
  correlationId: string;
  evaluatedAt: string;
  childExecutionPerformed: false;
  stages: UniversalCascadeStage[];
  completedStageCount: number;
  nextStage: UniversalCascadeStage | null;
  blockers: string[];
};

type EvaluateOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
};

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

function requiredString(value: unknown, name: string): string {
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw new Error(`Missing required parameter: ${name}`);
  }
  return value.trim();
}

function buildStages(vectorZuluRailAdapterRunbookId: string): UniversalCascadeStage[] {
  const railAdapterStage: UniversalCascadeStage = {
    order: 7,
    runbookId: vectorZuluRailAdapterRunbookId,
    name: 'Vector Zulu rail-specific execution adapter',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'RAIL',
  };
  return [
    ...FIXED_PREFIX_STAGES,
    railAdapterStage,
    ...FIXED_SUFFIX_STAGES.map((stage, index) => ({ ...stage, order: index + 8 })),
  ];
}

function validateReceipt(value: unknown, index: number): CascadeStageReceipt {
  const receipt = requiredObject(value, `stageReceipts[${index}]`);
  const correlationId = requiredString(receipt['correlationId'], `stageReceipts[${index}].correlationId`);
  if (!/^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(correlationId)) {
    throw new Error(`stageReceipts[${index}].correlationId must be a UUID`);
  }
  const receiptSha256 = requiredString(
    receipt['receiptSha256'],
    `stageReceipts[${index}].receiptSha256`
  );
  if (!/^[a-f0-9]{64}$/.test(receiptSha256)) {
    throw new Error(`stageReceipts[${index}].receiptSha256 must be a lowercase SHA-256 digest`);
  }
  const completedAt = requiredString(receipt['completedAt'], `stageReceipts[${index}].completedAt`);
  if (Number.isNaN(Date.parse(completedAt))) {
    throw new Error(`stageReceipts[${index}].completedAt must be an ISO-8601 timestamp`);
  }
  if (receipt['status'] !== 'COMPLETED') {
    throw new Error(`stageReceipts[${index}].status must be COMPLETED`);
  }
  return {
    runbookId: requiredString(receipt['runbookId'], `stageReceipts[${index}].runbookId`),
    correlationId,
    status: 'COMPLETED',
    receiptSha256,
    completedAt,
  };
}

export function evaluateUniversalSovereignCascade(
  options: EvaluateOptions
): UniversalSovereignCascadeResult {
  const { parameters, correlationId } = options;
  const intent = requiredObject(parameters['executionIntentObject'], 'executionIntentObject');
  if (intent['runbookId'] !== UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID) {
    throw new Error(`executionIntentObject.runbookId must be ${UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID}`);
  }
  if (intent['requestedAction'] !== 'EVALUATE_RECEIPT_GATED_UNIVERSAL_CASCADE') {
    throw new Error(
      'executionIntentObject.requestedAction must be EVALUATE_RECEIPT_GATED_UNIVERSAL_CASCADE'
    );
  }

  const railAdapterRunbookId = requiredString(
    parameters['vectorZuluRailAdapterRunbookId'],
    'vectorZuluRailAdapterRunbookId'
  );
  if (railAdapterRunbookId === VECTOR_ZULU_PROPOSAL_RUNBOOK_ID) {
    throw new Error('Vector Zulu rail adapter must be a separate runbook');
  }

  const stages = buildStages(railAdapterRunbookId);
  const rawReceipts = parameters['stageReceipts'];
  if (!Array.isArray(rawReceipts)) {
    throw new Error('stageReceipts must be an array');
  }
  const receipts = rawReceipts.map(validateReceipt);
  const blockers: string[] = [];

  if (BLOCKED_RAIL_ADAPTERS.has(railAdapterRunbookId)) {
    blockers.push(
      `${railAdapterRunbookId} is not executable: provider payment scope and signing key ID are not ready.`
    );
  }

  const seen = new Set<string>();
  let completedStageCount = 0;
  for (let index = 0; index < receipts.length; index += 1) {
    const receipt = receipts[index];
    if (seen.has(receipt.runbookId)) {
      throw new Error(`Duplicate cascade receipt for ${receipt.runbookId}`);
    }
    seen.add(receipt.runbookId);
    const expectedStage = stages[index];
    if (!expectedStage) {
      throw new Error('stageReceipts contains more receipts than cascade stages');
    }
    if (receipt.runbookId !== expectedStage.runbookId) {
      throw new Error(
        `Out-of-order cascade receipt at index ${index}: expected ${expectedStage.runbookId}, received ${receipt.runbookId}`
      );
    }
    completedStageCount += 1;
  }

  const nextStage = stages[completedStageCount] ?? null;
  if (nextStage?.runbookId === 'RB-GLOBAL-VAULT-PAIR-MIRROR-001') {
    blockers.push('Vault pair/mirror adapters must be credentialed, mTLS-bound, and persisted-state verified.');
  }

  return {
    status: 'COMPLETED',
    cascadeStatus: blockers.length > 0
      ? 'BLOCKED'
      : nextStage === null
        ? 'CASCADE_COMPLETE'
        : 'READY_FOR_NEXT_STAGE',
    runbookId: UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID,
    correlationId,
    evaluatedAt: new Date().toISOString(),
    childExecutionPerformed: false,
    stages,
    completedStageCount,
    nextStage,
    blockers,
  };
}