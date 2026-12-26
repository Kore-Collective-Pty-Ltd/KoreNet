export declare const KCM1_FRONTEND_DEPLOY_RUNBOOK_ID = "RB-KCM1-FRONTEND-DEPLOY-001";
export type RunbookDispatchResult = {
    status: string;
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
type CommandResult = {
    status: number | null;
    stdout: string;
    stderr: string;
};
export type KubectlRunner = (args: string[]) => CommandResult;
export type HttpRunner = (url: string) => CommandResult;
export type SleepRunner = (milliseconds: number) => void;
export declare function dispatchKcm1FrontendDeployRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, runner?: KubectlRunner, http?: HttpRunner, sleep?: SleepRunner): RunbookDispatchResult;
export {};
//# sourceMappingURL=kcm1FrontendDeployRunbook.d.ts.map