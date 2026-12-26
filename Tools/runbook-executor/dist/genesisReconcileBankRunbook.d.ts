export declare const GENESIS_RECONCILE_BANK_RUNBOOK_ID = "RB-GENESIS-RECONCILE-BANK-001";
export type GenesisReconcileBankResult = {
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchGenesisReconcileBankRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): Promise<GenesisReconcileBankResult>;
//# sourceMappingURL=genesisReconcileBankRunbook.d.ts.map