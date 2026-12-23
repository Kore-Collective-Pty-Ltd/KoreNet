/**
 * RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001 — in-process phase-evidence verifier.
 *
 * The spec (config/runbooks/RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001.yaml) is
 * BLOCKED_PENDING_PREREQUISITES: 8 phases with measurable gates (source build,
 * 38/38 Workload Identity, RBAC, immutable digests, central + 6 regional
 * storage/node groups, 77/77 validators, global audit). This dispatcher
 * evaluates sealed stage evidence and the declared allocation manifests —
 * it deploys nothing, creates no identities, and binds no keys.
 */
export declare const UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID = "RB-UNIVERSAL-NODE-MESH-OMEGAFINAL-001";
export type MeshPhaseStatus = 'PENDING' | 'EVIDENCED';
export type MeshPhaseResult = {
    order: number;
    name: string;
    gate: string;
    status: MeshPhaseStatus;
    detail: string;
    evidenceDigest?: string;
};
export type UniversalNodeMeshRunbookResult = {
    status: 'COMPLETED';
    message: string;
    runbookId: typeof UNIVERSAL_NODE_MESH_OMEGAFINAL_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: true;
    executionStatus: 'MESH_PHASE_EVIDENCE_EVALUATED';
    allocation: {
        validatorManifest: {
            path: string;
            present: boolean;
            sha256?: string;
            digestVerified?: boolean;
            detail: string;
        };
        coreManifest: {
            path: string;
            present: boolean;
            sha256?: string;
            digestVerified?: boolean;
            detail: string;
        };
    };
    phases: MeshPhaseResult[];
    evidencedPhaseCount: number;
    verdict: 'READY' | 'NOT_READY';
    performsDeployment: false;
    provisionsIdentity: false;
    bindsKeys: false;
    blockers: string[];
};
export declare function executeUniversalNodeMeshOmegaFinalRunbook(options: {
    parameters: Record<string, unknown>;
    correlationId: string;
}): UniversalNodeMeshRunbookResult;
//# sourceMappingURL=universalNodeMeshOmegaFinalRunbook.d.ts.map