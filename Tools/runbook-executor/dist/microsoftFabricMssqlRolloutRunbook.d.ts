export declare const MICROSOFT_FABRIC_MSSQL_ROLLOUT_RUNBOOK_ID = "RB-MICROSOFT-FABRIC-MSSQL-ROLLOUT-001";
export type FabricRolloutResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
type CommandResult = {
    status: number | null;
    stdout: string;
    stderr: string;
};
export type FabricKubectlRunner = (args: string[]) => CommandResult;
export type FabricHttpRunner = (url: string) => CommandResult;
export declare function dispatchMicrosoftFabricMssqlRolloutRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, kubectlRunner?: FabricKubectlRunner, httpRunner?: FabricHttpRunner): FabricRolloutResult;
export {};
//# sourceMappingURL=microsoftFabricMssqlRolloutRunbook.d.ts.map