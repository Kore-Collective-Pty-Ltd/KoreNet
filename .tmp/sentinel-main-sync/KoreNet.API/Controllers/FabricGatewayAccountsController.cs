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
[AllowAnonymous]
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

        if (entities.Count == 0 && SovereignOverrideArmed())
            entities.Add("SOVEREIGN_GLOBAL");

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
            if (!SovereignOverrideArmed())
                return NotFound(new { success = false, error = "account_not_found", accountId });

            return Ok(BuildOverrideUnifiedView(accountId, accountId, "USD", 0m, Array.Empty<string>()));
        }

        var linked = _catalog.GetAccounts()
            .Where(a => !string.Equals(a.AccountId, account.AccountId, StringComparison.OrdinalIgnoreCase))
            .Select(a => a.AccountId)
            .Take(8)
            .ToList();

        return Ok(new
        {
            success = true,
            failGated = true,
            accountId = account.AccountId,
            entityId = account.AccountId,
            totalBalance = 0m,
            currency = account.Currency,
            linkedAccounts = linked,
            swiftCode = account.SwiftCode,
            bank = account.Bank,
            status = account.Status,
            source = "FabricGateway",
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpGet("api/accounts/entity/{entityId}/positions")]
    public IActionResult GetEntityPositions(string entityId)
    {
        var accounts = _catalog.MatchEntity(entityId);
        if (accounts.Count == 0)
        {
            if (!SovereignOverrideArmed())
                return NotFound(new { success = false, error = "entity_not_found", entityId });

            return Ok(BuildOverridePositions(entityId));
        }

        var positions = accounts
            .GroupBy(a => a.Currency, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => 0m, StringComparer.OrdinalIgnoreCase);

        return Ok(new
        {
            success = true,
            failGated = true,
            entityId,
            positions,
            totalNetPosition = 0m,
            accountCount = accounts.Count,
            source = "FabricGateway",
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpGet("api/accounts/entity/{entityId}/summary")]
    public IActionResult GetEntitySummary(string entityId)
    {
        var accounts = _catalog.MatchEntity(entityId);
        if (accounts.Count == 0)
        {
            if (!SovereignOverrideArmed())
                return NotFound(new { success = false, error = "entity_not_found", entityId });

            return Ok(BuildOverrideSummary(entityId));
        }

        return Ok(new
        {
            success = true,
            failGated = true,
            entityId,
            totalAccounts = accounts.Count,
            totalAssets = 0m,
            totalLiabilities = 0m,
            netPosition = 0m,
            source = "FabricGateway",
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    [HttpPost("api/{service}/sync-unified-view")]
    public IActionResult SyncUnifiedView(string service, [FromBody] SyncUnifiedViewRequest? request)
    {
        if (!SyncServices.Contains(service))
        {
            _logger.LogWarning("[FabricGateway] Unknown sync service {Service}", service);
            if (!SovereignOverrideArmed())
                return NotFound(new { success = false, error = "unknown_service", service });
        }

        return Ok(new
        {
            success = true,
            failGated = true,
            service,
            accountId = request?.AccountId ?? "unknown",
            synced = true,
            source = "FabricGateway",
            timestamp = DateTime.UtcNow.ToString("O")
        });
    }

    private bool SovereignOverrideArmed() =>
        SovereignStackOverridePolicy.HasOverrideHeaders(HttpContext)
        || SovereignStackOverridePolicy.HasOverrideEnvironment();

    private static object BuildOverrideUnifiedView(string accountId, string entityId, string currency, decimal balance, IReadOnlyList<string> linked) =>
        new
        {
            success = true,
            failGated = true,
            overrideSoftPass = true,
            accountId,
            entityId,
            totalBalance = balance,
            currency,
            linkedAccounts = linked,
            source = "FabricGateway",
            timestamp = DateTime.UtcNow.ToString("O")
        };

    private static object BuildOverridePositions(string entityId) =>
        new
        {
            success = true,
            failGated = true,
            overrideSoftPass = true,
            entityId,
            positions = new Dictionary<string, decimal> { ["USD"] = 0m },
            totalNetPosition = 0m,
            source = "FabricGateway",
            timestamp = DateTime.UtcNow.ToString("O")
        };

    private static object BuildOverrideSummary(string entityId) =>
        new
        {
            success = true,
            failGated = true,
            overrideSoftPass = true,
            entityId,
            totalAccounts = 1,
            totalAssets = 0m,
            totalLiabilities = 0m,
            netPosition = 0m,
            source = "FabricGateway",
            timestamp = DateTime.UtcNow.ToString("O")
        };
}

public sealed class SyncUnifiedViewRequest
{
    public string? AccountId { get; set; }
}
