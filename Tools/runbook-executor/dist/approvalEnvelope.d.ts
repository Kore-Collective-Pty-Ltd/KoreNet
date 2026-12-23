import { type ApprovalAcceptanceReceipt, type ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
import { type ApprovalProvenanceClaim, type ApprovalProvenanceQuery, type ApprovalProvenanceQueryResult } from './approvalProvenance';
export declare const APPROVAL_ENVELOPE_VERSION: 1;
export declare const MAX_APPROVAL_LIFETIME_MS: number;
export declare const MAX_CLOCK_SKEW_MS: number;
export type ApprovalEnvelope = {
    version: typeof APPROVAL_ENVELOPE_VERSION;
    algorithm: 'RS256';
    authorityId: string;
    authorityRole: string;
    sourceChannel: string;
    runbookId: string;
    correlationId: string;
    parametersSha256: string;
    nonce: string;
    issuedAt: string;
    expiresAt: string;
    signature: string;
};
export type TrustedAuthority = {
    authorityId: string;
    enabled: boolean;
    roles: string[];
    sourceChannels: string[];
    algorithms: Array<'RS256'>;
    publicKeyPem: string;
    automated?: boolean;
    checkerOnly?: boolean;
};
export declare function loadTrustedAuthoritiesFromEnv(value?: string | undefined): TrustedAuthority[];
export type ApprovalVerificationContext = {
    runbookId: string;
    correlationId: string;
    parameters: Record<string, unknown>;
    now?: Date;
};
export type ApprovalVerificationResult = {
    allowed: true;
    authorityId: string;
    authorityRole: string;
    nonceSha256: string;
    acceptanceReceipt: ApprovalAcceptanceReceipt;
    provenanceClaim: ApprovalProvenanceClaim;
} | {
    allowed: false;
    reason: string;
    detail: string;
};
export interface ApprovalNonceStore {
    consume(claim: ApprovalProvenanceClaim): Promise<boolean>;
    query(query: ApprovalProvenanceQuery): Promise<ApprovalProvenanceQueryResult>;
    assertReady(): Promise<void>;
}
export declare class InMemoryApprovalNonceStore implements ApprovalNonceStore {
    private readonly records;
    consume(claim: ApprovalProvenanceClaim): Promise<boolean>;
    query(query: ApprovalProvenanceQuery): Promise<ApprovalProvenanceQueryResult>;
    assertReady(): Promise<void>;
}
export declare function hashApprovalParameters(parameters: Record<string, unknown>): string;
export declare function approvalSigningPayload(envelope: Omit<ApprovalEnvelope, 'signature'>): Buffer;
export type ApprovalVerificationOptions = {
    consumeNonce?: boolean;
    position?: 'sole' | 'maker' | 'checker';
};
export declare function verifyApprovalEnvelope(envelope: ApprovalEnvelope, authorities: readonly TrustedAuthority[], nonceStore: ApprovalNonceStore, context: ApprovalVerificationContext, receiptSigner: ApprovalReceiptSigner, options?: ApprovalVerificationOptions): Promise<ApprovalVerificationResult>;
export declare function consumeApprovalNonce(nonceStore: ApprovalNonceStore, claim: ApprovalProvenanceClaim): Promise<{
    consumed: true;
} | {
    consumed: false;
    reason: string;
    detail: string;
}>;
//# sourceMappingURL=approvalEnvelope.d.ts.map