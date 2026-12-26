export declare const CARDPORTAL_ORPHAN_HPA_RUNBOOK_ID = "RB-CARDPORTAL-ORPHAN-HPA-CLEANUP-001";
type Result = {
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchCardportalOrphanHpaRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): Result;
export {};
//# sourceMappingURL=cardportalOrphanHpaRunbook.d.ts.map