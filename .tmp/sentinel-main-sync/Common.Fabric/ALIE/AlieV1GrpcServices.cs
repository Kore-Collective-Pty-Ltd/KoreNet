using Grpc.Core;
using Common.Fabric.ALIE.Proto.V1;
using Common.Fabric.ALIE.Interfaces;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.ALIE;

/// <summary>
/// gRPC adapters for ALIE v1 proto services.
/// All implementations: fail-gated, delegate to domain services, no stubs/fallbacks/in-memory.
/// </summary>

// ─────────────────────────────────────────────────────
// ObjectiveService
// ─────────────────────────────────────────────────────
public sealed class AlieObjectiveGrpcService : ObjectiveService.ObjectiveServiceBase
{
    private readonly IAlieObjectiveService _service;
    private readonly ILogger<AlieObjectiveGrpcService> _logger;

    public AlieObjectiveGrpcService(IAlieObjectiveService service, ILogger<AlieObjectiveGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<Objective> CreateObjective(CreateObjectiveRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey)) throw new RpcException(new Status(StatusCode.InvalidArgument, "IdempotencyKey is required."));
        if (string.IsNullOrWhiteSpace(request.Entity)) throw new RpcException(new Status(StatusCode.InvalidArgument, "Entity is required."));
        if (string.IsNullOrWhiteSpace(request.Currency)) throw new RpcException(new Status(StatusCode.InvalidArgument, "Currency is required."));
        try { return await _service.CreateObjectiveAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { _logger.LogError(ex, "CreateObjective failed"); throw new RpcException(new Status(StatusCode.Internal, $"CreateObjective failed: {ex.Message}")); }
    }

