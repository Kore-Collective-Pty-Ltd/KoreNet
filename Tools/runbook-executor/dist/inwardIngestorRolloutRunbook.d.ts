export declare const INWARD_INGESTOR_ROLLOUT_RUNBOOK_ID = "RB-INWARD-CONFIRMATION-INGESTOR-ROLLOUT-001";
export interface InwardRolloutDependencies {
    kubectl(args: string[]): Promise<string>;
    http(url: string, method: 'GET' | 'POST', correlationId: string): Promise<{
        status: number;
        body: string;
    }>;
}
export interface InwardRolloutResult {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
}
export declare function inwardIngestorConnectionArgs(environment?: NodeJS.ProcessEnv, readNamespace?: () => string): string[];
export declare function inwardDeploymentSpecSha256(spec: unknown): string;
export declare function dispatchInwardIngestorRolloutRunbook(correlationId: string, runbookId: string, input: Record<string, unknown>, dependencies?: InwardRolloutDependencies): Promise<InwardRolloutResult>;
//# sourceMappingURL=inwardIngestorRolloutRunbook.d.ts.map