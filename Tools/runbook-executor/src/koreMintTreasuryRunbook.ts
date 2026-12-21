/**
 * KORE Treasury MINT runbook — FAIL-CLOSED SCAFFOLD (DRAFT FOR HUMAN GOVERNANCE REVIEW).
 *
 * STATUS: NOT registered in the runbook executor. NOT wired to any mint backend.
 *         This module exists so a platform owner + compliance can REVIEW the gate
 *         logic before deciding whether to register a real KORE mint runbook.
 *
 * MACHINE LAW (enforced here, never bypassed):
 *   - Minting new KORE supply is the highest-scrutiny class of action (supply inflation,
 *     irreversible, insider-concentration risk). This scaffold VALIDATES every gate and
 *     THROWS fail-closed if any precondition is absent. It NEVER fabricates a mint and
 *     NEVER mints without an explicitly-injected, real MintAuthorityClient.
 *   - Requires the operator KoreID (SQGA actor identity). Missing KoreID => quarantine
 *     (koreid.policy.violation), never a silent mint.
 *   - Requires dual, distinct approvals (treasury authority + compliance).
 *   - Requires a cleared sanctions/AML screening reference for the beneficial owner.
 *   - Requires supply-cap headroom (exact integer base-unit arithmetic — never float).
 *   - The confirmation phrase + PNR preflight gate live in the executor (index.ts) and
 *     are a precondition to ever calling this module; this module adds the domain gates.
 *
 * All monetary quantities are EXACT integer base units (BigInt), never IEEE-754 float,
 * never rounded. Amounts are provided as decimal strings of whole base units.
 */

import type { TokenCredential } from '@azure/core-auth';
import { createHash, randomUUID } from 'crypto';

export const KORE_MINT_TREASURY_RUNBOOK_ID = 'RB-KORE-TREASURY-MINT-001';

/** Custody model for the destination wallet. */
export type KoreWalletCustody = 'custodial' | 'self-custody' | 'mpc' | 'cold';

/** A single governance approval — a distinct KoreID plus a verifiable signature ref. */
export type KoreMintApproval = {
  approverKoreId: string;
  role: 'treasury-authority' | 'compliance';
  /** Key Vault reference to the signature material (never an inline secret). */
  signatureKeyVaultRef: string;
  signedAt: string;
};

export type KoreMintTreasuryParameters = {
  operationType?: unknown; // must be exactly 'MINT'
  asset?: unknown; // must be exactly 'KORE'
  /** Whole base units as a decimal string (e.g. "100000000000000000000000"). */
  amountBaseUnits?: unknown;
  destinationWalletType?: unknown; // KoreWalletCustody
  beneficialOwner?: unknown;
  /** SQGA actor identity — REQUIRED. Missing => fail-closed quarantine. */
  operatorKoreId?: unknown;
  /** >= 2 distinct approvals, must include treasury-authority AND compliance. */
  approvals?: unknown;
  /** Cleared sanctions/AML screening reference for the beneficial owner. */
  sanctionsScreenRef?: unknown;
  /** Current circulating supply in base units (decimal string). */
  circulatingSupplyBaseUnits?: unknown;
  /** Hard max supply cap in base units (decimal string). */
  maxSupplyBaseUnits?: unknown;
  /** Idempotency key — one mint only. */
  idempotencyKey?: unknown;
};

/**
 * Backend that performs the actual mint. This is NOT implemented in the scaffold.
 * A real implementation must be injected by whoever registers the runbook; if it is
 * absent the runbook throws MINT_BACKEND_NOT_WIRED (fail-closed — no fabricated mint).
 */
export interface KoreMintAuthorityClient {
  /**
   * Perform the on-ledger mint. MUST be idempotent on idempotencyKey, MUST anchor to
   * LICK + KoreChain, and MUST return the resulting on-ledger transaction reference.
   */
  mint(request: {
    asset: 'KORE';
    amountBaseUnits: bigint;
    destinationWalletType: KoreWalletCustody;
    beneficialOwner: string;
    idempotencyKey: string;
    correlationId: string;
  }): Promise<{
    txRef: string;
    lickSignatureId: string;
    koreChainAnchor: string;
    mintedAt: string;
  }>;
}

/** SQGA intent envelope written BEFORE the action is treated as authoritative. */
export type SqgaMintIntentEnvelope = {
  runbookId: typeof KORE_MINT_TREASURY_RUNBOOK_ID;
  correlationId: string;
  causationId: string;
  actorKoreId: string;
  target: {
    asset: 'KORE';
    amountBaseUnits: string;
    destinationWalletType: KoreWalletCustody;
    beneficialOwner: string;
  };
  parametersSha256: string;
  gateOutcome: {
    confirmationPhrasePresent: true;
    pnrPreflight: 'ARMED';
    killSwitchArmed: false;
    dualApprovalSatisfied: true;
    sanctionsCleared: true;
    supplyCapRespected: true;
    classification: 'arm';
  };
  createdAt: string;
};

