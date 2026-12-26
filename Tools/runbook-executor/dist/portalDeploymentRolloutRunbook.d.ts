export declare const KCM2_CARDPORTAL_ROLLOUT_RUNBOOK_ID = "RB-KCM2-CARDPORTAL-ROLLOUT-001";
export declare const KORETRADEX_PLATFORM_ROLLOUT_RUNBOOK_ID = "RB-KORETRADEX-PLATFORM-ROLLOUT-001";
export declare const CRM_PORTAL_ROLLOUT_RUNBOOK_ID = "RB-CRM-PORTAL-ROLLOUT-001";
export declare const OMEGAPRIME_API_ROLLOUT_RUNBOOK_ID = "RB-OMEGAPRIME-API-ROLLOUT-001";
export declare const OMEGAPRIME_WORKER_ROLLOUT_RUNBOOK_ID = "RB-OMEGAPRIME-WORKER-ROLLOUT-001";
export type PortalDeploymentRolloutResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export type PortalDeploymentCommandResult = {
    status: number | null;
    stdout: string;
    stderr: string;
};
export type PortalDeploymentKubectlRunner = (args: string[]) => PortalDeploymentCommandResult;
export type PortalDeploymentHttpRunner = (url: string) => PortalDeploymentCommandResult;
export type PortalDeploymentSleepRunner = (milliseconds: number) => void;
export declare function dispatchPortalDeploymentRolloutRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, kubectlRunner?: PortalDeploymentKubectlRunner, httpRunner?: PortalDeploymentHttpRunner, sleepRunner?: PortalDeploymentSleepRunner): PortalDeploymentRolloutResult;
export declare function dispatchPortalDeploymentRolloutRunbookAsync(correlationId: string, runbookId: string, parameters: Record<string, unknown>): Promise<PortalDeploymentRolloutResult>;
//# sourceMappingURL=portalDeploymentRolloutRunbook.d.ts.map