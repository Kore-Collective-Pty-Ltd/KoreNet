export declare const FX3_HOST = "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/CorneVM_group/providers/Microsoft.Compute/virtualMachines/RunnersGithub";
export declare const FX3_UNIT = "actions.runner.Kore-Collective-Pty-Ltd.FX-3.service";
export declare function prepareFx3Maintenance(input: unknown, evidence: unknown, now?: number): {
    correlationId: string;
    hostResourceId: string;
    runnerName: string;
    unit: string;
    expectedSnapshotSha256: string;
    serviceChange: {
        before: {
            group: string;
            user: "root";
            unit: "actions.runner.Kore-Collective-Pty-Ltd.FX-3.service";
            workingDirectory: "/home/Corne/actions-runner-3";
            effectiveUnitSha256: string;
            restartPolicy: string;
            activeState: "active";
        };
        after: {
            user: string;
            group: string;
            effectiveUnitSha256: null;
            unit: "actions.runner.Kore-Collective-Pty-Ltd.FX-3.service";
            workingDirectory: "/home/Corne/actions-runner-3";
            restartPolicy: string;
            activeState: "active";
        };
    };
    ownership: {
        path: string;
        before: {
            uid: number;
            gid: number;
            mode: number;
            aclSha256: string;
        };
        after: {
            uid: number;
            gid: number;
            mode: number;
            aclSha256: string;
        };
        recursive: false;
    }[];
    executionAuthorized: false;
    createsAccount: false;
    startsHostCommands: false;
    rollback: {
        requiresStoppedAndDrainedRunner: boolean;
        requiresCurrentStateHashMatch: boolean;
        restoresOnlyRecordedOwnershipAndUnit: boolean;
        recursiveOwnershipChanges: boolean;
    };
    requiredExecutionChecks: string[];
};
export declare function verifyFx3RollbackState(current: unknown, expectedAppliedStateSha256: string): {
    matches: true;
    executionAuthorized: false;
};
//# sourceMappingURL=fx3RunnerMaintenance.d.ts.map