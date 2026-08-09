import {
  type CascadeCompletionReceipt,
  type CascadeReceiptVerifier,
  loadCascadeReceiptVerifierFromEnv,
  parseCascadeCompletionReceipt,
  verifyCascadeCompletionReceipt,
} from './cascadeCompletionReceipt';
import { VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID } from './vectorZuluStandardBankH2HRunbook';

export const UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID = 'RB-UNIVERSAL-SOVEREIGN-CASCADE-001';

const VECTOR_ZULU_PROPOSAL_RUNBOOK_ID = 'RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1';
const STANDARD_BANK_ACK_VERIFICATION_RUNBOOK_ID =
  'RB-VECTOR-ZULU-STANDARD-BANK-H2H-BANK-ACK-VERIFY-001';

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
    runbookId: STANDARD_BANK_ACK_VERIFICATION_RUNBOOK_ID,
    name: 'Independent Standard Bank H2H submission acknowledgment verification',
    tier: 2,
    requiresOwnApproval: true,
    stageType: 'RAIL',
  },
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

export type CascadeStageReceipt = CascadeCompletionReceipt;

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
  receiptVerifier?: CascadeReceiptVerifier;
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

function buildStages(): UniversalCascadeStage[] {
  const railAdapterStage: UniversalCascadeStage = {
    order: 7,
    runbookId: VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID,
    name: 'Vector Zulu Standard Bank H2H pain.001 instruction validation',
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

async function validateReceipt(
  value: unknown,
  index: number,
  verifier: CascadeReceiptVerifier
): Promise<CascadeStageReceipt> {
  let receipt: CascadeCompletionReceipt;
  try {
    receipt = parseCascadeCompletionReceipt(value);
  } catch {
    throw new Error(`stageReceipts[${index}] is invalid`);
  }
  if (!await verifyCascadeCompletionReceipt(receipt, verifier)) {
    throw new Error(`stageReceipts[${index}] signature is invalid`);
  }
  return receipt;
}

export async function evaluateUniversalSovereignCascade(
  options: EvaluateOptions
): Promise<UniversalSovereignCascadeResult> {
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

  const requestedRailAdapter = parameters['vectorZuluRailAdapterRunbookId'];
  if (
    requestedRailAdapter !== undefined &&
    requestedRailAdapter !== VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID
  ) {
    throw new Error(
      `vectorZuluRailAdapterRunbookId is fixed to ${VECTOR_ZULU_STANDARD_BANK_H2H_RUNBOOK_ID}`
    );
  }

  const stages = buildStages();
  const rawReceipts = parameters['stageReceipts'];
  if (!Array.isArray(rawReceipts)) {
    throw new Error('stageReceipts must be an array');
  }
  const receiptVerifier = rawReceipts.length === 0
    ? undefined
    : options.receiptVerifier ?? loadCascadeReceiptVerifierFromEnv();
  const receipts = receiptVerifier
    ? await Promise.all(
      rawReceipts.map((receipt, index) => validateReceipt(receipt, index, receiptVerifier))
    )
    : [];
  const blockers: string[] = [];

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
    if (expectedStage.runbookId === STANDARD_BANK_ACK_VERIFICATION_RUNBOOK_ID) {
      throw new Error(
        `${STANDARD_BANK_ACK_VERIFICATION_RUNBOOK_ID} is not registered; no bank-acknowledgment receipt can be accepted`
      );
    }
    completedStageCount += 1;
  }

  const nextStage = stages[completedStageCount] ?? null;
  if (nextStage?.runbookId === 'RB-GLOBAL-VAULT-PAIR-MIRROR-001') {
    blockers.push('Vault pair/mirror adapters must be credentialed, mTLS-bound, and persisted-state verified.');
  }
  if (nextStage?.runbookId === STANDARD_BANK_ACK_VERIFICATION_RUNBOOK_ID) {
    blockers.push(
      'A trusted Standard Bank acknowledgment verifier is not registered; validation does not evidence bank transmission and Godmode remains blocked.'
    );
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