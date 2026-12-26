export declare function loadFnbWorkerPreflight(env: NodeJS.ProcessEnv): {
    fetchImpl: typeof fetch;
    pnrPreflightUrl?: string;
    pnrPreflightToken?: string;
    pnrPreflightDisabled?: boolean;
    statusPath?: string;
    timeoutMs?: number;
};
export declare function readFnbWorkerApprovalPacket(): Promise<{
    runbookId: "RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001";
    correlationId: string;
    parameters: Record<string, unknown>;
    confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: RB-FNB-LEDGER-SYNC-WORKER-ROLLOUT-001";
    approvalEnvelope: {
        runbookId: string;
        correlationId: string;
        algorithm: "RS256";
        signature: string;
        authorityId: string;
        version: 1;
        authorityRole: string;
        sourceChannel: string;
        parametersSha256: string;
        nonce: string;
        issuedAt: string;
        expiresAt: string;
    };
}>;
export declare function runFnbWorkerLocalRunner(env?: NodeJS.ProcessEnv): Promise<number>;
//# sourceMappingURL=fnbWorkerLocalRunner.d.ts.map