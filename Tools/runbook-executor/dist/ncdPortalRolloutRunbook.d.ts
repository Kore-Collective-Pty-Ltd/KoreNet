export declare const NCD_PORTAL_ROLLOUT_RUNBOOK_ID = "RB-NCD-PORTAL-STATEFULSET-ROLLOUT-001";
export type NcdPortalRolloutResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export type NcdPortalCommandResult = {
    status: number | null;
    stdout: string;
    stderr: string;
};
export type NcdPortalKubectlRunner = (args: string[]) => NcdPortalCommandResult;
export type NcdPortalHttpRunner = (url: string) => NcdPortalCommandResult;
export declare function dispatchNcdPortalRolloutRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, kubectlRunner?: NcdPortalKubectlRunner, httpRunner?: NcdPortalHttpRunner): NcdPortalRolloutResult;
//# sourceMappingURL=ncdPortalRolloutRunbook.d.ts.map