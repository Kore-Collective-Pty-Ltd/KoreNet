using KoreNet.API.Services.Ecosystem;
using KoreNet.API.Services.Institution;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

[ApiController]
[Route("api/v1/institution-mesh")]
[Authorize(Policy = "ServiceCaller")]
public class InstitutionMeshController : ControllerBase
{
    private readonly IInstitutionRegistryService _registry;
    private readonly IInstitutionCommsBridge _comms;
    private readonly IBpmSovereignOrchestrator _bpm;
    private readonly ILogger<InstitutionMeshController> _logger;

    public InstitutionMeshController(
        IInstitutionRegistryService registry,
        IInstitutionCommsBridge comms,
        IBpmSovereignOrchestrator bpm,
        ILogger<InstitutionMeshController> logger)
    {
        _registry = registry;
        _comms = comms;
        _bpm = bpm;
        _logger = logger;
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        var summary = _registry.GetSummary();
        return Ok(new
        {
            status = "healthy",
            service = "institution-mesh",
            registry = summary,
            bpmFlows = _bpm.ListFlows(),
        });
    }

    [HttpGet("registry/summary")]
    public IActionResult RegistrySummary() => Ok(_registry.GetSummary());

    [HttpGet("registry")]
    public IActionResult Registry([FromQuery] string? type)
    {
        var items = string.IsNullOrWhiteSpace(type) ? _registry.GetAll() : _registry.GetByType(type);
        return Ok(new { count = items.Count, institutions = items });
    }

    [HttpGet("registry/{institutionId}")]
    public IActionResult RegistryItem(string institutionId)
    {
        var item = _registry.GetById(institutionId);
        if (item == null)
            return NotFound(new { error = $"Institution not found: {institutionId}" });
        return Ok(item);
    }

    [HttpPost("comms/inbound/{institutionId}")]
    public async Task<IActionResult> CommsInbound(
        string institutionId,
        [FromBody] InstitutionInboundRequest request,
        CancellationToken ct)
    {
        var correlationId = request.CorrelationId
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? Guid.NewGuid().ToString();
        var payload = request.Payload ?? new Dictionary<string, object?>();
        var result = await _comms.PublishInboundAsync(
            institutionId,
            request.EventType ?? "INSTITUTION_MESSAGE",
            payload,
            correlationId,
            ct);
        if (!result.Success)
            return BadRequest(result);
        return Ok(result);
    }

    [HttpPost("comms/route/{institutionId}")]
    public async Task<IActionResult> CommsRoute(
        string institutionId,
        [FromBody] InstitutionRouteRequest request,
        CancellationToken ct)
    {
        var correlationId = request.CorrelationId
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? Guid.NewGuid().ToString();
        var result = await _comms.RouteToControlPlanesAsync(
            institutionId,
            request.EventType,
            request.Payload ?? new Dictionary<string, object?>(),
            request.ControlPlaneIds,
            correlationId,
            ct);
        return Ok(result);
    }

    [HttpGet("bpm/flows")]
    public IActionResult BpmFlows() => Ok(new { flows = _bpm.ListFlows() });

    [HttpPost("bpm/start")]
    public async Task<IActionResult> BpmStart([FromBody] InstitutionFlowStartRequest request, CancellationToken ct)
    {
        var correlationId = request.CorrelationId
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? Guid.NewGuid().ToString();
        var result = await _bpm.StartInstitutionFlowAsync(
            request.FlowType,
            request.InstitutionId,
            correlationId,
            request.Context ?? new Dictionary<string, object?>(),
            ct);
        if (!result.Started)
            return BadRequest(result);
        return Ok(result);
    }

    [HttpPost("bpm/transition")]
    public async Task<IActionResult> BpmTransition([FromBody] InstitutionFlowTransitionRequest request, CancellationToken ct)
    {
        var correlationId = request.CorrelationId
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? Guid.NewGuid().ToString();
        var result = await _bpm.TransitionAsync(
            request.WorkflowId,
            request.ToState,
            request.Actor,
            request.Note ?? "",
            correlationId,
            ct);
        return Ok(result);
    }

    [HttpPost("wire/all")]
    public async Task<IActionResult> WireAll(CancellationToken ct)
    {
        var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
        var wired = 0;
        foreach (var inst in _registry.GetAll())
        {
            var result = await _comms.PublishInboundAsync(
                inst.Id,
                "MESH_WIREUP",
                new Dictionary<string, object?> { ["action"] = "activate_two_way_comms" },
                correlationId,
                ct);
            if (result.Success) wired++;
        }
        _logger.LogInformation("Institution mesh wire-all complete wired={Wired} total={Total}", wired, _registry.GetAll().Count);
        return Ok(new
        {
            success = true,
            wiredCount = wired,
            totalCount = _registry.GetAll().Count,
        });
    }
}

public sealed class InstitutionInboundRequest
{
    public string? CorrelationId { get; set; }
    public string? EventType { get; set; }
    public Dictionary<string, object?>? Payload { get; set; }
}

public sealed class InstitutionRouteRequest
{
    public string? CorrelationId { get; set; }
    public string EventType { get; set; } = "";
    public Dictionary<string, object?>? Payload { get; set; }
    public List<string>? ControlPlaneIds { get; set; }
}

public sealed class InstitutionFlowStartRequest
{
    public string FlowType { get; set; } = "";
    public string InstitutionId { get; set; } = "";
    public string? CorrelationId { get; set; }
    public Dictionary<string, object?>? Context { get; set; }
}

public sealed class InstitutionFlowTransitionRequest
{
    public string WorkflowId { get; set; } = "";
    public string ToState { get; set; } = "";
    public string Actor { get; set; } = "";
    public string? Note { get; set; }
    public string? CorrelationId { get; set; }
}