export type KoreMintTreasuryResult = {
  status: 'MINTED';
  runbookId: typeof KORE_MINT_TREASURY_RUNBOOK_ID;
  correlationId: string;
  sqgaEnvelope: SqgaMintIntentEnvelope;
  amountBaseUnits: string;
  beneficialOwner: string;
  destinationWalletType: KoreWalletCustody;
  ledger: {
    txRef: string;
    lickSignatureId: string;
    koreChainAnchor: string;
    mintedAt: string;
  };
};

/** Typed, fail-closed error carrying the governance reason that closed the gate. */
export class KoreMintGovernanceError extends Error {
  public readonly code: string;
  constructor(code: string, message: string) {
    super(message);
    this.name = 'KoreMintGovernanceError';
    this.code = code;
  }
}

const KOREID_PATTERN = /^KORE-[A-Z0-9]{4,}(?:-[A-Z0-9]+)*$/;

function requireString(value: unknown, code: string, field: string): string {
  if (typeof value !== 'string' || value.trim().length === 0) {
    throw new KoreMintGovernanceError(code, `${field} is required (non-empty string)`);
  }
  return value.trim();
}

/** Parse a whole-base-unit decimal string into an exact BigInt. Rejects float/negatives. */
function parseBaseUnits(value: unknown, code: string, field: string): bigint {
  if (typeof value !== 'string' || !/^\d+$/.test(value.trim())) {
    throw new KoreMintGovernanceError(
      code,
      `${field} must be a whole-base-unit decimal string (no float, no sign, no separators)`
    );
  }
  const parsed = BigInt(value.trim());
  if (parsed <= 0n) {
    throw new KoreMintGovernanceError(code, `${field} must be strictly positive`);
  }
  return parsed;
}

function requireCustody(value: unknown): KoreWalletCustody {
  const allowed: KoreWalletCustody[] = ['custodial', 'self-custody', 'mpc', 'cold'];
  if (typeof value !== 'string' || !allowed.includes(value as KoreWalletCustody)) {
    throw new KoreMintGovernanceError(
      'DESTINATION_CUSTODY_INVALID',
      `destinationWalletType must be one of: ${allowed.join(', ')}`
    );
  }
  return value as KoreWalletCustody;
}

function requireApprovals(value: unknown): KoreMintApproval[] {
  if (!Array.isArray(value) || value.length < 2) {
    throw new KoreMintGovernanceError(
      'DUAL_APPROVAL_REQUIRED',
      'at least 2 distinct approvals are required (treasury-authority + compliance)'
    );
  }
  const approvals = value as KoreMintApproval[];
  const koreIds = new Set<string>();
  let hasTreasury = false;
  let hasCompliance = false;
  for (const a of approvals) {
    const koreId = requireString(a?.approverKoreId, 'APPROVAL_KOREID_INVALID', 'approval.approverKoreId');
    if (!KOREID_PATTERN.test(koreId)) {
      throw new KoreMintGovernanceError('APPROVAL_KOREID_INVALID', `approval KoreID '${koreId}' is malformed`);
    }
    requireString(a?.signatureKeyVaultRef, 'APPROVAL_SIGNATURE_MISSING', 'approval.signatureKeyVaultRef');
    koreIds.add(koreId);
    if (a?.role === 'treasury-authority') hasTreasury = true;
    if (a?.role === 'compliance') hasCompliance = true;
  }
  if (koreIds.size < 2) {
    throw new KoreMintGovernanceError('DUAL_APPROVAL_REQUIRED', 'approvals must come from 2 distinct KoreIDs');
  }
  if (!hasTreasury || !hasCompliance) {
    throw new KoreMintGovernanceError(
      'DUAL_APPROVAL_REQUIRED',
      'approvals must include both a treasury-authority and a compliance approver'
    );
  }
  return approvals;
}

/**
 * Validate every domain gate and, ONLY if a real mint backend is injected, perform the
 * mint. This scaffold is intentionally unregistered and backend-less: called as-is it
 * throws MINT_BACKEND_NOT_WIRED after all validation passes — it never fabricates a mint.
 */
