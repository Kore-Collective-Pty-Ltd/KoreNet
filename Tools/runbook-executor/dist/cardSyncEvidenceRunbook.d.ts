export declare const CARD_SYNC_EVIDENCE_RUNBOOK_ID = "RB-CARD-SYNC-EVIDENCE-001";
export type CardSyncTargetVerdict = {
    cardExternalId: string;
    programCode: string | null;
    scheme: string | null;
    lifecycleStatus: string | null;
    bindingState: string | null;
    walletProvider: string;
    deviceType: string;
    alreadyMirrored: boolean;
    ready: boolean;
    blockingReasons: string[];
};
export type CardSyncInstruction = {
    status: 'PROPOSED_PENDING_CARD_ISSUANCE_ADAPTER';
    fabricEndpoint: string;
    fabricService: string;
    signed: false;
    signingRequirement: string;
    instructionHash: string;
    perTarget: Array<{
        cardExternalId: string;
        walletProvider: string;
        deviceType: string;
        lickPayloadToSign: string;
    }>;
};
export type CardSyncEvidenceRunbookResult = {
    status: 'COMPLETED';
    message: string;
    runbookId: typeof CARD_SYNC_EVIDENCE_RUNBOOK_ID;
    correlationId: string;
    executedAt: string;
    verificationOnly: true;
    mirrorsCreated: false;
    mirrorGroupAssigned: false;
    evidenceBundleWritten: false;
    lickSignaturesMinted: false;
    executionStatus: 'VERIFIED_PENDING_CARD_ISSUANCE_ADAPTER';
    synchronizationVerified: false;
    overallReady: boolean;
    targets: CardSyncTargetVerdict[];
    syncInstruction?: CardSyncInstruction;
};
type ExecuteOptions = {
    parameters: Record<string, unknown>;
    correlationId: string;
};
export declare function executeCardSyncEvidenceVerification(options: ExecuteOptions): CardSyncEvidenceRunbookResult;
export {};
//# sourceMappingURL=cardSyncEvidenceRunbook.d.ts.map