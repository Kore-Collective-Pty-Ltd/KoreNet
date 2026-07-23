using System.Text.Json;
using Common.Fabric.Audit;
using KoreIdBankSettlement.Module.Config;
using KoreIdBankSettlement.Module.Models;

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
public sealed class IdempotencyService(DownstreamHttpClient http, ModuleConfig config) : IIdempotencyService
{
    public async Task<ForceBankSettlementResponse?> TryGetAsync(string idempotencyKey, CancellationToken ct)
    {
        var res = await http.GetAsync(config.IdempotencyBaseUrl, $"/api/v1/idempotency/{Uri.EscapeDataString(idempotencyKey)}", idempotencyKey, ct);
        if (res.StatusCode == 404) return null;
        if (!res.IsSuccess) return null;
        if (res.Body.ValueKind != JsonValueKind.Object) return null;
        if (!res.Body.TryGetProperty("response", out var stored) || stored.ValueKind != JsonValueKind.Object) return null;
        try
        {
            return JsonSerializer.Deserialize<ForceBankSettlementResponse>(stored.GetRawText());
        }
        catch (JsonException)
        {
            return null;
        }
    }

    public async Task StoreAsync(string idempotencyKey, ForceBankSettlementResponse response, CancellationToken ct)
    {
        await http.PostAsync(
            config.IdempotencyBaseUrl,
            "/api/v1/idempotency",
            new { idempotencyKey, response },
            response.CorrelationId, ct);
    }
}

/// <summary>
/// Records the immutable audit trail via Common.Fabric's <see cref="IAuditTrail"/> AND the
/// approved production audit service, returning the real audit/event ids.
/// </summary>
public sealed class SettlementAuditService(DownstreamHttpClient http, ModuleConfig config, IAuditTrail auditTrail) : ISettlementAuditService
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
                request.IdempotencyKey,
                request.CorrelationId,
                request.SovereignOverride,
                overallStatus = response.OverallStatus,
                accountMasked = response.Account.AccountIdentifierMasked,
            });

        var res = await http.PostAsync(
            config.AuditBaseUrl,
            "/api/v1/audit/settlement",
            new
            {
                request.KoreId,
                request.RequestedBy,
                request.BankRequestReference,
                request.IdempotencyKey,
                request.CorrelationId,
                overallStatus = response.OverallStatus,
                sovereignOverride = request.SovereignOverride,
                sovereignAuthorityTier = request.SovereignOverride ? config.SovereignAuthorityTier : null,
                settlementReference = response.Settlement.SettlementReference,
                bankSearchableReference = response.BankAcknowledgement.BankSearchableReference
                                          ?? response.Settlement.BankSearchableReference,
            },
            request.CorrelationId, ct);

        return new AuditResult
        {
            AuditRecordId = res.GetString("auditRecordId", "audit_record_id"),
            ImmutableEventId = res.GetString("immutableEventId", "immutable_event_id"),
            RequestTimestampUtc = request.RequestedAtUtc ?? DateTime.UtcNow.ToString("O"),
            CompletionTimestampUtc = DateTime.UtcNow.ToString("O"),
            SovereignOverrideApplied = request.SovereignOverride,
            SovereignAuthorityTier = request.SovereignOverride ? config.SovereignAuthorityTier : null,
        };
    }
}
