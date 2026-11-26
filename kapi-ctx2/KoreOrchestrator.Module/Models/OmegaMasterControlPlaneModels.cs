namespace KoreOrchestrator.Module.Models;

public enum OmegaOrchestrationStage
{
    Observe,
    Identify,
    Authenticate,
    Validate,
    Correlate,
    AssessRisk,
    ResolvePolicy,
    Authorize,
    CheckQuorum,
    Execute,
    Verify,
    ConfirmExternally,
    Reconcile,
    SealEvidence,
    UpdateState,
    PublishEvent,
    Monitor,
    Learn
}

public enum OmegaSettlementTruthState
{
    NotVisible,
    Visible,
    Dependable,
    Available,
    Spendable
}

public enum OmegaEvidenceSource
{
    InternalSystem,
    ExternalFinancialSystem,
    LegalComplianceAuthority,
    CryptographicVerifier,
    InfrastructureControlPlane,
    GovernanceAuthority,
    ReconciliationEngine,
    EvidenceStore
}

public sealed record OmegaStageEvidence(
    OmegaOrchestrationStage Stage,
    bool Passed,
    string EvidenceReference,
    DateTimeOffset TimestampUtc,
    OmegaEvidenceSource Source,
    string SourceAuthority,
    string EvidenceHash,
    bool IndependentlyVerified);

public sealed record OmegaOperationRequest(
    string CommandId,
    string CorrelationId,
    string CausationId,
    string ActorId,
    DateTimeOffset TimestampUtc,
    string PolicyVersion,
    string AuthorizationReference,
    string RawPayload,
    OmegaSettlementTruthState RequestedTruthState,
    IReadOnlyList<OmegaStageEvidence> StageEvidence,
    string TenantId);

public sealed record OmegaOperationResult(
    bool Accepted,
    string Decision,
    string DecisionReason,
    string PayloadHash,
    string AuditId,
    OmegaSettlementTruthState TruthState,
    OmegaOrchestrationStage? FailedStage,
    IReadOnlyList<OmegaOrchestrationStage> CompletedStages);

public sealed record OmegaControlPlaneReceipt(
    string EventId,
    DateTimeOffset PublishedAtUtc,
    IReadOnlyList<ControlPlaneEvents.Models.OmegaControlPlaneNodeReceipt> Nodes,
    OmegaOperationResult Result);