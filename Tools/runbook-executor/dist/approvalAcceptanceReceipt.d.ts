export type ApprovalAcceptanceReceipt = {
    schemaVersion: 1;
    eventType: 'APPROVAL_ACCEPTANCE_RECEIPT';
    acceptedAt: string;
    correlationId: string;
    runbookId: string;
    authorityId: string;
    nonceSha256: string;
    envelopeSha256: string;
    signerKeyId: string;
    algorithm: 'RS256';
    signature: string;
};
export interface ApprovalReceiptSigner {
    readonly keyId: string;
    signPayload(payload: Buffer): Promise<Buffer>;
}
export declare class KeyVaultApprovalReceiptSigner implements ApprovalReceiptSigner {
    readonly keyId: string;
    private readonly client;
    constructor(keyId: string);
    signPayload(payload: Buffer): Promise<Buffer>;
}
export declare function createApprovalAcceptanceReceipt(input: Omit<ApprovalAcceptanceReceipt, 'schemaVersion' | 'eventType' | 'signerKeyId' | 'algorithm' | 'signature'>, signer: ApprovalReceiptSigner): Promise<ApprovalAcceptanceReceipt>;
export declare function verifyApprovalAcceptanceReceipt(receipt: ApprovalAcceptanceReceipt, publicKeyPem: string): boolean;
export declare function parseApprovalAcceptanceReceipt(value: string): ApprovalAcceptanceReceipt;
export declare function loadApprovalReceiptSignerFromEnv(keyId?: string | undefined): ApprovalReceiptSigner;
//# sourceMappingURL=approvalAcceptanceReceipt.d.ts.map