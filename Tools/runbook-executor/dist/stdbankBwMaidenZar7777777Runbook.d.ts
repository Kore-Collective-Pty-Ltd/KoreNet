export declare const STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID = "RB-STDBANK-BW-MAIDEN-ZAR7777777-001";
export declare const STDBANK_BW_MAIDEN_SOURCE_VAULT_ID = "STANDBANK_ZAR_CORRIDOR";
export declare const STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID = "SOV-SBZAZAJJ-REMOVED-SOURCE-ACCOUNT";
export declare const STDBANK_BW_MAIDEN_BENEFICIARY_ID = "BEN-SBZA-10277185279";
export declare const STDBANK_BW_MAIDEN_BENEFICIARY_BIC = "SBZAZAJJ";
export declare const STDBANK_BW_MAIDEN_AMOUNT = "7777777.77";
export declare const STDBANK_BW_MAIDEN_REFERENCE = "KORE COLLECTIVE DIRECTOR PAYMENT";
export type StdbankBwMaidenConfig = {
    apiBaseUrl: string;
    apiToken?: string;
    allowedHosts: string[];
    timeoutMs: number;
    jwtSecretFile: string;
};
export type StdbankBwMaidenRequest = (url: URL, init: RequestInit) => Promise<{
    status: number;
    body: string;
}>;
export type StdbankBwMaidenR7_7mResult = {
    status: 'RECORDED';
    runbookId: typeof STDBANK_BW_MAIDEN_R7_7M_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: false;
    movementExecuted: false;
    bankInstructionSent: false;
    paymentOrSettlementTriggered: false;
    executionStatus: 'RECORDED';
    sourceVaultId: typeof STDBANK_BW_MAIDEN_SOURCE_VAULT_ID;
    sourceTreasuryAccountId: typeof STDBANK_BW_MAIDEN_SOURCE_TREASURY_ACCOUNT_ID;
    beneficiaryId: typeof STDBANK_BW_MAIDEN_BENEFICIARY_ID;
    amount: typeof STDBANK_BW_MAIDEN_AMOUNT;
    currency: 'ZAR';
    reference: typeof STDBANK_BW_MAIDEN_REFERENCE;
    debitEvidenceReference: string;
    creditEvidenceReference: string;
    bankReferenceOrUetr: string;
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
    config?: StdbankBwMaidenConfig;
    request?: StdbankBwMaidenRequest;
};
export declare function loadStdbankBwMaidenConfig(): StdbankBwMaidenConfig;
export declare function executeStdbankBwMaidenR7_7m(options: ExecuteOptions): Promise<StdbankBwMaidenR7_7mResult>;
export {};
//# sourceMappingURL=stdbankBwMaidenZar7777777Runbook.d.ts.map