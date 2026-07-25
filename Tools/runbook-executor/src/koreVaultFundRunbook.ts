// KoreID Vault Funding — VERIFICATION-ONLY handler (RB-KRN-VAULT-FUND-001).
// ---------------------------------------------------------------------------
// MACHINE LAW / fail-closed. This handler performs verification only: it
// validates the shape and per-allocation readiness of the funding plan and
// returns VERIFIED_PENDING_TREASURY_ADAPTER. It CANNOT and DOES NOT call any
// payment, settlement, ledger, treasury, or vault-mutation API; it mints no
// KoreID; it creates no vault; it moves no funds. Actual funding is a separate
// Tier-2 operator/adapter action gated by confirmation phrase + PNR preflight +
// signed approval envelope. Mirrors vectorZuluProposalRunbook.ts.

import { createHash } from 'node:crypto';

export const KRN_VAULT_FUND_RUNBOOK_ID = 'RB-KRN-VAULT-FUND-001';

const ALLOCATION_CLASSES = new Set([
  'sovereign_reserve',
  'insurance_wrap_subledger',
  'operational',
]);

export type VaultFundAllocationVerdict = {
  target: string;
  koreId: string;
  class: string;
  currency: string | null;
  ready: boolean;
  blockingReasons: string[];
};

// PROPOSE-ONLY. Built only when every allocation is ready. It is an INERT,
// UNSIGNED description of what a separate, human-owned treasury executor WOULD
// do. Emitting it moves no funds and calls no money API; the agent holds no
// signing keys. The external executor + sovereign signer must sign it before
// any movement (see executorContract). Mirrors the vectorZulu -> rail-adapter
// hand-off (VERIFIED_PENDING_RAIL_ADAPTER).
export type VaultFundingInstruction = {
  status: 'PROPOSED_PENDING_EXTERNAL_EXECUTOR';
  executorContract: 'config/runbooks/treasury-funding-executor.contract.yaml';
  signed: false;
  signingRequirement: string;
  instructionHash: string;
  perAllocation: Array<{
    target: string;
    koreId: string;
    class: string;
    currency: string | null;
    amount: string | null;
  }>;
};

export type KoreVaultFundRunbookResult = {
  status: 'COMPLETED';
  message: string;
  runbookId: typeof KRN_VAULT_FUND_RUNBOOK_ID;
  correlationId: string;
  executedAt: string;
  verificationOnly: true;
  movementExecuted: false;
  fundsMoved: false;
  vaultsCreated: false;
  koreIdsMinted: false;
  executionStatus: 'VERIFIED_PENDING_TREASURY_ADAPTER';
  overallReady: boolean;
  allocations: VaultFundAllocationVerdict[];
  fundingInstruction?: VaultFundingInstruction;
};

type ExecuteOptions = {
  parameters: Record<string, unknown>;
  correlationId: string;
};

function requiredObject(value: unknown, name: string): Record<string, unknown> {
  if (typeof value !== 'object' || value === null || Array.isArray(value)) {
    throw new Error(`Missing required parameter object: ${name}`);
  }
  return value as Record<string, unknown>;
}

function requiredArray(value: unknown, name: string): unknown[] {
  if (!Array.isArray(value) || value.length === 0) {
    throw new Error(`Missing required non-empty array: ${name}`);
  }
  return value;
}

function requiredString(value: unknown, name: string): string {
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw new Error(`Missing required parameter: ${name}`);
  }
  return value.trim();
}

// Amount must be a positive decimal string and is NEVER rounded automatically.
// A funding amount is legitimately absent (PENDING_OPERATOR_INPUT) until the
// operator supplies it at actual funding time — which this handler never does.
function amountReadiness(value: unknown): string | null {
  if (value === undefined || value === null || value === 'PENDING_OPERATOR_INPUT') {
    return 'amount is PENDING_OPERATOR_INPUT (operator-supplied at funding time)';
  }
  if (typeof value !== 'string') {
    return 'amount must be a positive decimal string';
  }
  const numeric = Number(value);
  if (!/^(?:0|[1-9]\d*)(?:\.\d+)?$/.test(value) || !Number.isFinite(numeric) || numeric <= 0) {
    return 'amount must be a positive decimal string and is never rounded automatically';
  }
  return null;
}

