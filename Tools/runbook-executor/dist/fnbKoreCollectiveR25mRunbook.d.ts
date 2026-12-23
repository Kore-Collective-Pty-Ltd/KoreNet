export declare const FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID = "RB-FNB-KORE-COLLECTIVE-R25M-001";
export declare const FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID = "FNB-ZAR-VAULT-TREASURY-627921";
export declare const FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID = "62792142095";
export declare const FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID = "63193789155";
export declare const FNB_KORE_COLLECTIVE_AMOUNT = "25000000.00";
export declare const FNB_KORE_COLLECTIVE_REFERENCE = "KORE COLLECTIVE TREASURY FUNDING";
export type FnbKoreCollectiveConfig = {
    apiBaseUrl: string;
    apiToken?: string;
    allowedHosts: string[];
    timeoutMs: number;
    jwtSecretFile: string;
};
export type FnbKoreCollectiveRequest = (url: URL, init: RequestInit) => Promise<{
    status: number;
    body: string;
}>;
export type FnbKoreCollectiveR25mResult = {
    status: 'COMPLETED';
    runbookId: typeof FNB_KORE_COLLECTIVE_R25M_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: false;
    movementExecuted: true;
    bankInstructionSent: true;
    paymentOrSettlementTriggered: true;
    executionStatus: 'COMPLETED';
    sourceVaultId: typeof FNB_KORE_COLLECTIVE_SOURCE_VAULT_ID;
    treasuryAccountId: typeof FNB_KORE_COLLECTIVE_TREASURY_ACCOUNT_ID;
    corporateAccountId: typeof FNB_KORE_COLLECTIVE_CORPORATE_ACCOUNT_ID;
    amount: typeof FNB_KORE_COLLECTIVE_AMOUNT;
    currency: 'ZAR';
    reference: typeof FNB_KORE_COLLECTIVE_REFERENCE;
    leg1TransferId: string;
    leg2TransferId: string;
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
    config?: FnbKoreCollectiveConfig;
    request?: FnbKoreCollectiveRequest;
};
export declare function loadFnbKoreCollectiveConfig(): FnbKoreCollectiveConfig;
export declare function mintFnbKoreCollectiveApiToken(secret: string, nowSeconds?: number): string;
export declare function executeFnbKoreCollectiveR25m(options: ExecuteOptions): Promise<FnbKoreCollectiveR25mResult>;
export {};
//# sourceMappingURL=fnbKoreCollectiveR25mRunbook.d.ts.map