export declare const MLG_IOLTA_WF_ACH_RUNBOOK_ID = "RB-MLG-IOLTA-WF-ONUS-ACH-USD777777-001";
export declare const MLG_IOLTA_WF_SOURCE_VAULT_ID = "WELLSFARGO-INST-100B";
export declare const MLG_IOLTA_WF_SOURCE_ACCOUNT_ID = "SOV-WFBIUS6S-4942680135";
export declare const MLG_IOLTA_WF_ORDERING_CUSTOMER = "Kore Collective Pty Ltd";
export declare const MLG_IOLTA_WF_BENEFICIARY_VAULT_ID = "WFBIUS6S_MLG_IOLTA_TRUST";
export declare const MLG_IOLTA_WF_BENEFICIARY_NAME = "Media Law Group Inc IOLTA Attorney Trust Account";
export declare const MLG_IOLTA_WF_BENEFICIARY_ACCOUNT_SUFFIX = "8850";
export declare const MLG_IOLTA_WF_ACH_ROUTING = "125008547";
export declare const MLG_IOLTA_WF_AMOUNT = "777777.77";
export declare const MLG_IOLTA_WF_CURRENCY = "USD";
export declare const MLG_IOLTA_WF_REFERENCE = "KORE COLLECTIVE LEGAL FEES AND PROPERTY";
export declare const MLG_IOLTA_WF_SETTLEMENT_SPEED = "STANDARD";
export declare const MLG_IOLTA_WF_DEFAULT_ENDPOINT_PATH = "api/wells-fargo-ach/vault-to-account";
export type MlgIoltaWfAchConfig = {
    apiBaseUrl: string;
    endpointPath: string;
    apiToken?: string;
    allowedHosts: string[];
    timeoutMs: number;
    jwtSecretFile: string;
};
export type MlgIoltaWfAchRequest = (url: URL, init: RequestInit) => Promise<{
    status: number;
    body: string;
}>;
export type MlgIoltaWfAchResult = {
    status: 'SUBMITTED';
    runbookId: typeof MLG_IOLTA_WF_ACH_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: false;
    movementExecuted: true;
    bankInstructionSent: true;
    executionStatus: 'SUBMITTED';
    sourceVaultId: typeof MLG_IOLTA_WF_SOURCE_VAULT_ID;
    orderingCustomer: typeof MLG_IOLTA_WF_ORDERING_CUSTOMER;
    beneficiaryName: typeof MLG_IOLTA_WF_BENEFICIARY_NAME;
    amount: typeof MLG_IOLTA_WF_AMOUNT;
    currency: typeof MLG_IOLTA_WF_CURRENCY;
    settlementSpeed: typeof MLG_IOLTA_WF_SETTLEMENT_SPEED;
    paymentId: string;
    traceNumber: string;
    escrowId: string;
    bankStatus: string;
    operationKoreId: string;
    creditFinal: false;
    returnWindowDays: 5;
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
    config?: MlgIoltaWfAchConfig;
    request?: MlgIoltaWfAchRequest;
};
export declare function loadMlgIoltaWfAchConfig(): MlgIoltaWfAchConfig;
export declare function executeMlgIoltaWfAch(options: ExecuteOptions): Promise<MlgIoltaWfAchResult>;
export {};
//# sourceMappingURL=mlgIoltaWfAchRunbook.d.ts.map