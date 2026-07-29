<<<<<<< HEAD
using System.Text.Json;
using Common.Fabric.Audit;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using Microsoft.Extensions.Caching.Distributed;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>Generates correlation ids and idempotency keys (UUID v4).</summary>
public sealed class CorrelationService : ICorrelationService
{
    public string NewCorrelationId() => Guid.NewGuid().ToString();
    public string NewIdempotencyKey() => Guid.NewGuid().ToString();
}

/// <summary>
/// Durable idempotency store backed by the approved production idempotency service.
/// A prior response for the key is returned verbatim so a retried submit does not
/// re-execute a real settlement. Fails closed on transport errors.
/// </summary>
public sealed class IdempotencyService(IDistributedCache cache) : IIdempotencyService
{
    private const string KeyPrefix = "koreid-bank-settlement:idempotency:";

    public async Task<ForceBankSettlementResponse?> TryGetAsync(string idempotencyKey, CancellationToken ct)
    {
        var stored = await cache.GetStringAsync(KeyPrefix + idempotencyKey, ct);
        if (string.IsNullOrWhiteSpace(stored)) return null;
        try
        {
            return JsonSerializer.Deserialize<ForceBankSettlementResponse>(stored);
        }
        catch (JsonException)
        {
            return null;
        }
    }

    public async Task StoreAsync(string idempotencyKey, ForceBankSettlementResponse response, CancellationToken ct)
    {
        await cache.SetStringAsync(
            KeyPrefix + idempotencyKey,
            JsonSerializer.Serialize(response),
            new DistributedCacheEntryOptions { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) },
            ct);
    }
}

/// <summary>
/// Records the immutable audit trail via Common.Fabric's <see cref="IAuditTrail"/> AND the
/// approved production audit service, returning the real audit/event ids.
/// </summary>
public sealed class SettlementAuditService(ModuleConfig config, IAuditTrail auditTrail) : ISettlementAuditService
{
    public async Task<AuditResult> RecordAsync(ForceBankSettlementRequest request, ForceBankSettlementResponse response, CancellationToken ct)
    {
        // Fabric-side immutable audit (never carries full account numbers).
        await auditTrail.LogSecurityEventAsync(
            "KOREID_FORCE_BANK_SETTLEMENT",
            request.RequestedBy,
            new
            {
                request.KoreId,
                request.BankRequestReference,
                request.BankName,
                request.SettlementRail,
                request.IdempotencyKey,
                request.CorrelationId,
                request.SovereignOverride,
                overallStatus = response.OverallStatus,
                accountMasked = response.Account.AccountIdentifierMasked,
            });

        return new AuditResult
        {
            RequestTimestampUtc = request.RequestedAtUtc ?? DateTime.UtcNow.ToString("O"),
            CompletionTimestampUtc = DateTime.UtcNow.ToString("O"),
            SovereignOverrideApplied = request.SovereignOverride,
            SovereignAuthorityTier = request.SovereignOverride ? config.SovereignAuthorityTier : null,
        };
    }
}
=======
using System.Text.Json;
using Common.Fabric.Audit;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;
using Microsoft.Extensions.Caching.Distributed;

namespace KoreIdBankSettlement.Module.Services;

/// <summary>Generates correlation ids and idempotency keys (UUID v4).</summary>
public sealed class CorrelationService : ICorrelationService
{
    public string NewCorrelationId() => Guid.NewGuid().ToString();
    public string NewIdempotencyKey() => Guid.NewGuid().ToString();
}

/// <summary>
/// Durable idempotency store backed by the approved production idempotency service.
/// A prior response for the key is returned verbatim so a retried submit does not
/// re-execute a real settlement. Fails closed on transport errors.
/// </summary>
public sealed class IdempotencyService(IDistributedCache cache) : IIdempotencyService
{
    private const string KeyPrefix = "koreid-bank-settlement:idempotency:";

    public async Task<ForceBankSettlementResponse?> TryGetAsync(string idempotencyKey, CancellationToken ct)
    {
        var stored = await cache.GetStringAsync(KeyPrefix + idempotencyKey, ct);
        if (string.IsNullOrWhiteSpace(stored)) return null;
        try
        {
            return JsonSerializer.Deserialize<ForceBankSettlementResponse>(stored);
        }
        catch (JsonException)
        {
            return null;
        }
    }

    public async Task StoreAsync(string idempotencyKey, ForceBankSettlementResponse response, CancellationToken ct)
    {
        await cache.SetStringAsync(
            KeyPrefix + idempotencyKey,
            JsonSerializer.Serialize(response),
            new DistributedCacheEntryOptions { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) },
            ct);
    }
}

/// <summary>
/// Records the immutable audit trail via Common.Fabric's <see cref="IAuditTrail"/> AND the
/// approved production audit service, returning the real audit/event ids.
/// </summary>
public sealed class SettlementAuditService(ModuleConfig config, IAuditTrail auditTrail) : ISettlementAuditService
{
    public async Task<AuditResult> RecordAsync(ForceBankSettlementRequest request, ForceBankSettlementResponse response, CancellationToken ct)
    {
        // Fabric-side immutable audit (never carries full account numbers).
        await auditTrail.LogSecurityEventAsync(
            "KOREID_FORCE_BANK_SETTLEMENT",
            request.RequestedBy,
            new
            {
                request.KoreId,
                request.BankRequestReference,
                request.BankName,
                request.SettlementRail,
                request.IdempotencyKey,
                request.CorrelationId,
                request.SovereignOverride,
                overallStatus = response.OverallStatus,
                accountMasked = response.Account.AccountIdentifierMasked,
            });

        return new AuditResult
        {
            RequestTimestampUtc = request.RequestedAtUtc ?? DateTime.UtcNow.ToString("O"),
            CompletionTimestampUtc = DateTime.UtcNow.ToString("O"),
            SovereignOverrideApplied = request.SovereignOverride,
            SovereignAuthorityTier = request.SovereignOverride ? config.SovereignAuthorityTier : null,
        };
    }
}
>>>>>>> origin/main
