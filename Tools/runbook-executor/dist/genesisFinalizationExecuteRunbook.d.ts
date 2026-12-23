export declare const GENESIS_FINALIZATION_EXECUTE_RUNBOOK_ID = "RB-GENESIS-FINALIZATION-EXECUTE-001";
export type GenesisFinalizationExecuteResult = {
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchGenesisFinalizationExecuteRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): Promise<GenesisFinalizationExecuteResult>;
//# sourceMappingURL=genesisFinalizationExecuteRunbook.d.ts.map