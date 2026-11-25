// Maker/checker enforcement for runbooks whose spec declares dualApprovalRequired.
//
// Until now that field was declared in eight runbook YAMLs and enforced nowhere:
// runbooks_execute verified a single envelope, so one signature satisfied a
// control that claimed to need two. This makes the claim true.
//
// A Teams Adaptive Card cannot be the second signature — a card carries no
// private key, and card actions are acknowledgements, never gate satisfaction.
// The card notifies the checker; the checker still signs an envelope.

import { type ApprovalAcceptanceReceipt, type ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import {
  consumeApprovalNonce,
  verifyApprovalEnvelope,
  type ApprovalEnvelope,
  type ApprovalNonceStore,
  type ApprovalVerificationContext,
  type TrustedAuthority,
} from './approvalEnvelope';
import {
  evaluateTreasuryApprovalPolicy,
  resolveAutomatedCheckerCeiling,
} from './treasuryAuthorityPolicy';

export type DualApprovalResult =
  | {
      allowed: true;
      maker: {
        authorityId: string;
        authorityRole: string;
        nonceSha256: string;
        acceptanceReceipt: ApprovalAcceptanceReceipt;
      };
      checker: {
        authorityId: string;
        authorityRole: string;
        nonceSha256: string;
        acceptanceReceipt: ApprovalAcceptanceReceipt;
      };
    }
  | { allowed: false; reason: string; detail: string };

/**
 * Both envelopes are validated before either nonce is spent. Verifying them one
 * at a time would let a malformed checker approval burn the maker's nonce and
 * block the correct pair from ever being presented.
 */
export async function verifyDualApproval(
  makerEnvelope: ApprovalEnvelope,
  checkerEnvelope: ApprovalEnvelope | undefined,
  authorities: readonly TrustedAuthority[],
  nonceStore: ApprovalNonceStore,
  context: ApprovalVerificationContext,
  receiptSigner: ApprovalReceiptSigner,
): Promise<DualApprovalResult> {
  if (!checkerEnvelope) {
    return {
      allowed: false,
      reason: 'DUAL_APPROVAL_MISSING_CHECKER',
      detail: 'This runbook requires maker/checker approval and no checker envelope was supplied',
    };
  }

  // Counting signatures rather than people is how one person approving twice
  // clears a two-signature control.
  if (makerEnvelope.authorityId === checkerEnvelope.authorityId) {
    return {
      allowed: false,
      reason: 'DUAL_APPROVAL_SELF_APPROVED',
      detail: 'Maker and checker must be distinct authorities',
    };
  }
  if (makerEnvelope.nonce === checkerEnvelope.nonce) {
    return {
      allowed: false,
      reason: 'DUAL_APPROVAL_NONCE_REUSED',
      detail: 'Maker and checker approvals must carry distinct nonces',
    };
  }
  if (makerEnvelope.signature === checkerEnvelope.signature) {
    return {
      allowed: false,
      reason: 'DUAL_APPROVAL_SIGNATURE_REUSED',
      detail: 'Maker and checker approvals must carry distinct signatures',
    };
  }

  const maker = await verifyApprovalEnvelope(
    makerEnvelope, authorities, nonceStore, context, receiptSigner, { consumeNonce: false },
  );
  if (!maker.allowed) {
    return { allowed: false, reason: `MAKER_${maker.reason}`, detail: maker.detail };
  }

  const checker = await verifyApprovalEnvelope(
    checkerEnvelope, authorities, nonceStore, context, receiptSigner, { consumeNonce: false },
  );
  if (!checker.allowed) {
    return { allowed: false, reason: `CHECKER_${checker.reason}`, detail: checker.detail };
  }

  // Applied after signature verification so an unverified envelope can never
  // reach the policy, and before any nonce is spent so a rejection is replayable.
  const ceilingMinorUnits = resolveAutomatedCheckerCeiling();
  // An unknown authority cannot have proven itself human, so it is treated as automated.
  const isAutomated = (authorityId: string): boolean =>
    authorities.find((candidate) => candidate.authorityId === authorityId)?.automated !== false;
  const makerPolicy = evaluateTreasuryApprovalPolicy({
    authorityRole: maker.authorityRole,
    authorityIsAutomated: isAutomated(maker.authorityId),
    position: 'maker',
    parameters: context.parameters,
    ceilingMinorUnits,
  });
  if (!makerPolicy.allowed) {
    return { allowed: false, reason: `MAKER_${makerPolicy.reason}`, detail: makerPolicy.detail };
  }
  const checkerPolicy = evaluateTreasuryApprovalPolicy({
    authorityRole: checker.authorityRole,
    authorityIsAutomated: isAutomated(checker.authorityId),
    position: 'checker',
    parameters: context.parameters,
    ceilingMinorUnits,
  });
  if (!checkerPolicy.allowed) {
    return { allowed: false, reason: `CHECKER_${checkerPolicy.reason}`, detail: checkerPolicy.detail };
  }

  // Both envelopes are bound to the same runbook, correlation id and parameter
  // hash by verifyApprovalEnvelope, so a checker cannot approve a different
  // payment from the one the maker signed.

  const makerConsumed = await consumeApprovalNonce(nonceStore, maker.provenanceClaim);
  if (!makerConsumed.consumed) {
    return { allowed: false, reason: `MAKER_${makerConsumed.reason}`, detail: makerConsumed.detail };
  }
  const checkerConsumed = await consumeApprovalNonce(nonceStore, checker.provenanceClaim);
  if (!checkerConsumed.consumed) {
    return { allowed: false, reason: `CHECKER_${checkerConsumed.reason}`, detail: checkerConsumed.detail };
  }

  return {
    allowed: true,
    maker: {
      authorityId: maker.authorityId,
      authorityRole: maker.authorityRole,
      nonceSha256: maker.nonceSha256,
      acceptanceReceipt: maker.acceptanceReceipt,
    },
    checker: {
      authorityId: checker.authorityId,
      authorityRole: checker.authorityRole,
      nonceSha256: checker.nonceSha256,
      acceptanceReceipt: checker.acceptanceReceipt,
    },
  };
}
