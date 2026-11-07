using Common.Fabric.Security;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers;

/// <summary>
/// FabricGateway-compatible account routes consumed by GlobalAccountUnifiedViewOrchestrator
/// via the FabricGateway HttpClient (BaseUrl ? api.korenet.cloud).
/// </summary>
[ApiController]
[Authorize]
public class FabricGatewayAccountsController : ControllerBase
{
    private static readonly HashSet<string> SyncServices = new(StringComparer.OrdinalIgnoreCase)
    {
        "korenet-accounts",
        "korenet-accounts-orchestrator",
        "korenet-treasury",
        "korenet-korevault-ledger",
        "korenet-ledger"
    };

    private readonly FabricGatewayAccountCatalog _catalog;
    private readonly ILogger<FabricGatewayAccountsController> _logger;

    public FabricGatewayAccountsController(
        FabricGatewayAccountCatalog catalog,
        ILogger<FabricGatewayAccountsController> logger)
    {
        _catalog = catalog;
        _logger = logger;
    }

    [HttpGet("api/accounts/entities")]
    public IActionResult ListEntities()
    {
        var entities = _catalog.GetAccounts()
            .Select(a => a.AccountId)
            .Distinct(StringComparer.OrdinalIgnoreCase)
            .ToList();

        return Ok(entities);
    }

    [HttpGet("api/accounts/{accountId}/unified-view")]
    public IActionResult GetUnifiedView(string accountId)
    {
        var account = _catalog.FindAccount(accountId)
            ?? _catalog.MatchEntity(accountId).FirstOrDefault()
            ?? (BankBridgeAccountDetailsService.SovereignProbeKeys.Contains(accountId.Trim())
                ? FabricGatewayAccountCatalog.BuildSovereignProbeAccount(accountId)
                : null);
        if (account == null)
        {
            return NotFound(new { success = false, error = "account_not_found", accountId });
        }

        return StatusCode(StatusCodes.Status503ServiceUnavailable, new
        {
            success = false,
            error = "balance_provider_unavailable",
            accountId = account.AccountId,
            detail = "Account metadata exists, but no acknowledgement-capable balance provider is registered."
        });
    }

    [HttpGet("api/accounts/entity/{entityId}/positions")]
    public IActionResult GetEntityPositions(string entityId)
    {
        var accounts = _catalog.MatchEntity(entityId);
        if (accounts.Count == 0)
        {
            return NotFound(new { success = false, error = "entity_not_found", entityId });
        }

        return StatusCode(StatusCodes.Status503ServiceUnavailable, new
        {
            success = false,
            error = "positions_provider_unavailable",
            entityId,
            accountCount = accounts.Count,
            detail = "Entity metadata exists, but no acknowledgement-capable positions provider is registered."
        });
    }

    [HttpGet("api/accounts/entity/{entityId}/summary")]
    public IActionResult GetEntitySummary(string entityId)
    {
        var accounts = _catalog.MatchEntity(entityId);
        if (accounts.Count == 0)
        {
            return NotFound(new { success = false, error = "entity_not_found", entityId });
        }

        return StatusCode(StatusCodes.Status503ServiceUnavailable, new
        {
            success = false,
            error = "summary_provider_unavailable",
            entityId,
            totalAccounts = accounts.Count,
            detail = "Entity metadata exists, but no acknowledgement-capable financial summary provider is registered."
        });
    }

    [HttpPost("api/{service}/sync-unified-view")]
    public IActionResult SyncUnifiedView(string service, [FromBody] SyncUnifiedViewRequest? request)
    {
        if (!SyncServices.Contains(service))
        {
            _logger.LogWarning("[FabricGateway] Unknown sync service {Service}", service);
            return NotFound(new { success = false, error = "unknown_service", service });
        }

        return StatusCode(StatusCodes.Status503ServiceUnavailable, new
        {
            success = false,
            error = "sync_provider_unavailable",
            service,
            accountId = request?.AccountId ?? "unknown",
            detail = "No acknowledgement-capable unified-view sync provider is registered."
        });
    }
}

public sealed class SyncUnifiedViewRequest
{
    public string? AccountId { get; set; }
}
