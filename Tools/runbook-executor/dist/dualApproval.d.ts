import { type ApprovalAcceptanceReceipt, type ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { type ApprovalEnvelope, type ApprovalNonceStore, type ApprovalVerificationContext, type TrustedAuthority } from './approvalEnvelope';
export type DualApprovalResult = {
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
} | {
    allowed: false;
    reason: string;
    detail: string;
};
/**
 * Both envelopes are validated before either nonce is spent. Verifying them one
 * at a time would let a malformed checker approval burn the maker's nonce and
 * block the correct pair from ever being presented.
 */
export declare function verifyDualApproval(makerEnvelope: ApprovalEnvelope, checkerEnvelope: ApprovalEnvelope | undefined, authorities: readonly TrustedAuthority[], nonceStore: ApprovalNonceStore, context: ApprovalVerificationContext, receiptSigner: ApprovalReceiptSigner): Promise<DualApprovalResult>;
//# sourceMappingURL=dualApproval.d.ts.map