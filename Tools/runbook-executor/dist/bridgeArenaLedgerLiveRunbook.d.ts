/**
 * RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001 — stage-evidence verifier.
 *
 * The spec (config/runbooks/RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001.yaml)
 * is PREPARED_NOT_DEPLOYED: seven stages (S01 migration → S07 handoff) each
 * behind an owner/CI/health/sign-off gate. This dispatcher verifies the
 * declared deployment artifacts are present in the image and evaluates sealed
 * per-stage evidence. It applies no migration, builds no image, and touches
 * no cluster — every stage action remains delegated to its declared gate.
 */
export declare const BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID = "RB-OMEGAFINAL-BRIDGE-ARENA-LEDGERLIVE-ROLLOUT-001";
export type BridgeStageResult = {
    stageId: string;
    gate: string;
    irreversible: boolean;
    status: 'PENDING' | 'EVIDENCED';
    detail: string;
    evidenceDigest?: string;
};
export type BridgeArenaLedgerLiveRunbookResult = {
    status: 'COMPLETED';
    message: string;
    runbookId: typeof BRIDGE_ARENA_LEDGERLIVE_ROLLOUT_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: true;
    executionStatus: 'STAGE_EVIDENCE_EVALUATED';
    artifacts: {
        path: string;
        present: boolean;
        sha256?: string;
        digestVerified?: boolean;
    }[];
    stages: BridgeStageResult[];
    evidencedStageCount: number;
    verdict: 'READY' | 'NOT_READY';
    appliesMigration: false;
    buildsImages: false;
    touchesCluster: false;
    openBlockers: string[];
};
export declare function executeBridgeArenaLedgerLiveRunbook(options: {
    parameters: Record<string, unknown>;
    correlationId: string;
}): BridgeArenaLedgerLiveRunbookResult;
//# sourceMappingURL=bridgeArenaLedgerLiveRunbook.d.ts.map