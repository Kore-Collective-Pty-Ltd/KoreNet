using Common.Fabric.ALIE.Models;
using Common.Fabric.ALIE.Proto.V1;

namespace Common.Fabric.ALIE.Interfaces;

// These interfaces follow alie.v1.proto, which is the published contract and is kept
// semantically aligned with alie-spec/openapi/alie.openapi.v1.yaml. Where a method has no
// corresponding rpc it is marked internal-only: the engine needs it, but the wire contract
// deliberately does not expose it (decisions and audit entries are produced by the engine,
// never by a caller).

public interface IAlieObjectiveService
{
    Task<Objective> CreateObjectiveAsync(CreateObjectiveRequest request, CancellationToken ct = default);
    Task<Objective?> GetObjectiveAsync(GetObjectiveRequest request, CancellationToken ct = default);
    Task<Objective> UpdateObjectiveAsync(UpdateObjectiveRequest request, CancellationToken ct = default);
    Task<Objective> ArchiveObjectiveAsync(ArchiveObjectiveRequest request, CancellationToken ct = default);
    Task<ObjectiveListResponse> ListObjectivesAsync(ListObjectivesRequest request, CancellationToken ct = default);

    /// <summary>
    /// Internal-only: the state machine defines activate/suspend/resume but neither alie.v1.proto
    /// nor the OpenAPI exposes them, so ACTIVE and SUSPENDED are reachable only from the engine.
    /// </summary>
    Task<Objective> TransitionStatusAsync(string objectiveId, ObjectiveStatus target, string actor, CancellationToken ct = default);
}

public interface IAliePolicyService
{
    Task<Policy> CreatePolicyAsync(CreatePolicyRequest request, CancellationToken ct = default);
    Task<Policy?> GetPolicyAsync(GetPolicyRequest request, CancellationToken ct = default);
    Task<Policy> ActivatePolicyAsync(ActivatePolicyRequest request, CancellationToken ct = default);
    Task<PolicyListResponse> ListPoliciesAsync(ListPoliciesRequest request, CancellationToken ct = default);
}

public interface IAlieDecisionService
{
    Task<Decision?> GetDecisionAsync(GetDecisionRequest request, CancellationToken ct = default);
    Task<DecisionListResponse> ListDecisionsAsync(ListDecisionsRequest request, CancellationToken ct = default);

    /// <summary>Internal-only: the engine records decisions; there is no rpc to create one.</summary>
    Task<Decision> RecordDecisionAsync(Decision decision, CancellationToken ct = default);
}

public interface IAlieApprovalService
{
    Task<ApprovalListResponse> ListPendingApprovalsAsync(ListPendingApprovalsRequest request, CancellationToken ct = default);
    Task<Approval> SubmitApprovalAsync(SubmitApprovalRequest request, string approver, string role, CancellationToken ct = default);

    /// <summary>Internal-only: raised when the PEP returns a require_human_approval obligation.</summary>
    Task<Approval> RequestApprovalAsync(string targetType, string targetId, CancellationToken ct = default);
}

public interface IAliePepService
{
    Task<PEPAuthorizationResponse> AuthorizeAsync(PEPAuthorizationRequest request, CancellationToken ct = default);

    /// <summary>
    /// Internal-only: execution submission calls this to prove an attestation is live, matches the
    /// action, and is inside its 60-second TTL. Returns null when the token is unknown or expired.
    /// </summary>
    Task<AlieAttestation?> ValidateAttestationAsync(string attestationToken, string objectiveId, CancellationToken ct = default);
}

public interface IAlieExecutionService
{
    Task<Execution> SubmitExecutionAsync(SubmitExecutionRequest request, CancellationToken ct = default);
    Task<Execution?> GetExecutionAsync(GetExecutionRequest request, CancellationToken ct = default);
    Task<Execution> CancelExecutionAsync(CancelExecutionRequest request, CancellationToken ct = default);
    Task<ExecutionListResponse> ListExecutionsAsync(ListExecutionsRequest request, CancellationToken ct = default);

    /// <summary>Internal-only: used by objective archival, which is refused while any execution is live.</summary>
    Task<bool> HasNonTerminalExecutionsAsync(string objectiveId, CancellationToken ct = default);
}

public interface IAlieEventService
{
    /// <summary>Internal-only: the event plane is append-only; callers subscribe, they do not publish.</summary>
    Task PublishAsync(CloudEventEnvelope envelope, CancellationToken ct = default);

    IAsyncEnumerable<CloudEventEnvelope> SubscribeAsync(EventSubscribeRequest request, CancellationToken ct = default);
}

public interface IAlieAuditService
{
    Task<AuditTrailResponse> QueryAuditTrailAsync(QueryAuditTrailRequest request, CancellationToken ct = default);

    /// <summary>Internal-only: entries are hash-chained, so they are appended by the services themselves.</summary>
    Task<AuditTrailEntry> RecordAsync(string entityType, string entityId, string action, string actor, IDictionary<string, string>? details = null, CancellationToken ct = default);
}

public interface IAlieTelemetryService
{
    Task<HealthResponse> GetHealthAsync(CancellationToken ct = default);
    Task<MetricsResponse> GetMetricsAsync(CancellationToken ct = default);

    /// <summary>Internal-only: services report counters and latencies as they complete work.</summary>
    void RecordOperation(AlieOperationKind kind, double latencyMs, bool succeeded);
}
