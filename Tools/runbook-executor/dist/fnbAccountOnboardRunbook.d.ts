export declare const FNB_ACCOUNT_ONBOARD_RUNBOOK_ID = "RB-FNB-ACCOUNT-ONBOARD-001";
export type FnbAccountOnboardResult = {
    status: 'COMPLETED' | 'FAILED' | 'DRY_RUN';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchFnbAccountOnboardRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): FnbAccountOnboardResult;
//# sourceMappingURL=fnbAccountOnboardRunbook.d.ts.map