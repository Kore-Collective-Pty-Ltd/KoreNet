using Common.Fabric.Security;
using KoreNet.API.Services.Fleet;
using KoreNet.API.Services.Gateway;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// In-cluster internal fabric routes (UV transition, transaction store query, fleet route attestation).
/// </summary>
[ApiController]
[Route("internal")]
[Authorize(Policy = "ServiceCaller")]
public class InternalFabricController : ControllerBase
{
    private readonly ILogger<InternalFabricController> _logger;
    private readonly IFabricFleetRouteStore _routeStore;
    private readonly IFabricTransactionStoreQueryService _queryService;
    private readonly IFabricExecutionService _executionService;

    public InternalFabricController(
        ILogger<InternalFabricController> logger,
        IFabricFleetRouteStore routeStore,
        IFabricTransactionStoreQueryService queryService,
        IFabricExecutionService executionService)
    {
        _logger = logger;
        _routeStore = routeStore;
        _queryService = queryService;
        _executionService = executionService;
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

        var result = _queryService.Query(request.Uetr);
        if (result.Found)
            return Ok(result);

        // Callers read a 2xx as "posted". 404 = no such route; 422 = the lookup could not be verified,
        // which callers must not treat as proof that the payment is absent.
        return result.RecordType == "fleet-route" ? NotFound(result) : UnprocessableEntity(result);
    }

    [HttpPost("fleet/route/confirm")]
    public IActionResult ConfirmFleetRoute([FromBody] FleetRouteConfirmRequest? request)
    {
        if (request == null || string.IsNullOrWhiteSpace(request.RouteId))
            return BadRequest(new { success = false, error = "missing_route_id" });

        if (!_routeStore.TryConfirmDelivery(request.RouteId, request.DeliveryNote, out var record) || record is null)
        {
            return NotFound(new
            {
                success = false,
                failGated = true,
                routeId = request.RouteId,
                error = "route_not_found",
                correlationId = request.CorrelationId,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        _logger.LogInformation(
            "[InternalFabric] Fleet route confirmed {RouteId} target={Target}",
            record.RouteId,
            record.TargetAgentName);

        return Ok(new
        {
            success = true,
            failGated = true,
            routeId = record.RouteId,
            correlationId = record.CorrelationId,
            targetAgentId = record.TargetAgentId,
            targetAgentName = record.TargetAgentName,
            status = record.Status,
            deliveredAt = record.DeliveredAt,
            deliveryNote = record.DeliveryNote,
            fabricRef = $"ROUTE-{record.RouteId}",
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("fabric/execute")]
    public async Task<IActionResult> FabricExecute([FromBody] FabricExecuteRequest? request)
    {
        if (request == null || string.IsNullOrWhiteSpace(request.Operation) || string.IsNullOrWhiteSpace(request.EntityId))
            return BadRequest(new { success = false, error = "missing_operation_or_entity" });

        var correlationId = request.CorrelationId ?? Guid.NewGuid().ToString("N")[..12].ToUpperInvariant();
        var executionId = $"FAB-{Guid.NewGuid():N}"[..32];

        _logger.LogInformation(
            "[InternalFabric] Execute {Operation} entity={EntityId} agent={AgentId} correlation={CorrelationId}",
            request.Operation,
            request.EntityId,
            request.AgentId,
            correlationId);

        FabricExecutionResult result;
        try
        {
            result = await _executionService.ExecuteAsync(
                request.Operation, request.Payload, HttpContext.RequestAborted);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex,
                "[InternalFabric] Execution failed {Operation} entity={EntityId} correlation={CorrelationId}",
                request.Operation, request.EntityId, correlationId);
            return StatusCode(StatusCodes.Status502BadGateway, new
            {
                success = false,
                failGated = true,
                accepted = false,
                executionId,
                operation = request.Operation,
                entityId = request.EntityId,
                agentId = request.AgentId,
                correlationId,
                routedVia = "fabric-gateway",
                error = "execution_plane_error",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        if (!result.Success)
        {
            return UnprocessableEntity(new
            {
                success = false,
                failGated = true,
                accepted = false,
                executionId,
                operation = request.Operation,
                entityId = request.EntityId,
                agentId = request.AgentId,
                correlationId,
                routedVia = "fabric-gateway",
                error = result.Error,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        return Ok(new
        {
            success = true,
            failGated = true,
            accepted = true,
            executed = true,
            executionId,
            operation = request.Operation,
            entityId = request.EntityId,
            agentId = request.AgentId,
            correlationId,
            routedVia = "fabric-gateway",
            statementKind = result.StatementKind,
            rowsAffected = result.RowsAffected,
            rows = result.Rows,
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

public sealed class FleetRouteConfirmRequest
{
    public string? RouteId { get; set; }
    public string? DeliveryNote { get; set; }
    public string? CorrelationId { get; set; }
    public DateTime? Timestamp { get; set; }
}

public sealed class FabricExecuteRequest
{
    public string? Operation { get; set; }
    public string? EntityId { get; set; }
    public Dictionary<string, System.Text.Json.JsonElement>? Payload { get; set; }
    public string? CorrelationId { get; set; }
    public string? AgentId { get; set; }
    public DateTime? Timestamp { get; set; }
}
