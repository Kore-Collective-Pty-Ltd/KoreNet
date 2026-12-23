export declare const FNB_BW_MAIDEN_CHEQUE_PAIR_SYNC_RUNBOOK_ID = "RB-FNB-BW-MAIDEN-CHEQUE-PAIR-SYNC-001";
export type FnbBwMaidenChequePairSyncResult = {
    status: 'COMPLETED' | 'FAILED' | 'DRY_RUN';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchFnbBwMaidenChequePairSyncRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): FnbBwMaidenChequePairSyncResult;
//# sourceMappingURL=fnbBwMaidenChequePairSyncRunbook.d.ts.map