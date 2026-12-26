export declare const FASTAPI_AUTONOMY_OMEGAFINAL_ROLLOUT_RUNBOOK_ID = "RB-FASTAPI-AUTONOMY-OMEGAFINAL-ROLLOUT-001";
export declare const MCP_GOLIVE_SCOPE_ROLLOUT_RUNBOOK_ID = "RB-MCP-GOLIVE-SCOPE-ROLLOUT-001";
export declare const MCP_GITHUB_ROLLOUT_RUNBOOK_ID = "RB-MCP-GITHUB-ROLLOUT-001";
export declare const MCP_BOB_ROLLOUT_RUNBOOK_ID = "RB-MCP-BOB-ROLLOUT-001";
export declare const MCP_SETTLEMENT_ROLLOUT_RUNBOOK_ID = "RB-MCP-SETTLEMENT-ROLLOUT-001";
export declare const WATCHDOG_ROLLOUT_RUNBOOK_ID = "RB-WATCHDOG-ROLLOUT-001";
export declare const POSTING_ROLLOUT_RUNBOOK_ID = "RB-POSTING-ROLLOUT-001";
export declare const MCP_CONTROL_PLANE_ROLLOUT_RUNBOOK_ID = "RB-MCP-CONTROL-PLANE-ROLLOUT-001";
export declare const MCP_TREASURY_OPS_ROLLOUT_RUNBOOK_ID = "RB-MCP-TREASURY-OPS-ROLLOUT-001";
export declare const WISE_PORTAL_ROLLOUT_RUNBOOK_ID = "RB-WISE-PORTAL-ROLLOUT-001";
export declare const KORENET_NS_FASTAPI_ROLLOUT_RUNBOOK_ID = "RB-KORENET-NS-FASTAPI-ROLLOUT-001";
export declare const KORENET_API_ROLLOUT_RUNBOOK_ID = "RB-KORENET-API-ROLLOUT-001";
export declare const KORENET_AKSKORNEET_WISE_ROLLOUT_RUNBOOK_ID = "RB-KORENET-AKSKORNEET-WISE-ROLLOUT-001";
export type OmegaFinalRolloutResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
    rollback?: 'VERIFIED' | 'FAILED' | 'NOT_ATTEMPTED';
};
export type CommandResult = {
    status: number | null;
    stdout: string;
    stderr: string;
};
export type KubectlRunner = (args: string[]) => CommandResult;
export type HttpRunner = (url: string) => CommandResult;
type RolloutDefinition = {
    runbookId: string;
    requestedAction: string;
    namespace: string;
    deployment: string;
    container: string;
    context?: string;
    podSelector?: string;
    verifyPodImages?: boolean;
    imagePattern: RegExp;
    verificationUrl: string;
    verify: (body: string) => string | null;
    configMap?: {
        name: string;
        key: string;
        value: string;
    };
};
export declare const bobReadinessRunner: HttpRunner;
export declare function readyPodAttestsImage(document: unknown, definition: Pick<RolloutDefinition, 'container'>, image: string): boolean;
export declare function dispatchOmegaFinalRolloutRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, kubectl?: KubectlRunner, http?: HttpRunner): OmegaFinalRolloutResult;
export {};
//# sourceMappingURL=omegaFinalRolloutRunbook.d.ts.map