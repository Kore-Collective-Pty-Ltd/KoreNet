export declare const KRN_VAULT_FUND_RUNBOOK_ID = "RB-KRN-VAULT-FUND-001";
export type VaultFundAllocationVerdict = {
    target: string;
    koreId: string;
    class: string;
    currency: string | null;
    ready: boolean;
    blockingReasons: string[];
};
export type VaultFundingInstruction = {
    status: 'PROPOSED_PENDING_EXTERNAL_EXECUTOR';
    executorContract: 'config/runbooks/treasury-funding-executor.contract.yaml';
    signed: false;
    signingRequirement: string;
    instructionHash: string;
    perAllocation: Array<{
        target: string;
        koreId: string;
        class: string;
        currency: string | null;
        amount: string | null;
    }>;
};
export type KoreVaultFundRunbookResult = {
    status: 'COMPLETED';
    message: string;
    runbookId: typeof KRN_VAULT_FUND_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: true;
    movementExecuted: false;
    fundsMoved: false;
    vaultsCreated: false;
    koreIdsMinted: false;
    executionStatus: 'VERIFIED_PENDING_TREASURY_ADAPTER';
    overallReady: boolean;
    allocations: VaultFundAllocationVerdict[];
    fundingInstruction?: VaultFundingInstruction;
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
};
export declare function executeKoreVaultFundVerification(options: ExecuteOptions): KoreVaultFundRunbookResult;
export {};
//# sourceMappingURL=koreVaultFundRunbook.d.ts.map