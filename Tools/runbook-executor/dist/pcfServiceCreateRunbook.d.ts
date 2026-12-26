export declare const PCF_SERVICE_CREATE_RUNBOOK_ID = "RB-PCF-SERVICE-CREATE-001";
export type PcfServiceCreateResult = {
    status: string;
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchPcfServiceCreateRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): PcfServiceCreateResult;
//# sourceMappingURL=pcfServiceCreateRunbook.d.ts.map