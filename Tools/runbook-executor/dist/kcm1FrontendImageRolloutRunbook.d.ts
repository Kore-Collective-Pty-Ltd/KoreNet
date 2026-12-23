export declare const KCM1_FRONTEND_IMAGE_ROLLOUT_RUNBOOK_ID = "RB-KCM1-FRONTEND-IMAGE-ROLLOUT-002";
export type Kcm1FrontendImageRolloutResult = {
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
export type CommandRunner = (command: string, args: string[], timeout: number) => CommandResult;
export type SleepRunner = (milliseconds: number) => void;
export declare function dispatchKcm1FrontendImageRolloutRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>, runner?: CommandRunner, sleep?: SleepRunner): Kcm1FrontendImageRolloutResult;
export {};
//# sourceMappingURL=kcm1FrontendImageRolloutRunbook.d.ts.map