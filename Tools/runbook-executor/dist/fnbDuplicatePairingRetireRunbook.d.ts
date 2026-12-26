export declare const FNB_DUPLICATE_PAIRING_RETIRE_RUNBOOK_ID = "RB-FNB-DUPLICATE-PAIRING-RETIRE-001";
export type FnbDuplicatePairingRetireResult = {
    status: 'COMPLETED' | 'FAILED' | 'DRY_RUN';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchFnbDuplicatePairingRetireRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): FnbDuplicatePairingRetireResult;
//# sourceMappingURL=fnbDuplicatePairingRetireRunbook.d.ts.map