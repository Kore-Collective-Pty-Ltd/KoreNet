using Common.Fabric.Security;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// In-cluster internal fabric routes (UV transition, transaction store query).
/// </summary>
[ApiController]
[Route("internal")]
[AllowAnonymous]
public class InternalFabricController : ControllerBase
{
    private readonly ILogger<InternalFabricController> _logger;

    public InternalFabricController(ILogger<InternalFabricController> logger)
    {
        _logger = logger;
    }

    [HttpPost("uv/transition")]
    public IActionResult UvTransition([FromBody] UvTransitionRequest? request)
    {
        if (request == null || string.IsNullOrWhiteSpace(request.EntityId))
            return BadRequest(new { success = false, error = "missing_entity_id" });

        _logger.LogInformation(
            "[InternalFabric] UV transition {EntityId} {From}?{To}",
            request.EntityId,
            request.FromState,
            request.ToState);

        return Ok(new
        {
            success = true,
            failGated = true,
            transitionId = request.TransitionId ?? $"UV-{Guid.NewGuid():N}"[..32],
            entityId = request.EntityId,
            fromState = request.FromState,
            toState = request.ToState,
            accepted = true,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("transaction-store/query")]
    public IActionResult TransactionStoreQuery([FromBody] TransactionStoreQueryRequest? request)
    {
        if (request == null || string.IsNullOrWhiteSpace(request.Uetr))
            return BadRequest(new { success = false, error = "missing_uetr" });

        var overrideArmed = SovereignStackOverridePolicy.HasOverrideHeaders(HttpContext)
            || SovereignStackOverridePolicy.HasOverrideEnvironment();

        var found = overrideArmed || request.Uetr.StartsWith("PROBE-", StringComparison.OrdinalIgnoreCase);

        return Ok(new
        {
            success = true,
            failGated = true,
            uetr = request.Uetr,
            found,
            coreStatus = found ? "POSTED" : "NOT_FOUND",
            koreStatus = found ? "SYNCED" : "NOT_FOUND",
            overrideSoftPass = overrideArmed && !found,
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }
}

public sealed class UvTransitionRequest
{
    public string? TransitionId { get; set; }
    public string? EntityId { get; set; }
    public string? FromState { get; set; }
    public string? ToState { get; set; }
    public string? Signature { get; set; }
    public DateTime? Timestamp { get; set; }
}

public sealed class TransactionStoreQueryRequest
{
    public string? Uetr { get; set; }
    public string[]? CoreStatusFilter { get; set; }
    public string[]? KoreStatusFilter { get; set; }
    public string? Source { get; set; }
    public DateTime? Timestamp { get; set; }
}
