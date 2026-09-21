using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using UniversalBridges.Module.Services;

namespace UniversalBridges.Module.Controllers;

/// <summary>
/// Universal bridge topology and routing across the KoreChain mesh.
/// Read endpoints expose the network graph; the execution endpoint hands a
/// validated route to the workflow engine, which owns approvals and transfers.
/// </summary>
[ApiController]
[Authorize]
[Route("api/v1/universal-bridges")]
[Produces("application/json")]
public class UniversalBridgesController : ControllerBase
{
    private readonly IUniversalBridgeTopologyService _topology;
    private readonly ILogger<UniversalBridgesController> _logger;

    public UniversalBridgesController(
        IUniversalBridgeTopologyService topology,
        ILogger<UniversalBridgesController> logger)
    {
        _topology = topology;
        _logger = logger;
    }

    private string CorrelationId =>
        Request.Headers.TryGetValue("X-Correlation-Id", out var value) && !string.IsNullOrWhiteSpace(value)
            ? value.ToString()
            : HttpContext.TraceIdentifier;

    /// <summary>Every network reachable through at least one bridge link.</summary>
    [HttpGet("networks")]
    [ProducesResponseType(typeof(IReadOnlyList<NetworkNodeDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> GetNetworks(CancellationToken ct)
        => await GuardAsync(async () => Ok(await _topology.GetNetworksAsync(CorrelationId, ct)));

    /// <summary>The full omniversal mesh of networks and the links between them.</summary>
    [HttpGet("topology")]
    [ProducesResponseType(typeof(OmniversalTopologyDto), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> GetTopology(CancellationToken ct)
        => await GuardAsync(async () => Ok(await _topology.GetTopologyAsync(CorrelationId, ct)));

    /// <summary>The one-to-one links directly joining two networks, in either direction.</summary>
    [HttpGet("links")]
    [ProducesResponseType(typeof(IReadOnlyList<NetworkLinkDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> GetDirectLinks(
        [FromQuery] string networkA, [FromQuery] string networkB, CancellationToken ct)
        => await GuardAsync(async () => Ok(await _topology.GetDirectLinksAsync(networkA, networkB, CorrelationId, ct)));

    /// <summary>Routes carrying an asset from one network to another, direct first then multi-hop.</summary>
    [HttpPost("routes")]
    [ProducesResponseType(typeof(IReadOnlyList<UniversalRouteDto>), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> FindRoutes([FromBody] RouteSearchRequestDto request, CancellationToken ct)
        => await GuardAsync(async () => Ok(await _topology.FindRoutesAsync(
            request with { CorrelationId = CorrelationId }, ct)));

    /// <summary>Total fee and confirmation cost of a route, summed hop by hop.</summary>
    [HttpPost("routes/quote")]
    [ProducesResponseType(typeof(RouteQuoteDto), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> QuoteRoute([FromBody] RouteQuoteRequest request, CancellationToken ct)
        => await GuardAsync(async () => Ok(await _topology.QuoteRouteAsync(
            request.Route, request.AssetSymbol, request.Amount, CorrelationId, ct)));

    /// <summary>Validator and liquidity readiness of every hop on a route.</summary>
    [HttpPost("routes/validate")]
    [ProducesResponseType(typeof(RouteValidationDto), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> ValidateRoute([FromBody] RouteQuoteRequest request, CancellationToken ct)
        => await GuardAsync(async () => Ok(await _topology.ValidateRouteAsync(
            request.Route, request.AssetSymbol, request.Amount, CorrelationId, ct)));

    /// <summary>
    /// Hands a validated route to the workflow engine. Returns the workflow instance
    /// that now owns the movement; no value is transferred by this endpoint.
    /// </summary>
    [HttpPost("routes/execute")]
    [ProducesResponseType(typeof(RouteExecutionHandoffDto), StatusCodes.Status202Accepted)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status409Conflict)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public async Task<IActionResult> StartRouteExecution(
        [FromBody] StartRouteExecutionRequestDto request, CancellationToken ct)
    {
        var idempotencyKey = Request.Headers.TryGetValue("X-Idempotency-Key", out var key) && !string.IsNullOrWhiteSpace(key)
            ? key.ToString()
            : request.IdempotencyKey;

        if (string.IsNullOrWhiteSpace(idempotencyKey))
        {
            return BadRequest(new { error = "X-Idempotency-Key header or idempotencyKey field is required." });
        }

        return await GuardAsync(async () =>
        {
            var handoff = await _topology.StartRouteExecutionAsync(
                request with { CorrelationId = CorrelationId, IdempotencyKey = idempotencyKey }, ct);

            return Accepted(handoff);
        });
    }

    private async Task<IActionResult> GuardAsync(Func<Task<IActionResult>> action)
    {
        try
        {
            return await action();
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { error = ex.Message, correlationId = CorrelationId });
        }
        catch (UniversalBridgeTopologyException ex)
        {
            _logger.LogError(ex, "Universal bridge topology unavailable. CorrelationId={CorrelationId}", CorrelationId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable,
                new { error = ex.Message, correlationId = CorrelationId });
        }
    }
}

/// <summary>A previously discovered route, resubmitted for quoting or validation.</summary>
public record RouteQuoteRequest(UniversalRouteDto Route, string AssetSymbol, decimal Amount);
