import { type ApprovalEnvelope, type ApprovalNonceStore, type TrustedAuthority, verifyApprovalEnvelope } from './approvalEnvelope';
import { type ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { verifyDualApproval } from './dualApproval';
export declare const K777_APPROVAL_POLICY_PATH: string;
export declare const K777_MONEY_RUNBOOK_IDS: ReadonlySet<string>;
export declare const K777_OWNER_SIGNED_RUNBOOK_IDS: ReadonlySet<string>;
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
export declare function parseK777Policy(document: unknown): K777Policy;
export declare function loadK777Policy(repoRoot: string): K777Policy;
export declare function k777Requirement(runbookId: string, parameters: Record<string, unknown>, policy: K777Policy): K777Requirement | null;
/** Problems preventing ``approverIds`` ([maker, checker?]) from meeting ``requirement``. */
export declare function k777ApproverProblems(requirement: K777Requirement, approverIds: string[], authorities: TrustedAuthority[]): string[];
export type K777ApprovalDecision = Awaited<ReturnType<typeof verifyApprovalEnvelope>> | Awaited<ReturnType<typeof verifyDualApproval>>;
/**
 * Verify envelopes for a K777 runbook and enforce its band. The band is checked
 * against the envelopes' declared authorities before any nonce is consumed, so an
 * insufficient approval set is refused without burning a valid envelope; the
 * signatures are then verified, which binds those declared identities.
 */
export declare function verifyK777Approval(input: {
    requirement: K777Requirement;
    maker: ApprovalEnvelope;
    checker: ApprovalEnvelope | undefined;
    authorities: TrustedAuthority[];
    nonceStore: ApprovalNonceStore;
    context: {
        runbookId: string;
        correlationId: string;
        parameters: Record<string, unknown>;
    };
    receiptSigner: ApprovalReceiptSigner;
}): Promise<K777ApprovalDecision>;
//# sourceMappingURL=k777ApprovalBands.d.ts.map