export declare const EXECUTOR_PNR_DNS_REPAIR_ID = "RB-EXECUTOR-PNR-DNS-REPAIR-001";
export declare const ORIGINAL_PNR_URL = "http://koreops-pnr.korenet.svc.cluster.local:8080";
export declare const ABSOLUTE_PNR_URL = "http://koreops-pnr.korenet.svc.cluster.local.:8080";
export declare function executorSpecSha256(spec: Record<string, unknown>): string;
export type ExecutorDnsPatch = {
    op: 'test' | 'replace';
    path: string;
    value: unknown;
};
export declare function prepareExecutorPnrDnsRepair(request: unknown, observedClusterUid: string, observedDeployment: unknown): {
    summary: {
        runbookId: string;
        correlationId: string;
        status: "PREPARED_NOT_EXECUTABLE";
        alreadyConfigured: boolean;
        context: string;
        namespace: string;
        deployment: string;
        specSha256: string;
        productionMutated: boolean;
        approvalVerified: boolean;
        preflightVerified: boolean;
        evidencePreservationVerified: boolean;
    };
    patch: ExecutorDnsPatch[];
};
//# sourceMappingURL=executorPnrDnsRepairPlan.d.ts.map