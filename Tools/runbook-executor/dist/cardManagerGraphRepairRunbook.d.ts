export declare const CARD_MANAGER_GRAPH_REPAIR_RUNBOOK_ID = "RB-CARD-MANAGER-GRAPH-REPAIR-001";
export type CardManagerRepairDependencies = {
    run: (args: string[], input?: string) => Promise<string>;
    persist: (correlationId: string, evidence: Record<string, unknown>) => Promise<void>;
};
export declare function cardManagerConnectionArgs(environment?: NodeJS.ProcessEnv, readNamespace?: () => Promise<string>): Promise<string[]>;
export declare function runCardManagerKubectl(args: string[], input?: string): Promise<string>;
export declare function dispatchCardManagerGraphRepairRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, dependencies?: CardManagerRepairDependencies): Promise<{
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
}>;
//# sourceMappingURL=cardManagerGraphRepairRunbook.d.ts.map