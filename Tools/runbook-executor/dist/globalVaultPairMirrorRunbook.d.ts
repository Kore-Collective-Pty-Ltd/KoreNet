export declare const GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID = "RB-GLOBAL-VAULT-PAIR-MIRROR-001";
export type VaultPairMirrorTarget = {
    vaultId: string;
    bankAccountId: string;
    epochId: string;
    currency: string;
    bankBalanceMinor: string;
    bankBalanceAsOf: string;
};
export type GlobalVaultPairMirrorRunbookResult = {
    status: 'COMPLETED';
    runbookId: typeof GLOBAL_VAULT_PAIR_MIRROR_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    executionStatus: 'PAIR_MIRROR_PLAN_VALIDATED' | 'BLOCKED_MISSING_CREDENTIALED_PAIR_ADAPTER' | 'BLOCKED_MISSING_CREDENTIALED_MIRROR_ADAPTER';
    inventory: {
        path: string;
        sha256: string;
        targetCount: number;
    };
    targets: VaultPairMirrorTarget[];
    planSha256: string;
    pairingsWritten: false;
    mirrorsWritten: false;
    fundsReleased: false;
    pairingsDissolved: false;
    paymentOrSettlementTriggered: false;
    blockers: string[];
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
};
export declare function executeGlobalVaultPairMirrorRunbook(options: ExecuteOptions): GlobalVaultPairMirrorRunbookResult;
export {};
//# sourceMappingURL=globalVaultPairMirrorRunbook.d.ts.map