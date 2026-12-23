export declare const KORS_PREREQUISITE_REPAIR_RUNBOOK_ID = "RB-KORS-PREREQUISITE-REPAIR-001";
export declare const repairTargets: readonly [readonly ["energy-credits", "energy-credits"], readonly ["korenet-akskoreneet-security", "security"], readonly ["korenet-akskoreneet-smartcity", "smartcity"], readonly ["korenet-akskoreneet-visibility-engine-sa", "visibility-engine-sa"]];
export type RepairDependencies = {
    kubectl: (args: string[], input?: string) => Promise<string>;
    readServiceBus: () => Promise<string>;
    validateCredentials: (graph: string[], connectionString: string, expectedNamespace: string) => Promise<void>;
};
export type PrerequisiteRepairResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function repairKubectlConnectionArgs(environment?: NodeJS.ProcessEnv, readNamespace?: () => string): string[];
export declare const validateRepairCredentials: RepairDependencies['validateCredentials'];
export declare function dispatchKorsPrerequisiteRepairRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, dependencies?: RepairDependencies): Promise<PrerequisiteRepairResult>;
//# sourceMappingURL=korsPrerequisiteRepairRunbook.d.ts.map