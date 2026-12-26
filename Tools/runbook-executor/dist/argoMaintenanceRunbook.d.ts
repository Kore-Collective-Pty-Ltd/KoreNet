export declare const ARGO_MAINTENANCE_RUNBOOK_ID = "RB-KORS-ARGO-MAINTENANCE-001";
export declare const maintenanceResources: {
    readonly application: "korenet-akskoreneet";
    readonly applicationSet: "korenet-umbrella-multicluster";
    readonly state: "kors-argo-maintenance-state";
};
export type MaintenanceDependencies = {
    run: (args: string[], input?: string) => string;
    now: () => Date;
};
export type MaintenanceResult = {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number;
    stdoutTail: string;
    stderrTail: string;
};
export declare function dispatchArgoMaintenanceRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, dependencies?: MaintenanceDependencies): MaintenanceResult;
//# sourceMappingURL=argoMaintenanceRunbook.d.ts.map