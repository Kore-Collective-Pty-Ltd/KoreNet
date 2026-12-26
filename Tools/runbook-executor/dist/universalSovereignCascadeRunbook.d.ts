import { type CascadeCompletionReceipt, type CascadeReceiptVerifier } from './cascadeCompletionReceipt';
export declare const UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID = "RB-UNIVERSAL-SOVEREIGN-CASCADE-001";
export type UniversalCascadeStage = {
    order: number;
    runbookId: string;
    name: string;
    tier: 0 | 1 | 2;
    requiresOwnApproval: boolean;
    stageType: 'BOOTSTRAP' | 'CONTROL' | 'VAULT' | 'RAIL' | 'VERIFY' | 'MASTER' | 'LIVE';
};
export type CascadeStageReceipt = CascadeCompletionReceipt;
export type UniversalSovereignCascadeResult = {
    status: 'COMPLETED';
    cascadeStatus: 'BLOCKED' | 'READY_FOR_NEXT_STAGE' | 'CASCADE_COMPLETE';
    runbookId: typeof UNIVERSAL_SOVEREIGN_CASCADE_RUNBOOK_ID;
    correlationId: string;
    evaluatedAt: string;
    childExecutionPerformed: false;
    stages: UniversalCascadeStage[];
    completedStageCount: number;
    nextStage: UniversalCascadeStage | null;
    blockers: string[];
};
type EvaluateOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
    receiptVerifier?: CascadeReceiptVerifier;
};
export declare function evaluateUniversalSovereignCascade(options: EvaluateOptions): Promise<UniversalSovereignCascadeResult>;
export {};
//# sourceMappingURL=universalSovereignCascadeRunbook.d.ts.map