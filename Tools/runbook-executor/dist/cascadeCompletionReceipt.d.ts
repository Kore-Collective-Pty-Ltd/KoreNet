import type { ApprovalReceiptSigner } from './approvalAcceptanceReceipt';
export type CascadeCompletionReceipt = {
    version: 1;
    eventType: 'RUNBOOK_COMPLETION_RECEIPT';
    algorithm: 'RS256';
    signerKeyId: string;
    runbookId: string;
    correlationId: string;
    status: 'COMPLETED';
    receiptSha256: string;
    completedAt: string;
    signature: string;
};
export interface CascadeReceiptVerifier {
    readonly keyId: string;
    verifyPayload(payload: Buffer, signature: Buffer): Promise<boolean>;
}
export declare class KeyVaultCascadeReceiptVerifier implements CascadeReceiptVerifier {
    readonly keyId: string;
    private readonly client;
    constructor(keyId: string);
    verifyPayload(payload: Buffer, signature: Buffer): Promise<boolean>;
}
export declare function hashRunbookExecutionResult(result: Record<string, unknown>): string;
export declare function cascadeCompletionReceiptSigningPayload(receipt: Omit<CascadeCompletionReceipt, 'signature'>): Buffer;
export declare function createCascadeCompletionReceipt(input: Pick<CascadeCompletionReceipt, 'runbookId' | 'correlationId' | 'receiptSha256' | 'completedAt'>, signer: ApprovalReceiptSigner): Promise<CascadeCompletionReceipt>;
export declare function parseCascadeCompletionReceipt(value: unknown): CascadeCompletionReceipt;
export declare function verifyCascadeCompletionReceipt(receipt: CascadeCompletionReceipt, verifier: CascadeReceiptVerifier): Promise<boolean>;
export declare function loadCascadeReceiptVerifierFromEnv(keyId?: string | undefined): CascadeReceiptVerifier;
//# sourceMappingURL=cascadeCompletionReceipt.d.ts.map