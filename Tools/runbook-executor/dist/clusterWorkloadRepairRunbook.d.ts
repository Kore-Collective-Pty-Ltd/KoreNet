export declare const CLUSTER_WORKLOAD_REPAIR_RUNBOOK_ID = "RB-CLUSTER-WORKLOAD-REPAIR-RESYNC-V1";
export declare const SA_BANKING_MODULE_IMAGE_RESTORE_RUNBOOK_ID = "RB-SA-BANKING-MODULE-IMAGE-RESTORE-001";
export declare const SA_IMAGE_RESTORE_WAVE_RUNBOOK_ID = "RB-SA-IMAGE-RESTORE-WAVE-001";
export declare const SA_CRYPTOHOST_IMAGEPULLSECRET_RUNBOOK_ID = "RB-SA-CRYPTOHOST-IMAGEPULLSECRET-001";
export declare const OMEGA_ENGINE_IMAGE_ROLLOUT_RUNBOOK_ID = "RB-OMEGA-ENGINE-IMAGE-ROLLOUT-001";
export declare function executorClusterConnectionArgs(kubeContext: string, environment?: NodeJS.ProcessEnv, readNamespace?: () => string): string[];
export type ClusterRepairResult = {
    status: string;
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchClusterWorkloadRepairRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>): ClusterRepairResult;
//# sourceMappingURL=clusterWorkloadRepairRunbook.d.ts.map