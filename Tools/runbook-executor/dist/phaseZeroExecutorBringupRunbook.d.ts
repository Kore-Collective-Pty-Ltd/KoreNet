export declare const PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID = "RB-PHASE0-EXECUTOR-BRINGUP-001";
declare const TARGET_NAMESPACE = "korenet-copilot";
declare const TARGET_DEPLOYMENT = "mcp-runbook-executor";
declare const TARGET_CONTAINER = "mcp-runbook-executor";
export type PhaseZeroExecutorBringupResult = {
    status: 'COMPLETED';
    message: string;
    runbookId: typeof PHASE_ZERO_EXECUTOR_BRINGUP_RUNBOOK_ID;
    correlationId: string;
    timestampUtc: string;
    eventType: 'PHASE_ZERO_EXECUTOR_DEPLOYMENT_ATTESTED';
    verificationOnly: true;
    executionStatus: 'ATTESTED_EXISTING_DEPLOYMENT';
    sourceSha: string;
    buildWorkflowRunId: string;
    rolloutWorkflowRunId: string;
    deployment: {
        namespace: typeof TARGET_NAMESPACE;
        name: typeof TARGET_DEPLOYMENT;
        container: typeof TARGET_CONTAINER;
        image: string;
        generation: number;
        observedGeneration: number;
        desiredReplicas: number;
        updatedReplicas: number;
        readyReplicas: number;
        availableReplicas: number;
    };
    deploymentChanged: false;
    paymentOrSettlementTriggered: false;
    movementExecuted: false;
};
export type PhaseZeroExecutorBringupOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
    deploymentSnapshot: unknown;
};
export declare function attestPhaseZeroExecutorBringup(options: PhaseZeroExecutorBringupOptions): PhaseZeroExecutorBringupResult;
export {};
//# sourceMappingURL=phaseZeroExecutorBringupRunbook.d.ts.map