    public override async Task<Objective> GetObjective(GetObjectiveRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try
        {
            var result = await _service.GetObjectiveAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Objective '{request.ObjectiveId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetObjective failed: {ex.Message}")); }
    }

    public override async Task<Objective> UpdateObjective(UpdateObjectiveRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey)) throw new RpcException(new Status(StatusCode.InvalidArgument, "IdempotencyKey is required."));
        try { return await _service.UpdateObjectiveAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"UpdateObjective failed: {ex.Message}")); }
    }

    public override async Task<Objective> ArchiveObjective(ArchiveObjectiveRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try { return await _service.ArchiveObjectiveAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ArchiveObjective failed: {ex.Message}")); }
    }

    public override async Task<ObjectiveListResponse> ListObjectives(ListObjectivesRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListObjectivesAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListObjectives failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// PolicyService
// ─────────────────────────────────────────────────────
public sealed class AliePolicyGrpcService : PolicyService.PolicyServiceBase
{
    private readonly IAliePolicyService _service;
    private readonly ILogger<AliePolicyGrpcService> _logger;

    public AliePolicyGrpcService(IAliePolicyService service, ILogger<AliePolicyGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<Policy> CreatePolicy(CreatePolicyRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey)) throw new RpcException(new Status(StatusCode.InvalidArgument, "IdempotencyKey is required."));
        try { return await _service.CreatePolicyAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CreatePolicy failed: {ex.Message}")); }
    }

    public override async Task<Policy> GetPolicy(GetPolicyRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.PolicyId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "PolicyId is required."));
        try
        {
            var result = await _service.GetPolicyAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Policy '{request.PolicyId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetPolicy failed: {ex.Message}")); }
    }

    public override async Task<Policy> ActivatePolicy(ActivatePolicyRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.PolicyId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "PolicyId is required."));
        try { return await _service.ActivatePolicyAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ActivatePolicy failed: {ex.Message}")); }
    }

    public override async Task<PolicyListResponse> ListPolicies(ListPoliciesRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListPoliciesAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListPolicies failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// DecisionService
// ─────────────────────────────────────────────────────
public sealed class AlieDecisionGrpcService : DecisionService.DecisionServiceBase
{
    private readonly IAlieDecisionService _service;
    private readonly ILogger<AlieDecisionGrpcService> _logger;

    public AlieDecisionGrpcService(IAlieDecisionService service, ILogger<AlieDecisionGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<Decision> RecordDecision(RecordDecisionRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try { return await _service.RecordDecisionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RecordDecision failed: {ex.Message}")); }
    }

    public override async Task<Decision> GetDecision(GetDecisionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.DecisionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "DecisionId is required."));
        try
        {
            var result = await _service.GetDecisionAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Decision '{request.DecisionId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetDecision failed: {ex.Message}")); }
    }

    public override async Task<DecisionListResponse> ListDecisions(ListDecisionsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListDecisionsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListDecisions failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// ExecutionService
// ─────────────────────────────────────────────────────
public sealed class AlieExecutionGrpcService : ExecutionService.ExecutionServiceBase
{
    private readonly IAlieExecutionService _service;
    private readonly ILogger<AlieExecutionGrpcService> _logger;

    public AlieExecutionGrpcService(IAlieExecutionService service, ILogger<AlieExecutionGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<Execution> RecordExecution(RecordExecutionRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.DecisionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "DecisionId is required."));
        try { return await _service.RecordExecutionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RecordExecution failed: {ex.Message}")); }
    }

    public override async Task<Execution> GetExecution(GetExecutionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ExecutionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ExecutionId is required."));
        try
        {
            var result = await _service.GetExecutionAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Execution '{request.ExecutionId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetExecution failed: {ex.Message}")); }
    }

    public override async Task<ExecutionListResponse> ListExecutions(ListExecutionsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListExecutionsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListExecutions failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// AuditService (ALIE-specific)
// ─────────────────────────────────────────────────────
public sealed class AlieAuditGrpcService : AuditService.AuditServiceBase
{
    private readonly IAlieAuditService _service;
    private readonly ILogger<AlieAuditGrpcService> _logger;

    public AlieAuditGrpcService(IAlieAuditService service, ILogger<AlieAuditGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<AuditRecord> RecordAudit(RecordAuditRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try { return await _service.RecordAuditAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RecordAudit failed: {ex.Message}")); }
    }

    public override async Task<AuditRecord> GetAuditRecord(GetAuditRecordRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.AuditId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "AuditId is required."));
        try
        {
            var result = await _service.GetAuditRecordAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Audit record '{request.AuditId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetAuditRecord failed: {ex.Message}")); }
    }

    public override async Task<AuditListResponse> ListAuditRecords(ListAuditRecordsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListAuditRecordsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListAuditRecords failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// EventService
// ─────────────────────────────────────────────────────
public sealed class AlieEventGrpcService : EventService.EventServiceBase
{
    private readonly IAlieEventService _service;
    private readonly ILogger<AlieEventGrpcService> _logger;

    public AlieEventGrpcService(IAlieEventService service, ILogger<AlieEventGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<AlieEvent> PublishEvent(PublishEventRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EventType)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EventType is required."));
        try { return await _service.PublishEventAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"PublishEvent failed: {ex.Message}")); }
    }

    public override async Task<AlieEvent> GetEvent(GetEventRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.EventId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EventId is required."));
        try
        {
            var result = await _service.GetEventAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Event '{request.EventId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetEvent failed: {ex.Message}")); }
    }

    public override async Task<EventListResponse> ListEvents(ListEventsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListEventsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListEvents failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// ApprovalService
// ─────────────────────────────────────────────────────
public sealed class AlieApprovalGrpcService : ApprovalService.ApprovalServiceBase
{
    private readonly IAlieApprovalService _service;
    private readonly ILogger<AlieApprovalGrpcService> _logger;

    public AlieApprovalGrpcService(IAlieApprovalService service, ILogger<AlieApprovalGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<Approval> RequestApproval(RequestApprovalRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey)) throw new RpcException(new Status(StatusCode.InvalidArgument, "IdempotencyKey is required."));
        try { return await _service.RequestApprovalAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RequestApproval failed: {ex.Message}")); }
    }

    public override async Task<Approval> ApproveAction(ApproveActionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ApprovalId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ApprovalId is required."));
        try { return await _service.ApproveActionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ApproveAction failed: {ex.Message}")); }
    }

    public override async Task<Approval> RejectAction(RejectActionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ApprovalId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ApprovalId is required."));
        try { return await _service.RejectActionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RejectAction failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// PEPService (Politically Exposed Persons)
// ─────────────────────────────────────────────────────
public sealed class AliePepGrpcService : PEPService.PEPServiceBase
{
    private readonly IAliePepService _service;
    private readonly ILogger<AliePepGrpcService> _logger;

    public AliePepGrpcService(IAliePepService service, ILogger<AliePepGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<PepCheckResponse> CheckPep(PepCheckRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EntityId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EntityId is required."));
        try { return await _service.CheckPepAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CheckPep failed: {ex.Message}")); }
    }

    public override async Task<PepRecordResponse> GetPepRecord(GetPepRecordRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.EntityId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EntityId is required."));
        try
        {
            var result = await _service.GetPepRecordAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"PEP record for '{request.EntityId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetPepRecord failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// TelemetryService
// ─────────────────────────────────────────────────────
public sealed class AlieTelemetryGrpcService : TelemetryService.TelemetryServiceBase
{
    private readonly IAlieTelemetryService _service;
    private readonly ILogger<AlieTelemetryGrpcService> _logger;

    public AlieTelemetryGrpcService(IAlieTelemetryService service, ILogger<AlieTelemetryGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<TelemetryRecordResponse> RecordMetrics(RecordMetricsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try { return await _service.RecordMetricsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RecordMetrics failed: {ex.Message}")); }
    }

    public override async Task<TelemetrySnapshotResponse> GetLatestSnapshot(GetLatestSnapshotRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try
        {
            var result = await _service.GetLatestSnapshotAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"No telemetry snapshot for objective '{request.ObjectiveId}'."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetLatestSnapshot failed: {ex.Message}")); }
    }

    public override async Task<TelemetryHistoryResponse> GetHistory(GetTelemetryHistoryRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try { return await _service.GetHistoryAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetHistory failed: {ex.Message}")); }
    }
}
