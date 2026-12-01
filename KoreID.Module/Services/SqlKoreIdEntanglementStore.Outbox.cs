using System.Text.Json;
using Common.Fabric.Messaging;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreID.Module.Services;

public sealed record KoreIdOutboxDelivery(
    string EventId, Guid LeaseId, int Attempts, KoreIdEventEnvelope<JsonElement> Envelope);

public sealed partial class SqlKoreIdEntanglementStore
{
    public async Task<KoreIdOutboxDelivery?> ClaimEventAsync(CancellationToken ct = default)
    {
        await using var connection = KoreDb.CreateResolved(_connectionString, _configuration, "KoreId");
        await connection.OpenAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = """
            WITH candidate AS (
                SELECT TOP (1) pending.tenant_id, pending.pairing_id, pending.event_type
                FROM koreid.entanglement_outbox pending WITH (UPDLOCK, READPAST)
                WHERE pending.tenant_id = @tenant AND pending.published_at_utc IS NULL
                  AND pending.next_attempt_at_utc <= SYSUTCDATETIME()
                  AND (pending.lease_until_utc IS NULL OR pending.lease_until_utc <= SYSUTCDATETIME())
                  AND NOT EXISTS (
                      SELECT 1 FROM koreid.entanglement_outbox predecessor
                      WHERE predecessor.tenant_id = pending.tenant_id
                        AND predecessor.pairing_id = pending.pairing_id
                        AND predecessor.event_type = 'KoreIdEntanglement.Created'
                        AND pending.event_type = 'KoreIdEntanglement.Revoked'
                        AND predecessor.published_at_utc IS NULL
                  )
                ORDER BY pending.created_at_utc, pending.event_id
            )
            UPDATE pending
            SET lease_id = @lease, lease_until_utc = DATEADD(minute, 2, SYSUTCDATETIME()),
                attempts = pending.attempts + 1
            OUTPUT inserted.event_id, inserted.attempts, audit.evidence
            FROM koreid.entanglement_outbox pending
            JOIN candidate
              ON candidate.tenant_id = pending.tenant_id
             AND candidate.pairing_id = pending.pairing_id
             AND candidate.event_type = pending.event_type
            JOIN koreid.entanglement_audit audit
              ON audit.tenant_id = pending.tenant_id
             AND audit.pairing_id = pending.pairing_id
             AND audit.event_type = pending.event_type
            """;
        var leaseId = Guid.NewGuid();
        command.AddParam("tenant", _tenantId);
        command.AddParam("lease", leaseId);
        await using var reader = await command.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        var envelope = JsonSerializer.Deserialize<KoreIdEventEnvelope<JsonElement>>(reader.GetString(2))
            ?? throw new InvalidOperationException("KoreID outbox evidence is malformed.");
        if (envelope.KoreId != reader.GetString(0) || string.IsNullOrWhiteSpace(envelope.SenderKoreId)
            || string.IsNullOrWhiteSpace(envelope.CorrelationId))
            throw new InvalidOperationException("KoreID outbox identity is invalid.");
        return new(reader.GetString(0), leaseId, reader.GetInt32(1), envelope);
    }

    public Task<bool> CompleteEventAsync(KoreIdOutboxDelivery delivery, CancellationToken ct = default) =>
        UpdateDeliveryAsync(delivery, null, ct);

    public Task<bool> RetryEventAsync(KoreIdOutboxDelivery delivery, string errorCode, CancellationToken ct = default) =>
        UpdateDeliveryAsync(delivery, errorCode, ct);

    private async Task<bool> UpdateDeliveryAsync(KoreIdOutboxDelivery delivery, string? errorCode, CancellationToken ct)
    {
        await using var connection = KoreDb.CreateResolved(_connectionString, _configuration, "KoreId");
        await connection.OpenAsync(ct);
        await using var command = connection.CreateCommand();
        command.CommandText = errorCode is null ? """
            UPDATE koreid.entanglement_outbox SET published_at_utc = SYSUTCDATETIME(),
                lease_id = NULL, lease_until_utc = NULL, last_error_code = NULL
            WHERE tenant_id = @tenant AND event_id = @event AND lease_id = @lease
              AND published_at_utc IS NULL AND lease_until_utc > SYSUTCDATETIME()
            """ : """
            UPDATE koreid.entanglement_outbox SET
                next_attempt_at_utc = DATEADD(SECOND, CASE WHEN attempts * 5 > 300 THEN 300 ELSE attempts * 5 END, SYSUTCDATETIME()),
                lease_id = NULL, lease_until_utc = NULL, last_error_code = @error
            WHERE tenant_id = @tenant AND event_id = @event AND lease_id = @lease
              AND published_at_utc IS NULL AND lease_until_utc > SYSUTCDATETIME()
            """;
        command.AddParam("tenant", _tenantId);
        command.AddParam("event", delivery.EventId);
        command.AddParam("lease", delivery.LeaseId);
        if (errorCode is not null) command.AddParam("error", errorCode);
        return await command.ExecuteNonQueryAsync(ct) == 1;
    }
}
