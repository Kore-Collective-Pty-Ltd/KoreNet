export declare const PLATFORM_ROLLOUT_RUNBOOK_ID = "RB-PLATFORM-ROLLOUT-001";
export type PlatformRolloutResult = {
    status: string;
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchPlatformRolloutRunbook(correlationId: string, runbookId: string, parameters: Record<string, unknown>): PlatformRolloutResult;
//# sourceMappingURL=platformRolloutRunbook.d.ts.map