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
        var entities = _catalog.GetLinkedEntityIds();
        return Ok(entities);
    }

    [HttpGet("api/accounts/{accountId}/unified-view")]
    public IActionResult GetUnifiedView(string accountId)
    {
        var linked = _catalog.FindLinkedAccount(accountId);
        if (linked == null)
        {
            // Also accept an entity id — resolves to that entity's account set.
            var entityAccounts = _catalog.GetLinkedAccountsForEntity(accountId);
            if (entityAccounts.Count > 0)
                return Ok(BuildEntityView(accountId.Trim(), entityAccounts));

            var account = _catalog.FindAccount(accountId)
                ?? _catalog.MatchEntity(accountId).FirstOrDefault()
                ?? (BankBridgeAccountDetailsService.SovereignProbeKeys.Contains(accountId.Trim())
                    ? FabricGatewayAccountCatalog.BuildSovereignProbeAccount(accountId)
                    : null);
            if (account == null)
                return NotFound(new { success = false, error = "account_not_found", accountId });

            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "balance_provider_unavailable",
                accountId = account.AccountId,
                detail = "Account metadata exists, but it is not an onboarded linked account — no balance provider."
            });
        }

        var siblings = _catalog.GetLinkedAccountsForEntity(linked.EntityId);
        return Ok(BuildEntityView(linked.EntityId, siblings, primaryAccountId: linked.Id));
    }

    private object BuildEntityView(
        string entityId,
        IReadOnlyList<LinkedBankAccountRecord> accounts,
        string? primaryAccountId = null)
    {
        var primary = primaryAccountId != null
            ? accounts.FirstOrDefault(a => string.Equals(a.Id, primaryAccountId, StringComparison.OrdinalIgnoreCase)) ?? accounts[0]
            : accounts[0];
        var currency = string.IsNullOrWhiteSpace(primary.Currency) ? "USD" : primary.Currency;
        var balance = accounts
            .Where(a => string.Equals(a.Currency, currency, StringComparison.OrdinalIgnoreCase))
            .Sum(a => a.AvailableBalance);
        return new
        {
            accountId = primary.Id,
            entityId,
            totalBalance = balance,
            currency,
            linkedAccounts = accounts
                .Select(a => a.Id)
                .Where(id => !string.Equals(id, primary.Id, StringComparison.OrdinalIgnoreCase))
                .ToList(),
            accountCount = accounts.Count,
            source = "linked_bank_accounts"
        };
    }

    [HttpGet("api/accounts/entity/{entityId}/positions")]
    public IActionResult GetEntityPositions(string entityId)
    {
        var accounts = _catalog.GetLinkedAccountsForEntity(entityId);
        if (accounts.Count == 0)
        {
            var fallback = _catalog.MatchEntity(entityId);
            if (fallback.Count == 0)
                return NotFound(new { success = false, error = "entity_not_found", entityId });
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "positions_provider_unavailable",
                entityId,
                accountCount = fallback.Count,
                detail = "Entity metadata exists, but it has no onboarded linked accounts."
            });
        }

        // Single-currency position (contract): group by currency and report each currency's
        // recorded available balance. The orchestrator requires exactly one position, so
        // multi-currency entities report their primary (highest-balance) currency.
        var byCurrency = accounts
            .GroupBy(a => string.IsNullOrWhiteSpace(a.Currency) ? "USD" : a.Currency)
            .ToDictionary(g => g.Key, g => g.Sum(a => a.AvailableBalance));
        var primaryCurrency = byCurrency.OrderByDescending(kv => kv.Value).First().Key;
        return Ok(new
        {
            entityId,
            positions = new Dictionary<string, decimal> { [primaryCurrency] = byCurrency[primaryCurrency] },
            allCurrencies = byCurrency,
            accountCount = accounts.Count,
            source = "linked_bank_accounts"
        });
    }

    [HttpGet("api/accounts/entity/{entityId}/summary")]
    public IActionResult GetEntitySummary(string entityId)
    {
        var accounts = _catalog.GetLinkedAccountsForEntity(entityId);
        if (accounts.Count == 0)
        {
            var fallback = _catalog.MatchEntity(entityId);
            if (fallback.Count == 0)
                return NotFound(new { success = false, error = "entity_not_found", entityId });
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "summary_provider_unavailable",
                entityId,
                totalAccounts = fallback.Count,
                detail = "Entity metadata exists, but it has no onboarded linked accounts."
            });
        }

        var assets = accounts.Where(a => a.AvailableBalance > 0).Sum(a => a.AvailableBalance);
        var liabilities = accounts.Where(a => a.AvailableBalance < 0).Sum(a => -a.AvailableBalance);
        return Ok(new
        {
            entityId,
            totalAccounts = accounts.Count,
            totalAssets = assets,
            totalLiabilities = liabilities,
            source = "linked_bank_accounts"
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

        var accountId = request?.AccountId?.Trim() ?? string.Empty;
        if (string.IsNullOrEmpty(accountId))
            return BadRequest(new { success = false, error = "missing_account_id", service });

        // Acknowledgement semantics: the unified-view store accepts a sync only for
        // accounts it can actually resolve — unknown ids fail closed with 404.
        var known = _catalog.FindLinkedAccount(accountId)
            ?? (object?)_catalog.FindAccount(accountId);
        if (known == null)
        {
            _logger.LogWarning("[FabricGateway] Sync rejected — unknown account {AccountId} for {Service}", accountId, service);
            return NotFound(new { success = false, error = "account_not_found", service, accountId });
        }

        _logger.LogInformation("[FabricGateway] Unified-view sync acknowledged by {Service} for {AccountId}", service, accountId);
        return Ok(new
        {
            success = true,
            acknowledged = true,
            service,
            accountId,
            syncedAt = DateTime.UtcNow.ToString("O"),
            source = "linked_bank_accounts"
        });
    }
}

public sealed class SyncUnifiedViewRequest
{
    public string? AccountId { get; set; }
}