export function executeKoreVaultFundVerification(
  options: ExecuteOptions
): KoreVaultFundRunbookResult {
  const { parameters, correlationId } = options;

  const executionIntent = requiredObject(
    parameters['executionIntentObject'],
    'executionIntentObject'
  );
  if (executionIntent['runbookId'] !== KRN_VAULT_FUND_RUNBOOK_ID) {
    throw new Error('executionIntentObject.runbookId mismatch');
  }
  if (executionIntent['requestedAction'] !== 'VERIFY_VAULT_FUNDING_PLAN') {
    throw new Error('executionIntentObject.requestedAction must be VERIFY_VAULT_FUNDING_PLAN');
  }
  if (executionIntent['verificationOnly'] !== true) {
    throw new Error('executionIntentObject.verificationOnly must be true');
  }

  const rawAllocations = requiredArray(parameters['allocations'], 'allocations');
  const allocations: VaultFundAllocationVerdict[] = rawAllocations.map((raw, i) => {
    const alloc = requiredObject(raw, `allocations[${i}]`);
    const target = requiredString(alloc['target'], `allocations[${i}].target`);
    const koreId = requiredString(alloc['koreId'], `allocations[${i}].koreId`);
    const klass = requiredString(alloc['class'], `allocations[${i}].class`);
    if (!ALLOCATION_CLASSES.has(klass)) {
      throw new Error(`allocations[${i}].class must be one of ${[...ALLOCATION_CLASSES].join(', ')}`);
    }
    const currency =
      typeof alloc['currency'] === 'string' && (alloc['currency'] as string).trim().length > 0
        ? (alloc['currency'] as string).trim().toUpperCase()
        : null;

    const reasons: string[] = [];

    // KoreID must be minted via the compulsory-KoreID gate (this handler never mints).
    if (alloc['koreIdMinted'] !== true) {
      reasons.push('KoreID not yet minted (compulsory-KoreID gate)');
    }

    // Source-of-funds evidence must be present and KoreID-anchored.
    if (typeof alloc['sourceOfFundsEvidenceRef'] !== 'string' ||
        (alloc['sourceOfFundsEvidenceRef'] as string).trim().length === 0) {
      reasons.push('source-of-funds evidence missing (must be evidenced + KoreID-anchored)');
    }

    // Operator amount readiness (absent is a valid not-ready state, not an error).
    const amountReason = amountReadiness(alloc['amount']);
    if (amountReason) {
      reasons.push(amountReason);
    } else if (currency === null || !/^[A-Z]{3}$/.test(currency)) {
      // Once an amount is supplied it must carry a valid ISO 4217 currency.
      reasons.push('currency must be an ISO 4217 alpha-3 code when an amount is supplied');
    }

    // Round-trip guard: the source of funds must not be the funding target.
    const sourceVaultId =
      typeof alloc['sourceVaultId'] === 'string' ? (alloc['sourceVaultId'] as string).trim() : '';
    if (sourceVaultId && sourceVaultId === target) {
      reasons.push('round-trip rejected: sourceVaultId equals funding target');
    }

    // Lloyd's insurance-wrap sub-ledger is blocked until Syndicate 4472 is
    // independently confirmed (checklist LLOYDS-SYNDICATE-4472-CONFIRMATION-001).
    if (klass === 'insurance_wrap_subledger' && alloc['lloydsPreconditionsSatisfied'] !== true) {
      reasons.push('Lloyd\'s sub-ledger blocked until Syndicate 4472 confirmation checklist is all CONFIRMED');
    }

    return {
      target,
      koreId,
      class: klass,
      currency,
      ready: reasons.length === 0,
      blockingReasons: reasons,
    };
  });

  // Cross-allocation integrity: no duplicate koreId / target (prevents double-fund).
  const koreIdCounts = new Map<string, number>();
  const targetCounts = new Map<string, number>();
  for (const a of allocations) {
    koreIdCounts.set(a.koreId, (koreIdCounts.get(a.koreId) ?? 0) + 1);
    targetCounts.set(a.target, (targetCounts.get(a.target) ?? 0) + 1);
  }
  for (const a of allocations) {
    if ((koreIdCounts.get(a.koreId) ?? 0) > 1) {
      a.blockingReasons.push('duplicate koreId across allocations');
      a.ready = false;
    }
    if ((targetCounts.get(a.target) ?? 0) > 1) {
      a.blockingReasons.push('duplicate target across allocations');
      a.ready = false;
    }
  }

  const overallReady = allocations.every((a) => a.ready);

  // PROPOSE-ONLY: build an inert, unsigned funding instruction ONLY when every
  // allocation is ready. This describes what a separate human-owned treasury
  // executor WOULD do; it moves no funds and calls no money API here.
  let fundingInstruction: VaultFundingInstruction | undefined;
  if (overallReady) {
    const perAllocation = allocations.map((a, i) => {
      const raw = rawAllocations[i] as Record<string, unknown>;
      const amt =
        typeof raw['amount'] === 'string' && raw['amount'] !== 'PENDING_OPERATOR_INPUT'
          ? (raw['amount'] as string)
          : null;
      return { target: a.target, koreId: a.koreId, class: a.class, currency: a.currency, amount: amt };
    });
    const canonical = JSON.stringify({ runbookId: KRN_VAULT_FUND_RUNBOOK_ID, perAllocation });
    fundingInstruction = {
      status: 'PROPOSED_PENDING_EXTERNAL_EXECUTOR',
      executorContract: 'config/runbooks/treasury-funding-executor.contract.yaml',
      signed: false,
      signingRequirement:
        'External treasury executor + sovereign signer must sign (LICK/RS256) before any movement. ' +
        'This agent holds no keys and signs nothing; emitting this instruction moves no funds.',
      instructionHash: createHash('sha256').update(canonical).digest('hex'),
      perAllocation,
    };
  }

  return {
    status: 'COMPLETED',
    message:
      'Vault funding plan verified. No funds moved, no vault created, no KoreID minted. ' +
      'Funding remains blocked pending the separate Tier-2 operator/treasury adapter action ' +
      '(confirmation phrase + PNR preflight + signed approval envelope).',
    runbookId: KRN_VAULT_FUND_RUNBOOK_ID,
    correlationId,
    executedAt: new Date().toISOString(),
    verificationOnly: true,
    movementExecuted: false,
    fundsMoved: false,
    vaultsCreated: false,
    koreIdsMinted: false,
    executionStatus: 'VERIFIED_PENDING_TREASURY_ADAPTER',
    overallReady,
    allocations,
    ...(fundingInstruction ? { fundingInstruction } : {}),
  };
}