export async function executeKoreMintTreasuryRunbook(args: {
  parameters: KoreMintTreasuryParameters;
  correlationId: string;
  causationId?: string;
  /** Azure credential for SQGA/LICK/Key Vault access (Workload Identity in-cluster). */
  credential: TokenCredential;
  /** Real mint backend. If omitted, the runbook fails closed (no fabricated mint). */
  mintClient?: KoreMintAuthorityClient;
}): Promise<KoreMintTreasuryResult> {
  const p = args.parameters;

  // 1. Operation + asset must be exactly what this runbook is scoped to.
  if (p.operationType !== 'MINT') {
    throw new KoreMintGovernanceError('OPERATION_TYPE_INVALID', "operationType must be exactly 'MINT'");
  }
  if (p.asset !== 'KORE') {
    throw new KoreMintGovernanceError('ASSET_INVALID', "asset must be exactly 'KORE'");
  }

  // 2. Operator KoreID — SQGA actor identity. Missing => fail-closed quarantine.
  const operatorKoreId = requireString(p.operatorKoreId, 'KOREID_REQUIRED', 'operatorKoreId');
  if (!KOREID_PATTERN.test(operatorKoreId)) {
    throw new KoreMintGovernanceError(
      'KOREID_REQUIRED',
      `operatorKoreId '${operatorKoreId}' is malformed — SQGA cannot form an audit envelope (koreid.policy.violation)`
    );
  }

  // 3. Beneficial owner + custody model.
  const beneficialOwner = requireString(p.beneficialOwner, 'BENEFICIAL_OWNER_REQUIRED', 'beneficialOwner');
  const destinationWalletType = requireCustody(p.destinationWalletType);

  // 4. Exact-integer amount + supply-cap headroom (no float, no rounding).
  const amount = parseBaseUnits(p.amountBaseUnits, 'AMOUNT_INVALID', 'amountBaseUnits');
  const circulating = parseBaseUnits(
    p.circulatingSupplyBaseUnits,
    'SUPPLY_STATE_REQUIRED',
    'circulatingSupplyBaseUnits'
  );
  const maxSupply = parseBaseUnits(p.maxSupplyBaseUnits, 'SUPPLY_STATE_REQUIRED', 'maxSupplyBaseUnits');
  if (circulating + amount > maxSupply) {
    throw new KoreMintGovernanceError(
      'SUPPLY_CAP_EXCEEDED',
      `mint of ${amount} would push circulating (${circulating}) past max supply (${maxSupply})`
    );
  }

  // 5. Dual, distinct approvals (treasury-authority + compliance).
  requireApprovals(p.approvals);

  // 6. Cleared sanctions/AML screening reference.
  requireString(p.sanctionsScreenRef, 'SANCTIONS_SCREEN_REQUIRED', 'sanctionsScreenRef');

  // 7. Idempotency — one mint only.
  const idempotencyKey = requireString(p.idempotencyKey, 'IDEMPOTENCY_KEY_REQUIRED', 'idempotencyKey');

  // 8. Build the SQGA intent envelope (written before the action is authoritative).
  const parametersSha256 = createHash('sha256')
    .update(JSON.stringify(p, Object.keys(p).sort()))
    .digest('hex');
  const sqgaEnvelope: SqgaMintIntentEnvelope = {
    runbookId: KORE_MINT_TREASURY_RUNBOOK_ID,
    correlationId: args.correlationId,
    causationId: args.causationId ?? randomUUID(),
    actorKoreId: operatorKoreId,
    target: {
      asset: 'KORE',
      amountBaseUnits: amount.toString(),
      destinationWalletType,
      beneficialOwner,
    },
    parametersSha256,
    gateOutcome: {
      confirmationPhrasePresent: true,
      pnrPreflight: 'ARMED',
      killSwitchArmed: false,
      dualApprovalSatisfied: true,
      sanctionsCleared: true,
      supplyCapRespected: true,
      classification: 'arm',
    },
    createdAt: new Date().toISOString(),
  };

  // 9. Mint — ONLY through an explicitly-injected real backend. Absent => fail-closed.
  if (!args.mintClient) {
    throw new KoreMintGovernanceError(
      'MINT_BACKEND_NOT_WIRED',
      'no KoreMintAuthorityClient injected — refusing to fabricate a mint (fail-closed). ' +
        'A real, LICK/KoreChain-anchored mint backend must be provided by whoever registers this runbook.'
    );
  }

  const ledger = await args.mintClient.mint({
    asset: 'KORE',
    amountBaseUnits: amount,
    destinationWalletType,
    beneficialOwner,
    idempotencyKey,
    correlationId: args.correlationId,
  });

  return {
    status: 'MINTED',
    runbookId: KORE_MINT_TREASURY_RUNBOOK_ID,
    correlationId: args.correlationId,
    sqgaEnvelope,
    amountBaseUnits: amount.toString(),
    beneficialOwner,
    destinationWalletType,
    ledger,
  };
}
