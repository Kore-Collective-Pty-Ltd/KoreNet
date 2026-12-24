using KoreNet.API.Messaging;
using KoreNet.API.Services.Ecosystem;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Institution;

public interface IBpmSovereignOrchestrator
{
    Task<BpmWorkflowStartResult> StartInstitutionFlowAsync(
        string flowType,
        string institutionId,
        string correlationId,
        IReadOnlyDictionary<string, object?> context,
        CancellationToken ct = default);

    Task<object> TransitionAsync(
        string workflowId,
        string toState,
        string actor,
        string note,
        string correlationId,
        CancellationToken ct = default);

    IReadOnlyList<string> ListFlows();
}

public sealed class BpmSovereignOrchestrator : IBpmSovereignOrchestrator
{
    private static readonly IReadOnlyDictionary<string, IReadOnlyList<string>> FlowControlPlanes =
        new Dictionary<string, IReadOnlyList<string>>(StringComparer.OrdinalIgnoreCase)
        {
            ["bank_escalation"] = new[] { "GBCC", "SENTINEL", "TEAMS", "KOREOPS" },
            ["gbcc_command"] = new[] { "GBCC", "SENTINEL", "FLEET" },
            ["sentinel_execute"] = new[] { "SENTINEL", "GBCC", "TEAMS" },
            ["cross_institution_approval"] = new[] { "FLEET", "FABRIC", "MICROSOFT_FABRIC", "TEAMS", "KORENET" },
            ["signalr_broadcast"] = new[] { "SIGNALR", "TEAMS", "FLEET", "GRPC_MESH" },
            ["fabric_grpc_sync"] = new[] { "FABRIC_DATA", "MICROSOFT_FABRIC", "FABRIC", "GRPC_MESH" },
            ["grpc_stream"] = new[] { "GRPC_MESH", "FABRIC_DATA", "SIGNALR", "TEAMS" },
        };

    private readonly IEcosystemBpmWorkflowAdapter _bpm;
    private readonly IInstitutionCommsBridge _comms;
    private readonly IInstitutionRegistryService _registry;
    private readonly IEventPublisher _eventPublisher;
    private readonly ILogger<BpmSovereignOrchestrator> _logger;

    public BpmSovereignOrchestrator(
        IEcosystemBpmWorkflowAdapter bpm,
        IInstitutionCommsBridge comms,
        IInstitutionRegistryService registry,
        IEventPublisher eventPublisher,
        ILogger<BpmSovereignOrchestrator> logger)
    {
        _bpm = bpm;
        _comms = comms;
        _registry = registry;
        _eventPublisher = eventPublisher;
        _logger = logger;
    }

    public IReadOnlyList<string> ListFlows() =>
        FlowControlPlanes.Keys.ToList();

    public async Task<BpmWorkflowStartResult> StartInstitutionFlowAsync(
        string flowType,
        string institutionId,
        string correlationId,
        IReadOnlyDictionary<string, object?> context,
        CancellationToken ct = default)
    {
        if (!FlowControlPlanes.ContainsKey(flowType))
        {
            return new BpmWorkflowStartResult
            {
                Started = false,
                WorkflowType = flowType,
                Error = $"Unknown sovereign flow: {flowType}",
            };
        }

        var institution = _registry.GetById(institutionId);
        var phases = new List<string>
        {
            "INSTITUTION_INTAKE",
            "BPM_TASK",
            "TWO_WAY_COMMS",
            flowType.ToUpperInvariant(),
            "AUDIT_PUBLISH",
        };

        var bpmResult = await _bpm.StartOrchestrationWorkflowAsync(
            ecosystemId: $"institution-{institutionId}",
            correlationId: correlationId,
            phases: phases,
            ct: ct);

        var routePayload = new Dictionary<string, object?>(context)
        {
            ["flowType"] = flowType,
            ["institutionId"] = institutionId,
            ["workflowId"] = bpmResult.WorkflowId,
        };

        await _comms.RouteToControlPlanesAsync(
            institutionId,
            $"SOVEREIGN_BPM_{flowType.ToUpperInvariant()}",
            routePayload,
            FlowControlPlanes[flowType],
            correlationId,
            ct);

        if (institution?.TeamsChannel != null)
        {
            await _eventPublisher.PublishAsync("teams-events", new
            {
                eventType = "BPM_TASK_OPENED",
                correlationId,
                workflowId = bpmResult.WorkflowId,
                teamsChannel = institution.TeamsChannel,
                flowType,
                institutionId,
            }, ct);
        }

        await _eventPublisher.PublishAsync("institution-bpm-events", new
        {
            eventType = "SOVEREIGN_BPM_STARTED",
            correlationId,
            flowType,
            institutionId,
            workflowId = bpmResult.WorkflowId,
        }, ct);

        _logger.LogInformation(
            "Sovereign institution BPM started flow={FlowType} institution={InstitutionId} workflowId={WorkflowId}",
            flowType, institutionId, bpmResult.WorkflowId);

        return bpmResult;
    }

    public async Task<object> TransitionAsync(
        string workflowId,
        string toState,
        string actor,
        string note,
        string correlationId,
        CancellationToken ct = default)
    {
        var envelope = new
        {
            eventType = "SOVEREIGN_BPM_TRANSITION",
            workflowId,
            toState,
            actor,
            note,
            correlationId,
            timestamp = DateTime.UtcNow,
        };
        await _eventPublisher.PublishAsync("quest-decision-log", envelope, ct);
        await _eventPublisher.PublishAsync("institution-bpm-events", envelope, ct);
        return envelope;
    }
}
