export declare const FX3_MAINTENANCE_PLAN_ID = "RB-GITHUB-RUNNER-FX3-MAINTENANCE-001";
export declare const FX3_HOST_ID = "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/CorneVM_group/providers/Microsoft.Compute/virtualMachines/RunnersGithub";
export declare const FX3_SERVICE = "actions.runner.Kore-Collective-Pty-Ltd.FX-3.service";
export declare const FX3_INSTALLATION = "/home/Corne/actions-runner-3";
export declare const FX3_PROPOSED_ACCOUNT = "korenet-ci-fx3";
export declare function fx3SnapshotSha256(snapshot: unknown): string;
export type Fx3PlanEvent = {
    correlationId: string;
    causationId: string;
    timestampUtc: string;
    eventType: 'runner.maintenance.plan';
    source: 'runbook-executor.fx3-review';
    severity: 'LOW' | 'HIGH';
    runbookId: typeof FX3_MAINTENANCE_PLAN_ID;
    status: 'BLOCKED' | 'REVIEW_REQUIRED';
    reason: string;
    executable: false;
    hostChangesPerformed: false;
    approvedAccount: null;
};
export type Fx3PlanPorts = {
    now: () => Date;
    publishAudit: (event: Fx3PlanEvent) => Promise<void>;
};
export declare function prepareFx3RunnerMaintenancePlan(correlationId: string, parameters: unknown, ports: Fx3PlanPorts): Promise<{
    event: Fx3PlanEvent;
    plan: null;
} | {
    event: Fx3PlanEvent;
    plan: {
        mode: "REVIEW_ONLY";
        runbookId: string;
        snapshotSha256: string;
        hostResourceId: string;
        runnerId: number;
        serviceUnit: string;
        baselineService: {
            user: "root";
            unit: "actions.runner.Kore-Collective-Pty-Ltd.FX-3.service";
            workingDirectory: "/home/Corne/actions-runner-3";
            effectiveUnitSha256: string;
            activeState: "active";
            fragmentPath: "/etc/systemd/system/actions.runner.Kore-Collective-Pty-Ltd.FX-3.service";
            fragmentSha256: string;
            dropInsInventoried: true;
        };
        labelsToPreserve: string[];
        proposedAccount: {
            name: string;
            sudo: boolean;
            uid: null;
            gid: null;
            home: null;
            approved: boolean;
        };
        ownershipReviewRoots: {
            path: string;
            uid: number;
            mode: string;
            role: "installation" | "work" | "temporary" | "toolCache";
            realPath: string;
            gid: number;
            shared: boolean;
            symlinkComponents: boolean;
            metadataComplete: boolean;
        }[];
        maintenance: {
            end: string;
            start: string;
        };
        operations: string[];
        rollback: {
            automatic: boolean;
            requiresApprovedExecutor: boolean;
            compareBeforeRestore: boolean;
            baselineUnitSha256: string;
            ownershipMetadata: {
                path: string;
                uid: number;
                mode: string;
                role: "installation" | "work" | "temporary" | "toolCache";
                realPath: string;
                gid: number;
                shared: boolean;
                symlinkComponents: boolean;
                metadataComplete: boolean;
            }[];
            conditions: string[];
        };
        acceptance: string[];
        unresolved: string[];
        executable: false;
        registered: false;
        executionApprovalCaptured: false;
    };
}>;
//# sourceMappingURL=fx3RunnerMaintenancePlan.d.ts.map