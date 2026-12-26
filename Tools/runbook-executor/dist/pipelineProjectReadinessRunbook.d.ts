export declare const PIPELINE_PROJECT_READINESS_ACTION = "VALIDATE_PIPELINE_PROJECT_READINESS";
export type PipelineProjectReadinessResult = {
    status: 'COMPLETED';
    message: string;
    runbookId: string;
    correlationId: string;
    executedAt: string;
    verificationOnly: true;
    stateChanged: false;
    moneyMoved: false;
    transmissionPerformed: false;
    executionStatus: 'READY_FOR_HUMAN_REVIEW' | 'BLOCKED_MISSING_EVIDENCE';
    manifestId: string;
    manifestVersion: string;
    manifestStatus: string;
    recordStatus: string;
    overallStatus: string;
    runtimeEvidenceId: string;
    evidenceCorrelationId: string;
    operationalEvidenceId: string | null;
    blockers: string[];
};
type ExecuteOptions = {
    runbookId: string;
    parameters: Record<string, unknown>;
    correlationId: string;
    manifestPath: string;
    evidencePath: string;
    operationalEvidencePath: string;
};
export declare function executePipelineProjectReadiness(options: ExecuteOptions): PipelineProjectReadinessResult;
export {};
//# sourceMappingURL=pipelineProjectReadinessRunbook.d.ts.map