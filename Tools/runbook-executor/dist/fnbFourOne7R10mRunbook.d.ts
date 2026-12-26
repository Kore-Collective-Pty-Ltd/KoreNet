export declare const FNB_FOURONE7_R10M_RUNBOOK_ID = "RB-FNB-4ONE7-R10M-001";
export declare const FNB_FOURONE7_SOURCE_VAULT_ID = "FNB-ZAR-VAULT-TREASURY-627921";
export declare const FNB_FOURONE7_NOSTRO_ACCOUNT_ID = "KORE-ENT-F6EEC49B-DF09";
export declare const FNB_FOURONE7_AMOUNT = "10000000.00";
export declare const FNB_BENEFICIARY_EVIDENCE_SHA256 = "7f02086d10a4d3919447efd22299c983e82052071eb5de9aa6fb664a6e63fc84";
export type FnbFourOne7Config = {
    apiBaseUrl: string;
    apiToken?: string;
    allowedHosts: string[];
    timeoutMs: number;
    keyVaultUrl?: string;
    apiTokenSecretName?: string;
};
export type FnbApiRequest = (url: URL, init: RequestInit) => Promise<{
    status: number;
    body: string;
}>;
export type FnbFourOne7R10mResult = {
    status: 'COMPLETED';
    runbookId: typeof FNB_FOURONE7_R10M_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: false;
    movementExecuted: false;
    bankInstructionSent: true;
    paymentOrSettlementTriggered: true;
    executionStatus: 'SUBMITTED_PENDING_BANK_STATUS';
    sourceVaultId: typeof FNB_FOURONE7_SOURCE_VAULT_ID;
    amount: typeof FNB_FOURONE7_AMOUNT;
    currency: 'ZAR';
    uetr: string;
    transactionId: string;
    bankPaymentId: string;
    bankStatus: string;
    pain001Sha256: string;
    beneficiaryEvidenceSha256: typeof FNB_BENEFICIARY_EVIDENCE_SHA256;
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
    config?: FnbFourOne7Config;
    request?: FnbApiRequest;
};
export declare function loadFnbFourOne7Config(): FnbFourOne7Config;
export declare const fetchFnbApi: FnbApiRequest;
export declare function executeFnbFourOne7R10m(options: ExecuteOptions): Promise<FnbFourOne7R10mResult>;
export {};
//# sourceMappingURL=fnbFourOne7R10mRunbook.d.ts.map