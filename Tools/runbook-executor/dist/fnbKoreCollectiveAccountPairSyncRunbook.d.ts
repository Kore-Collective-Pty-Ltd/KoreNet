export declare const FNB_KORE_COLLECTIVE_ACCOUNT_PAIR_SYNC_RUNBOOK_ID = "RB-FNB-KORE-COLLECTIVE-ACCOUNT-PAIR-SYNC-001";
export type FnbAccountPairSyncResult = {
    status: 'COMPLETED' | 'FAILED' | 'DRY_RUN';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchFnbKoreCollectiveAccountPairSyncRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): FnbAccountPairSyncResult;
//# sourceMappingURL=fnbKoreCollectiveAccountPairSyncRunbook.d.ts.map