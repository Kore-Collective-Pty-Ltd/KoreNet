export declare const ALL_ACCOUNT_UNIFICATION_ORCHESTRATOR_RUNBOOK_ID = "RB-ALL-ACCOUNT-UNIFICATION-ORCHESTRATOR-001";
export type AllAccountUnificationResult = {
    status: 'COMPLETED' | 'FAILED' | 'DRY_RUN';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchAllAccountUnificationOrchestratorRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): Promise<AllAccountUnificationResult>;
//# sourceMappingURL=allAccountUnificationOrchestratorRunbook.d.ts.map