using System.Security.Claims;
using Grpc.Core;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging;
using Common.Fabric.ALIE.Interfaces;
using Common.Fabric.ALIE.Proto.V1;

namespace Common.Fabric.ALIE;

// gRPC adapters for alie.v1.proto. Each class implements exactly the rpcs its service declares;
// operations the engine needs but the wire contract does not expose are not surfaced here.
// Domain services already raise RpcException with the canonical ALIE-#### codes, so those pass
// through untouched and only unexpected failures are wrapped.

public sealed class AlieObjectiveGrpcService : ObjectiveService.ObjectiveServiceBase
{
    private readonly IAlieObjectiveService _service;
    private readonly ILogger<AlieObjectiveGrpcService> _logger;

    public AlieObjectiveGrpcService(IAlieObjectiveService service, ILogger<AlieObjectiveGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override Task<Objective> CreateObjective(CreateObjectiveRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "CreateObjective", () => _service.CreateObjectiveAsync(request, context.CancellationToken));

    public override Task<Objective> GetObjective(GetObjectiveRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeRequiredAsync(_logger, "GetObjective", "Objective", request?.ObjectiveId,
            () => _service.GetObjectiveAsync(request!, context.CancellationToken));

    public override Task<Objective> UpdateObjective(UpdateObjectiveRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "UpdateObjective", () => _service.UpdateObjectiveAsync(request, context.CancellationToken));

    public override Task<Objective> ArchiveObjective(ArchiveObjectiveRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "ArchiveObjective", () => _service.ArchiveObjectiveAsync(request, context.CancellationToken));

    public override Task<ObjectiveListResponse> ListObjectives(ListObjectivesRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "ListObjectives", () => _service.ListObjectivesAsync(request, context.CancellationToken));
}

public sealed class AliePolicyGrpcService : PolicyService.PolicyServiceBase
{
    private readonly IAliePolicyService _service;
    private readonly ILogger<AliePolicyGrpcService> _logger;

    public AliePolicyGrpcService(IAliePolicyService service, ILogger<AliePolicyGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override Task<Policy> CreatePolicy(CreatePolicyRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "CreatePolicy", () => _service.CreatePolicyAsync(request, context.CancellationToken));

    public override Task<Policy> GetPolicy(GetPolicyRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeRequiredAsync(_logger, "GetPolicy", "Policy", request?.PolicyId,
            () => _service.GetPolicyAsync(request!, context.CancellationToken));

    public override Task<Policy> ActivatePolicy(ActivatePolicyRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "ActivatePolicy", () => _service.ActivatePolicyAsync(request, context.CancellationToken));

    public override Task<PolicyListResponse> ListPolicies(ListPoliciesRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "ListPolicies", () => _service.ListPoliciesAsync(request, context.CancellationToken));
}

public sealed class AlieDecisionGrpcService : DecisionService.DecisionServiceBase
{
    private readonly IAlieDecisionService _service;
    private readonly ILogger<AlieDecisionGrpcService> _logger;

    public AlieDecisionGrpcService(IAlieDecisionService service, ILogger<AlieDecisionGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override Task<Decision> GetDecision(GetDecisionRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeRequiredAsync(_logger, "GetDecision", "Decision", request?.DecisionId,
            () => _service.GetDecisionAsync(request!, context.CancellationToken));

    public override Task<DecisionListResponse> ListDecisions(ListDecisionsRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "ListDecisions", () => _service.ListDecisionsAsync(request, context.CancellationToken));
}

public sealed class AlieApprovalGrpcService : ApprovalService.ApprovalServiceBase
{
    private readonly IAlieApprovalService _service;
    private readonly ILogger<AlieApprovalGrpcService> _logger;

    public AlieApprovalGrpcService(IAlieApprovalService service, ILogger<AlieApprovalGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override Task<ApprovalListResponse> ListPendingApprovals(ListPendingApprovalsRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "ListPendingApprovals", () => _service.ListPendingApprovalsAsync(request, context.CancellationToken));

    public override Task<Approval> SubmitApproval(SubmitApprovalRequest request, ServerCallContext context)
    {
        // Dual control is only meaningful against an authenticated identity, so the approver is
        // taken from the caller's own token and never from the request body.
        var (approver, role) = AlieGrpcCall.ResolveApprover(context);
        return AlieGrpcCall.InvokeAsync(_logger, "SubmitApproval",
            () => _service.SubmitApprovalAsync(request, approver, role, context.CancellationToken));
    }
}

public sealed class AliePepGrpcService : PEPService.PEPServiceBase
{
    private readonly IAliePepService _service;
    private readonly ILogger<AliePepGrpcService> _logger;

    public AliePepGrpcService(IAliePepService service, ILogger<AliePepGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override Task<PEPAuthorizationResponse> Authorize(PEPAuthorizationRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "Authorize", () => _service.AuthorizeAsync(request, context.CancellationToken));
}

public sealed class AlieExecutionGrpcService : ExecutionService.ExecutionServiceBase
{
    private readonly IAlieExecutionService _service;
    private readonly ILogger<AlieExecutionGrpcService> _logger;

    public AlieExecutionGrpcService(IAlieExecutionService service, ILogger<AlieExecutionGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override Task<Execution> SubmitExecution(SubmitExecutionRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "SubmitExecution", () => _service.SubmitExecutionAsync(request, context.CancellationToken));

    public override Task<Execution> GetExecution(GetExecutionRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeRequiredAsync(_logger, "GetExecution", "Execution", request?.ExecutionId,
            () => _service.GetExecutionAsync(request!, context.CancellationToken));

    public override Task<Execution> CancelExecution(CancelExecutionRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "CancelExecution", () => _service.CancelExecutionAsync(request, context.CancellationToken));

    public override Task<ExecutionListResponse> ListExecutions(ListExecutionsRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "ListExecutions", () => _service.ListExecutionsAsync(request, context.CancellationToken));
}

public sealed class AlieEventGrpcService : EventService.EventServiceBase
{
    private readonly IAlieEventService _service;
    private readonly ILogger<AlieEventGrpcService> _logger;

    public AlieEventGrpcService(IAlieEventService service, ILogger<AlieEventGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task Subscribe(
        EventSubscribeRequest request,
        IServerStreamWriter<CloudEventEnvelope> responseStream,
        ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ALIE-4003: Request must not be null."));

        try
        {
            await foreach (var envelope in _service.SubscribeAsync(request, context.CancellationToken))
                await responseStream.WriteAsync(envelope);
        }
        catch (OperationCanceledException) when (context.CancellationToken.IsCancellationRequested)
        {
            // Client disconnected; not an error.
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ALIE Subscribe stream failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ALIE-5000: Subscribe failed: {ex.Message}"));
        }
    }
}

public sealed class AlieAuditGrpcService : AuditService.AuditServiceBase
{
    private readonly IAlieAuditService _service;
    private readonly ILogger<AlieAuditGrpcService> _logger;

    public AlieAuditGrpcService(IAlieAuditService service, ILogger<AlieAuditGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override Task<AuditTrailResponse> QueryAuditTrail(QueryAuditTrailRequest request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "QueryAuditTrail", () => _service.QueryAuditTrailAsync(request, context.CancellationToken));
}

public sealed class AlieTelemetryGrpcService : TelemetryService.TelemetryServiceBase
{
    private readonly IAlieTelemetryService _service;
    private readonly ILogger<AlieTelemetryGrpcService> _logger;

    public AlieTelemetryGrpcService(IAlieTelemetryService service, ILogger<AlieTelemetryGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override Task<HealthResponse> GetHealth(Google.Protobuf.WellKnownTypes.Empty request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "GetHealth", () => _service.GetHealthAsync(context.CancellationToken));

    public override Task<MetricsResponse> GetMetrics(Google.Protobuf.WellKnownTypes.Empty request, ServerCallContext context) =>
        AlieGrpcCall.InvokeAsync(_logger, "GetMetrics", () => _service.GetMetricsAsync(context.CancellationToken));
}

internal static class AlieGrpcCall
{
    public static async Task<T> InvokeAsync<T>(ILogger logger, string operation, Func<Task<T>> call)
    {
        try
        {
            return await call();
        }
        catch (RpcException) { throw; }
        catch (ArgumentNullException)
        {
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ALIE-4003: Request must not be null."));
        }
        catch (Exception ex)
        {
            logger.LogError(ex, "ALIE {Operation} failed", operation);
            throw new RpcException(new Status(StatusCode.Internal, $"ALIE-5000: {operation} failed: {ex.Message}"));
        }
    }

    public static async Task<T> InvokeRequiredAsync<T>(ILogger logger, string operation, string entity, string? id, Func<Task<T?>> call)
        where T : class
    {
        if (string.IsNullOrWhiteSpace(id))
            throw new RpcException(new Status(StatusCode.InvalidArgument, $"ALIE-4003: {entity}Id is required."));

        var result = await InvokeAsync(logger, operation, call);
        return result ?? throw new RpcException(new Status(StatusCode.NotFound, $"ALIE-4040: {entity} '{id}' not found."));
    }

    /// <summary>
    /// Approver identity for dual control. Fails closed: an unauthenticated caller cannot approve.
    /// </summary>
    public static (string Approver, string Role) ResolveApprover(ServerCallContext context)
    {
        var user = context.GetHttpContext()?.User;
        if (user?.Identity?.IsAuthenticated != true)
            throw new RpcException(new Status(StatusCode.Unauthenticated,
                "ALIE-4010: Authentication required. Approvals are attributed to the caller's identity."));

        var approver = user.FindFirst(ClaimTypes.NameIdentifier)?.Value
            ?? user.FindFirst("oid")?.Value
            ?? user.FindFirst("sub")?.Value
            ?? user.Identity.Name;

        if (string.IsNullOrWhiteSpace(approver))
            throw new RpcException(new Status(StatusCode.Unauthenticated,
                "ALIE-4010: Caller identity carries no subject claim; approval cannot be attributed."));

        var role = user.FindFirst(ClaimTypes.Role)?.Value ?? user.FindFirst("roles")?.Value;
        if (string.IsNullOrWhiteSpace(role))
            throw new RpcException(new Status(StatusCode.PermissionDenied,
                "ALIE-4032: Caller has no role claim; same-role approval cannot be checked."));

        return (approver, role);
    }
}
