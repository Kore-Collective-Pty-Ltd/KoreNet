export declare const API_DEPLOYMENT_ROLLOUT_RUNBOOK_ID = "RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03";
export type ApiDeploymentRolloutResult = {
    status: string;
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function readyPodAttestsImage(document: unknown, image: string, containerName?: string): boolean;
export declare function dispatchApiDeploymentRolloutRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): ApiDeploymentRolloutResult;
//# sourceMappingURL=apiDeploymentRolloutRunbook.d.ts.map