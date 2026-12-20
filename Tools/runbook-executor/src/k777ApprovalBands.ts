// Amount-banded approval for the RB-K777-* money runbooks.
//
// Owner policy 2026-11-29, shipped as release/korenet-777/approval-policy.json and
// applied to the instruction total in the instruction's own currency:
//
//   amount <= 5,000,000.00      STANDARD  one approval envelope (the ordinary gate)
//   amount >  5,000,000.00      APPROVER  plus a distinct checker envelope from a human
//   amount >  500,000,000.00    OWNER     plus a human checker; the owner is the maker or
//                                         the checker and counts only as a human authority
//   amount >  5,000,000,000.00  QUORUM    maker and checker both human and distinct,
//                                         one of them the owner
//
// An amount that is missing or not an exact two-decimal string is evaluated at the
// highest band. An authority counts as human only when the trusted registry says
// automated:false explicitly. The go-live publication runbook is signed by the owner.

import fs from 'node:fs';
import path from 'node:path';
import {
  type ApprovalEnvelope,
  type ApprovalNonceStore,
  type TrustedAuthority,
  verifyApprovalEnvelope,
} from './approvalEnvelope';
import { type ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { verifyDualApproval } from './dualApproval';

export const K777_APPROVAL_POLICY_PATH = path.join('release', 'korenet-777', 'approval-policy.json');

export const K777_MONEY_RUNBOOK_IDS: ReadonlySet<string> = new Set([
  'RB-K777-TREASURY-RESERVE',
  'RB-K777-TREASURY-INSTRUCT',
  'RB-K777-PAYROLL-RESERVE',
  'RB-K777-PAYROLL-RELEASE',
]);
export const K777_OWNER_SIGNED_RUNBOOK_IDS: ReadonlySet<string> = new Set([
  'RB-K777-PUBLISH-MULTI-SITE-GO-LIVE-RECEIPT',
]);

const AMOUNT_PATTERN = /^(0|[1-9]\d{0,17})\.(\d{2})$/;

export type K777Band = {
  tier: string;
  aboveMinor: bigint;
  approvers: number;
  ownerRequired: boolean;
};

export type K777Policy = {
  policyId: string;
  ownerId: string;
  bands: K777Band[];
  undeterminedTier: string;
};

export type K777Requirement = {
  policyId: string;
  tier: string;
  approvers: number;
  ownerRequired: boolean;
  ownerId: string;
  checkerEnvelopeRequired: boolean;
  amount: string | null;
  reason: string;
};

function toMinor(raw: unknown): bigint | null {
  if (typeof raw !== 'string') return null;
  const match = AMOUNT_PATTERN.exec(raw);
  return match ? BigInt(match[1]) * 100n + BigInt(match[2]) : null;
}

export function parseK777Policy(document: unknown): K777Policy {
  if (typeof document !== 'object' || document === null) throw new Error('approval policy must be an object');
  const doc = document as Record<string, unknown>;
  const owner = (doc['owner'] as Record<string, unknown> | undefined)?.['approverId'];
  if (doc['schemaVersion'] !== '1.0.0') throw new Error('approval policy schemaVersion must be 1.0.0');
  if (typeof owner !== 'string' || !owner.trim()) throw new Error('approval policy owner.approverId is required');
  if (doc['comparison'] !== 'STRICTLY_GREATER_THAN') throw new Error('approval policy comparison must be STRICTLY_GREATER_THAN');
  if (doc['automatedApproversCount'] !== false) throw new Error('approval policy automatedApproversCount must be false');
  if (!Array.isArray(doc['bands']) || doc['bands'].length === 0) throw new Error('approval policy bands are required');
  const bands = (doc['bands'] as unknown[]).map((raw, index) => {
    const band = raw as Record<string, unknown>;
    const aboveMinor = toMinor(band['above']);
    if (aboveMinor === null) throw new Error(`bands[${index}].above must be a two-decimal amount`);
    if (!Number.isInteger(band['approvers']) || (band['approvers'] as number) < 0 || (band['approvers'] as number) > 2) {
      throw new Error(`bands[${index}].approvers must be 0, 1 or 2`);
    }
    if (typeof band['ownerRequired'] !== 'boolean') throw new Error(`bands[${index}].ownerRequired must be a boolean`);
    if (typeof band['tier'] !== 'string' || !band['tier']) throw new Error(`bands[${index}].tier is required`);
    return {
      tier: band['tier'],
      aboveMinor,
      approvers: band['approvers'] as number,
      ownerRequired: band['ownerRequired'],
    };
  });
  if (bands[0].aboveMinor !== 0n) throw new Error('the first band must start above 0.00');
  for (let i = 1; i < bands.length; i++) {
    const lower = bands[i - 1];
    const upper = bands[i];
    if (upper.aboveMinor <= lower.aboveMinor) throw new Error(`band ${upper.tier} must start above ${lower.tier}`);
    if (upper.approvers < lower.approvers || (lower.ownerRequired && !upper.ownerRequired)) {
      throw new Error(`band ${upper.tier} may not relax ${lower.tier}`);
    }
  }
  const undeterminedTier = doc['undeterminedAmountTier'];
  if (undeterminedTier !== bands[bands.length - 1].tier) {
    throw new Error('undeterminedAmountTier must be the highest band');
  }
  return { policyId: String(doc['policyId']), ownerId: owner.trim(), bands, undeterminedTier };
}

export function loadK777Policy(repoRoot: string): K777Policy {
  return parseK777Policy(JSON.parse(fs.readFileSync(path.join(repoRoot, K777_APPROVAL_POLICY_PATH), 'utf8')));
}

export function k777Requirement(
  runbookId: string,
  parameters: Record<string, unknown>,
  policy: K777Policy,
): K777Requirement | null {
  if (K777_OWNER_SIGNED_RUNBOOK_IDS.has(runbookId)) {
    return {
      policyId: policy.policyId, tier: 'OWNER_SIGNED', approvers: 1, ownerRequired: true,
      ownerId: policy.ownerId, checkerEnvelopeRequired: false, amount: null,
      reason: 'the multi-site go-live receipt is signed by the owner',
    };
  }
  if (!K777_MONEY_RUNBOOK_IDS.has(runbookId)) return null;
  const amount = typeof parameters['amount'] === 'string' ? parameters['amount'] : null;
  const minor = toMinor(parameters['amount']);
  let band: K777Band;
  let reason: string;
  if (minor === null || minor <= 0n) {
    band = policy.bands[policy.bands.length - 1];
    reason = 'amount undetermined; highest band applies';
  } else {
    band = policy.bands[0];
    for (const candidate of policy.bands.slice(1)) {
      if (minor > candidate.aboveMinor) band = candidate;
    }
    reason = `amount ${amount} evaluated in tier ${band.tier}`;
  }
  return {
    policyId: policy.policyId,
    tier: band.tier,
    approvers: band.approvers,
    ownerRequired: band.ownerRequired,
    ownerId: policy.ownerId,
    checkerEnvelopeRequired: band.approvers > 0,
    amount,
    reason,
  };
}

function isHuman(authorityId: string, authorities: TrustedAuthority[]): boolean {
  return authorities.some((a) => a.authorityId === authorityId && a.automated === false);
}

/** Problems preventing ``approverIds`` ([maker, checker?]) from meeting ``requirement``. */
export function k777ApproverProblems(
  requirement: K777Requirement,
  approverIds: string[],
  authorities: TrustedAuthority[],
): string[] {
  const humans = [...new Set(approverIds.filter((id) => isHuman(id, authorities)))];
  const owner = requirement.ownerId;
  const problems: string[] = [];
  if (requirement.tier === 'OWNER_SIGNED') {
    if (approverIds[0] !== owner || !humans.includes(owner)) {
      problems.push(`envelope must be signed by the owner (${owner}) as a human authority`);
    }
    return problems;
  }
  if (requirement.approvers === 1) {
    if (!humans.includes(approverIds[1] ?? '')) problems.push('the checker must be a human authority');
    if (requirement.ownerRequired && !humans.includes(owner)) {
      problems.push(`the owner (${owner}) must approve as a human authority`);
    }
  }
  if (requirement.approvers === 2) {
    if (humans.length < 2) problems.push('two distinct human approvers are required');
    if (!humans.includes(owner)) problems.push(`the owner (${owner}) must be one of the approvers`);
  }
  return problems;
}

export type K777ApprovalDecision =
  | Awaited<ReturnType<typeof verifyApprovalEnvelope>>
  | Awaited<ReturnType<typeof verifyDualApproval>>;

/**
 * Verify envelopes for a K777 runbook and enforce its band. The band is checked
 * against the envelopes' declared authorities before any nonce is consumed, so an
 * insufficient approval set is refused without burning a valid envelope; the
 * signatures are then verified, which binds those declared identities.
 */
export async function verifyK777Approval(input: {
  requirement: K777Requirement;
  maker: ApprovalEnvelope;
  checker: ApprovalEnvelope | undefined;
  authorities: TrustedAuthority[];
  nonceStore: ApprovalNonceStore;
  context: { runbookId: string; correlationId: string; parameters: Record<string, unknown> };
  receiptSigner: ApprovalReceiptSigner;
}): Promise<K777ApprovalDecision> {
  const { requirement } = input;
  const declared = [input.maker.authorityId, ...(input.checker ? [input.checker.authorityId] : [])];
  if (!requirement.checkerEnvelopeRequired || input.checker) {
    const problems = k777ApproverProblems(requirement, declared, input.authorities);
    if (problems.length) {
      return { allowed: false, reason: 'K777_APPROVAL_BAND_UNMET', detail: `${requirement.tier}: ${problems.join('; ')}` };
    }
  }
  if (requirement.checkerEnvelopeRequired) {
    return verifyDualApproval(
      input.maker, input.checker, input.authorities, input.nonceStore, input.context, input.receiptSigner,
    );
  }
  return verifyApprovalEnvelope(
    input.maker, input.authorities, input.nonceStore, input.context, input.receiptSigner,
  );
}
