export declare const BOFA_PROLOGIS_H2H_RUNBOOK_ID = "RB-BOFA-PROLOGIS-H2H-SUBMIT-001";
export declare const BOFA_PROLOGIS_TENANT: "bofa@korenet.cloud";
export type BofAPrologisH2HConfig = {
    apiBaseUrl: string;
    tokenEndpoint: string;
    paymentPath: string;
    scope: string;
    clientId: string;
    clientSecret: string;
    apiKey?: string;
    transportCertificatePfxBase64: string;
    transportCertificatePassword?: string;
    allowedHosts: string[];
    timeoutMs: number;
};
export type HttpsRequestInput = {
    url: URL;
    method: 'POST';
    headers: Record<string, string>;
    body: string;
    pfx: Buffer;
    passphrase?: string;
    timeoutMs: number;
};
export type HttpsRequestResult = {
    statusCode: number;
    body: string;
};
export type HttpsRequest = (input: HttpsRequestInput) => Promise<HttpsRequestResult>;
export type BofAPrologisH2HResult = {
    status: 'COMPLETED';
    runbookId: typeof BOFA_PROLOGIS_H2H_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: false;
    movementExecuted: false;
    bankInstructionSent: true;
    paymentOrSettlementTriggered: true;
    executionStatus: 'SUBMITTED_PENDING_BANK_STATUS';
    tenant: typeof BOFA_PROLOGIS_TENANT;
    uetr: string;
    messageId: string;
    bankPaymentId: string;
    bankStatus: string;
    instructionHash: string;
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
    config?: BofAPrologisH2HConfig;
    request?: HttpsRequest;
};
export declare function loadBofAPrologisH2HConfig(): BofAPrologisH2HConfig;
export declare const nodeHttpsRequest: HttpsRequest;
export declare function executeBofAPrologisH2H(options: ExecuteOptions): Promise<BofAPrologisH2HResult>;
export {};
//# sourceMappingURL=bofaPrologisH2HRunbook.d.ts.map