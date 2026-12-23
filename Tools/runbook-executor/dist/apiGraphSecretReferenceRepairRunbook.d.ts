export declare const API_GRAPH_SECRET_REFERENCE_REPAIR_RUNBOOK_ID = "RB-KORENET-API-GRAPH-SECRET-REFERENCES-REPAIR-001";
export type ApiGraphSecretReferenceRepairResult = {
    status: string;
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function graphReferencesMatch(document: unknown): boolean;
export declare function dispatchApiGraphSecretReferenceRepairRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): ApiGraphSecretReferenceRepairResult;
//# sourceMappingURL=apiGraphSecretReferenceRepairRunbook.d.ts.map