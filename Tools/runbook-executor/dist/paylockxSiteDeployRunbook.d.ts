export declare const PAYLOCKX_SITE_DEPLOY_RUNBOOK_ID = "RB-PAYLOCKX-SITE-DEPLOY-001";
export type PayLockXSiteDeployResult = {
    status: string;
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchPayLockXSiteDeployRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): PayLockXSiteDeployResult;
//# sourceMappingURL=paylockxSiteDeployRunbook.d.ts.map