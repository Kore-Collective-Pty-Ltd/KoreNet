export declare const KORENET_CLOUD_M365_RUNBOOK_ID = "RB-KORENET-CLOUD-M365-SIGNIN-001";
export type KoreNetCloudM365Result = {
    status: string;
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchKoreNetCloudM365Runbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): KoreNetCloudM365Result;
//# sourceMappingURL=korenetCloudM365Runbook.d.ts.map