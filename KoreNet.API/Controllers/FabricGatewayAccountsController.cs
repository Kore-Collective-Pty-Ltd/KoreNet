using System.Text.Json;
using Common.Fabric.Security;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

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
    private readonly FabricDbContext _db;
    private readonly ILogger<FabricGatewayAccountsController> _logger;

    public FabricGatewayAccountsController(
        FabricGatewayAccountCatalog catalog,
        FabricDbContext db,
        ILogger<FabricGatewayAccountsController> logger)
    {
        _catalog = catalog;
        _db = db;
        _logger = logger;
    }

    [HttpGet("api/accounts/entities")]
    public async Task<IActionResult> ListEntities(CancellationToken ct)
    {
        try
        {
            var entities = await _db.LinkedBankAccounts
                .AsNoTracking()
                .Where(account => account.Id != "" && account.VaultId != "" && account.KoreId != "" && account.AccountNumber != "")
                .OrderBy(account => account.Id)
                .Select(account => account.Id)
                .Distinct()
                .ToListAsync(ct);

            return Ok(entities);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[FabricGateway] Linked-account entity discovery failed");
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "entity_provider_unavailable",
                detail = "Linked bank account entities could not be read from the authoritative store."
            });
        }
    }

    [HttpGet("api/accounts/{accountId}/unified-view")]
    public async Task<IActionResult> GetUnifiedView(string accountId, CancellationToken ct)
    {
        try
        {
            var linked = await FindLinkedSnapshotByIdAsync(accountId, ct);
            if (linked != null)
            {
                var vaultAccounts = await FindLinkedSnapshotsAsync(linked.VaultId, ct);
                var linkedAccounts = vaultAccounts
                    .Select(account => account.Id)
                    .Distinct(StringComparer.OrdinalIgnoreCase)
                    .OrderBy(account => account, StringComparer.OrdinalIgnoreCase)
                    .ToList();
                if (!linkedAccounts.Contains(linked.Id, StringComparer.OrdinalIgnoreCase))
                {
                    linkedAccounts.Insert(0, linked.Id);
                }

                return Ok(new
                {
                    success = true,
                    accountId = linked.Id,
                    entityId = linked.VaultId,
                    totalBalance = linked.AvailableBalance,
                    currency = linked.Currency,
                    linkedAccounts,
                    balanceSource = linked.BalanceSource,
                    isReconciled = linked.IsReconciled,
                    readAtUtc = DateTime.UtcNow
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[FabricGateway] Linked-account unified view failed for {AccountId}", accountId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "balance_provider_unavailable",
                accountId,
                detail = "The authoritative linked-account balance store could not be read."
            });
        }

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
            detail = "Account metadata exists outside the linked-account store, but no acknowledgement-capable balance provider is registered."
        });
    }

    [HttpGet("api/accounts/entity/{entityId}/positions")]
    public async Task<IActionResult> GetEntityPositions(string entityId, CancellationToken ct)
    {
        try
        {
            var linkedAccounts = await FindLinkedSnapshotsAsync(entityId, ct);
            if (linkedAccounts.Count > 0)
            {
                var positions = linkedAccounts
                    .GroupBy(account => account.Currency, StringComparer.OrdinalIgnoreCase)
                    .ToDictionary(
                        group => group.Key.ToUpperInvariant(),
                        group => group.Sum(account => account.AvailableBalance),
                        StringComparer.OrdinalIgnoreCase);

                return Ok(new
                {
                    success = true,
                    entityId,
                    positions,
                    accountCount = linkedAccounts.Count,
                    readAtUtc = DateTime.UtcNow
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[FabricGateway] Linked-account positions failed for {EntityId}", entityId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "positions_provider_unavailable",
                entityId,
                detail = "The authoritative linked-account positions store could not be read."
            });
        }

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
            detail = "Entity metadata exists outside the linked-account store, but no acknowledgement-capable positions provider is registered."
        });
    }

    [HttpGet("api/accounts/entity/{entityId}/summary")]
    public async Task<IActionResult> GetEntitySummary(string entityId, CancellationToken ct)
    {
        try
        {
            var linkedAccounts = await FindLinkedSnapshotsAsync(entityId, ct);
            if (linkedAccounts.Count > 0)
            {
                var positions = linkedAccounts
                    .GroupBy(account => account.Currency, StringComparer.OrdinalIgnoreCase)
                    .ToDictionary(
                        group => group.Key.ToUpperInvariant(),
                        group => group.Sum(account => account.AvailableBalance),
                        StringComparer.OrdinalIgnoreCase);

                if (positions.Count != 1)
                {
                    return StatusCode(StatusCodes.Status409Conflict, new
                    {
                        success = false,
                        error = "mixed_currency_summary_not_additive",
                        entityId,
                        positions,
                        totalAccounts = linkedAccounts.Count,
                        detail = "A single numeric summary is not additive across currencies; use positions by currency."
                    });
                }

                var position = positions.Single();
                var totalAssets = linkedAccounts
                    .Where(account => account.AvailableBalance > 0m)
                    .Sum(account => account.AvailableBalance);
                var totalLiabilities = linkedAccounts
                    .Where(account => account.AvailableBalance < 0m)
                    .Sum(account => decimal.Negate(account.AvailableBalance));

                return Ok(new
                {
                    success = true,
                    entityId,
                    totalAccounts = linkedAccounts.Count,
                    currency = position.Key,
                    totalAssets,
                    totalLiabilities,
                    netPosition = position.Value,
                    positions,
                    readAtUtc = DateTime.UtcNow
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[FabricGateway] Linked-account summary failed for {EntityId}", entityId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "summary_provider_unavailable",
                entityId,
                detail = "The authoritative linked-account summary store could not be read."
            });
        }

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
            detail = "Entity metadata exists outside the linked-account store, but no acknowledgement-capable financial summary provider is registered."
        });
    }

    [HttpPost("api/{service}/sync-unified-view")]
    public async Task<IActionResult> SyncUnifiedView(string service, [FromBody] SyncUnifiedViewRequest? request, CancellationToken ct)
    {
        if (!SyncServices.Contains(service))
        {
            _logger.LogWarning("[FabricGateway] Unknown sync service {Service}", service);
            return NotFound(new { success = false, error = "unknown_service", service });
        }

        if (string.IsNullOrWhiteSpace(request?.AccountId))
        {
            return BadRequest(new { success = false, error = "account_id_required", service });
        }

        var accountId = request.AccountId.Trim();
        try
        {
            var linked = await FindLinkedSnapshotByIdAsync(accountId, ct);
            if (linked == null)
            {
                return NotFound(new { success = false, error = "account_not_found", service, accountId });
            }

            var now = DateTime.UtcNow;
            var receiptId = Guid.NewGuid();
            var correlationId = Request.Headers.TryGetValue("X-Correlation-ID", out var correlationValues)
                ? correlationValues.FirstOrDefault()
                : null;
            var details = JsonSerializer.Serialize(new
            {
                service,
                correlationId,
                acknowledgement = "durable_audit_event"
            });
            if (details.Length > 255)
            {
                details = JsonSerializer.Serialize(new { service, acknowledgement = "durable_audit_event" });
            }

            _db.AuditEvents.Add(new AuditEventEntity
            {
                Id = receiptId,
                EventType = "UnifiedViewSync",
                EntityId = linked.Id,
                EntityType = "LinkedBankAccount",
                Action = service,
                UserId = User?.FindFirst("sub")?.Value ?? User?.Identity?.Name ?? "fabric-gateway",
                DetailsJson = details,
                Timestamp = now,
                CreatedAt = now
            });
            await _db.SaveChangesAsync(ct);

            return Ok(new
            {
                success = true,
                service,
                accountId = linked.Id,
                syncReceiptId = receiptId,
                acknowledgement = "durable_audit_event",
                synchronizedAtUtc = now
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[FabricGateway] Unified-view sync acknowledgement failed for {Service} {AccountId}", service, accountId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "sync_provider_unavailable",
                service,
                accountId,
                detail = "The durable unified-view sync acknowledgement could not be written."
            });
        }
    }

    private async Task<LinkedAccountSnapshot?> FindLinkedSnapshotByIdAsync(string accountId, CancellationToken ct)
    {
        var key = accountId.Trim();
        var entity = await _db.LinkedBankAccounts
            .AsNoTracking()
            .FirstOrDefaultAsync(account => account.Id == key, ct);
        if (entity == null)
        {
            return null;
        }

        return (await WithNostroBalancesAsync(new[] { entity }, ct)).Single();
    }

    private async Task<List<LinkedAccountSnapshot>> FindLinkedSnapshotsAsync(string key, CancellationToken ct)
    {
        var normalized = key.Trim();
        var rows = await _db.LinkedBankAccounts
            .AsNoTracking()
            .Where(account => account.Id == normalized || account.VaultId == normalized || account.KoreId == normalized)
            .OrderBy(account => account.Id)
            .ToListAsync(ct);
        return await WithNostroBalancesAsync(rows, ct);
    }

    private async Task<List<LinkedAccountSnapshot>> WithNostroBalancesAsync(
        IReadOnlyCollection<LinkedBankAccountEntity> rows,
        CancellationToken ct)
    {
        if (rows.Count == 0)
        {
            return new List<LinkedAccountSnapshot>();
        }

        var accountNumbers = rows
            .Select(account => account.AccountNumber)
            .Where(accountNumber => !string.IsNullOrWhiteSpace(accountNumber))
            .Distinct()
            .ToList();
        var nostros = await _db.NostroAccounts
            .AsNoTracking()
            .Where(account => account.IsActive && accountNumbers.Contains(account.AccountNumber))
            .ToListAsync(ct);

        return rows.Select(row =>
        {
            var nostro = nostros
                .Where(account =>
                    string.Equals(account.AccountNumber, row.AccountNumber, StringComparison.Ordinal) &&
                    string.Equals(account.SwiftCode, row.SwiftCode ?? string.Empty, StringComparison.OrdinalIgnoreCase) &&
                    string.Equals(account.Currency, row.Currency, StringComparison.OrdinalIgnoreCase))
                .OrderByDescending(account => account.UpdatedAt)
                .FirstOrDefault();

            return new LinkedAccountSnapshot(
                row.Id,
                row.VaultId,
                row.KoreId,
                row.Role,
                row.AccountNumber,
                row.Currency,
                row.SwiftCode ?? string.Empty,
                nostro == null ? row.AvailableBalance : Convert.ToDecimal(nostro.CurrentBalance),
                nostro == null ? row.PendingBalance : Convert.ToDecimal(nostro.PendingAmount),
                nostro?.IsReconciled ?? row.IsReconciled,
                nostro == null ? "fabric.linked_bank_accounts" : "fabric.nostro_accounts");
        }).ToList();
    }

    private sealed record LinkedAccountSnapshot(
        string Id,
        string VaultId,
        string KoreId,
        string Role,
        string AccountNumber,
        string Currency,
        string SwiftCode,
        decimal AvailableBalance,
        decimal PendingBalance,
        bool IsReconciled,
        string BalanceSource);
}

public sealed class SyncUnifiedViewRequest
{
    public string? AccountId { get; set; }
}
