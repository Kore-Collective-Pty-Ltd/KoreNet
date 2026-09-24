using KoreNet.API.Services.Fleet;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// Fleet sovereign stack \x97 cross-integrate, orchestrate, validate, monitor, and deploy
/// Event Hub, Service Bus, Graph, MCP, Fabric, Teams, Copilot agents, and full audit tiers.
/// </summary>
[ApiController]
[Route("api/v1/fleet/sovereign")]
public sealed class FleetSovereignStackController : ControllerBase
{
    private readonly IFleetSovereignStackOrchestrationService _orchestrator;

    public FleetSovereignStackController(IFleetSovereignStackOrchestrationService orchestrator)
    {
        _orchestrator = orchestrator;
    }

    [HttpGet("monitor")]
    [AllowAnonymous]
    public Task<FleetSovereignStackMonitorReport> Monitor(CancellationToken ct = default) =>
        _orchestrator.MonitorAsync(BuildRequest(), ct);

    [HttpPost("validate")]
    [Authorize]
    public Task<FleetSovereignStackOperationResult> Validate(
        [FromBody] FleetSovereignStackRequest? request,
        CancellationToken ct = default) =>
        _orchestrator.ValidateAsync(MergeRequest(request), ct);

    [HttpPost("cross-integrate")]
    [Authorize]
    public Task<FleetSovereignStackOperationResult> CrossIntegrate(
        [FromBody] FleetSovereignStackRequest? request,
        CancellationToken ct = default) =>
        _orchestrator.CrossIntegrateAsync(MergeRequest(request), ct);

    [HttpPost("orchestrate")]
    [Authorize]
    public Task<FleetSovereignStackOperationResult> Orchestrate(
        [FromBody] FleetSovereignStackRequest? request,
        CancellationToken ct = default) =>
        _orchestrator.OrchestrateAsync(MergeRequest(request), ct);

    [HttpPost("deploy")]
    [Authorize]
    public Task<FleetSovereignStackOperationResult> Deploy(
        [FromBody] FleetSovereignStackRequest? request,
        CancellationToken ct = default) =>
        _orchestrator.DeployAsync(MergeRequest(request), ct);

    /// <summary>Legacy alias used by controllers calling cross-integration/sync.</summary>
    [HttpPost("cross-integration/sync")]
    [Authorize]
    public Task<FleetSovereignStackOperationResult> CrossIntegrationSync(
        [FromBody] FleetSovereignStackRequest? request,
        CancellationToken ct = default) =>
        _orchestrator.CrossIntegrateAsync(MergeRequest(request), ct);

    /// <summary>Legacy alias used by controllers calling orchestrator/execute.</summary>
    [HttpPost("orchestrator/execute")]
    [Authorize]
    public Task<FleetSovereignStackOperationResult> OrchestratorExecute(
        [FromBody] FleetSovereignStackRequest? request,
        CancellationToken ct = default) =>
        _orchestrator.OrchestrateAsync(MergeRequest(request), ct);

    /// <summary>Legacy alias used by controllers calling gfo/execute.</summary>
    [HttpPost("gfo/execute")]
    [Authorize]
    public Task<FleetSovereignStackOperationResult> GfoExecute(
        [FromBody] FleetSovereignStackRequest? request,
        CancellationToken ct = default) =>
        _orchestrator.OrchestrateAsync(MergeRequest(request), ct);

    private FleetSovereignStackRequest BuildRequest() => MergeRequest(null);

    private FleetSovereignStackRequest MergeRequest(FleetSovereignStackRequest? request)
    {
        var correlationId = request?.CorrelationId
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? HttpContext.TraceIdentifier;
        return new FleetSovereignStackRequest
        {
            CorrelationId = correlationId,
            EntityId = request?.EntityId ?? "fleet-sovereign-global",
            IncludeOmegaOrchestration = request?.IncludeOmegaOrchestration ?? true,
            IncludeControlPlanes = request?.IncludeControlPlanes ?? true,
            IncludeCopilotAgents = request?.IncludeCopilotAgents ?? true,
            FailClosed = request?.FailClosed ?? true
        };
    }
}
