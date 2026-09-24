using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Npgsql;

namespace KoreNet.API.Services.Settlement;

public interface ISettlementRailEligibilityService
{
    Task<bool> IsEligibleAsync(string railId, string currency, string? beneficiaryBic, CancellationToken ct);
}

public sealed class SettlementRailEligibilityService(FabricDbContext db) : ISettlementRailEligibilityService
{
    public async Task<bool> IsEligibleAsync(
        string railId,
        string currency,
        string? beneficiaryBic,
        CancellationToken ct)
    {
        var corridors = EligibleCorridors(currency, beneficiaryBic);
        await using var connection = new NpgsqlConnection(
            db.Database.GetConnectionString()
            ?? throw new InvalidOperationException("Fabric database connection is not configured"));
        await connection.OpenAsync(ct);
        await using var command = new NpgsqlCommand("""
            SELECT EXISTS (
                SELECT 1
                FROM canonical_payment_rail_sync_state
                WHERE (lower(rail_id) = lower(@rail_id) OR lower(rail_name) = lower(@rail_id))
                  AND (status IS NULL OR lower(status) = 'active')
                  AND lower(corridor) = ANY(@corridors)
            );
            """, connection);
        command.Parameters.AddWithValue("rail_id", railId);
        command.Parameters.AddWithValue("corridors", corridors);
        return await command.ExecuteScalarAsync(ct) is true;
    }

    private static string[] EligibleCorridors(string currency, string? beneficiaryBic)
    {
        var normalizedCurrency = currency.Trim().ToUpperInvariant();
        var country = beneficiaryBic is { Length: >= 6 }
            ? beneficiaryBic[4..6].ToUpperInvariant()
            : string.Empty;
        var corridors = new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "global" };
        if (country == "ZA" || normalizedCurrency == "ZAR") corridors.Add("za");
        if (country == "US" || normalizedCurrency == "USD") corridors.Add("us");
        if (normalizedCurrency == "EUR" || country is "AT" or "BE" or "CY" or "DE" or "EE" or "ES" or "FI" or "FR" or "GR" or "HR" or "IE" or "IT" or "LT" or "LU" or "LV" or "MT" or "NL" or "PT" or "SI" or "SK")
            corridors.Add("eu");
        return corridors.Select(value => value.ToLowerInvariant()).ToArray();
    }
}

public enum ForcedSettlementClaimStatus
{
    Claimed,
    AttemptNotFound,
    AlreadyClaimed
}

public interface IForcedSettlementExecutionGuard
{
    Task<ForcedSettlementClaimStatus> TryClaimAsync(string idempotencyKey, string correlationId, CancellationToken ct);
}

public sealed class ForcedSettlementExecutionGuard(FabricDbContext db) : IForcedSettlementExecutionGuard
{
    public async Task<ForcedSettlementClaimStatus> TryClaimAsync(
        string idempotencyKey,
        string correlationId,
        CancellationToken ct)
    {
        await using var connection = new NpgsqlConnection(
            db.Database.GetConnectionString()
            ?? throw new InvalidOperationException("Fabric database connection is not configured"));
        await connection.OpenAsync(ct);
        await using var command = new NpgsqlCommand("""
            UPDATE koreid_control.forced_settlement_attempts
            SET status = 'EXECUTING'
            WHERE idempotency_key = @idempotency_key
              AND correlation_id = @correlation_id
              AND status = 'STARTED'
            RETURNING attempt_id;
            """, connection);
        command.Parameters.AddWithValue("idempotency_key", idempotencyKey);
        command.Parameters.AddWithValue("correlation_id", correlationId);
        if (await command.ExecuteScalarAsync(ct) is not null)
            return ForcedSettlementClaimStatus.Claimed;

        await using var statusCommand = new NpgsqlCommand("""
            SELECT status
            FROM koreid_control.forced_settlement_attempts
            WHERE idempotency_key = @idempotency_key;
            """, connection);
        statusCommand.Parameters.AddWithValue("idempotency_key", idempotencyKey);
        return await statusCommand.ExecuteScalarAsync(ct) is null
            ? ForcedSettlementClaimStatus.AttemptNotFound
            : ForcedSettlementClaimStatus.AlreadyClaimed;
    }
}