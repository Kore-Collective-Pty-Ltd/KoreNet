using System.Text.Json;
using Common.Fabric.Messaging;
using KoreNet.Common.Persistence;

namespace KoreID.Module.Services;

public sealed record KoreIdOutboxDelivery(
    string EventId, Guid LeaseId, int Attempts, KoreIdEventEnvelope<JsonElement> Envelope);

public sealed partial class SqlKoreIdEntanglementStore
{
    public async Task<KoreIdOutboxDelivery?> ClaimEventAsync(CancellationToken ct = default)
    {
        var leaseId = Guid.NewGuid();
        string? eventId = null, pairingId = null, eventType = null;
        int attempts = 0;
        await using (var connection = KoreDb.CreateResolved(_connectionString))
        {
            await connection.OpenAsync(ct);
            await using var transaction = await connection.BeginTransactionAsync(ct);
            await using var claim = connection.Command("""
                ;WITH candidate AS (
                    SELECT TOP 1 pending.tenant_id, pending.pairing_id, pending.event_type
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
                SET lease_id = @lease,
                    lease_until_utc = DATEADD(MINUTE, 2, SYSUTCDATETIME()),
                    attempts = pending.attempts + 1
                OUTPUT inserted.event_id, inserted.attempts,
                       inserted.pairing_id, inserted.event_type
                FROM koreid.entanglement_outbox pending
                JOIN candidate c
                  ON pending.tenant_id = c.tenant_id
                 AND pending.pairing_id = c.pairing_id
                 AND pending.event_type = c.event_type
                """, transaction);
            claim.AddParam("tenant", _tenantId);
            claim.AddParam("lease", leaseId);
            await using (var reader = await claim.ExecuteReaderAsync(ct))
            {
                if (await reader.ReadAsync(ct))
                {
                    eventId = reader.GetString(0);
                    attempts = reader.GetInt32(1);
                    pairingId = reader.GetString(2);
                    eventType = reader.GetString(3);
                }
            }
            if (eventId is null)
            {
                await transaction.RollbackAsync(ct);
                return null;
            }

            string? evidence = null;
            await using (var auditCmd = connection.Command("""
                SELECT audit.evidence
                FROM koreid.entanglement_audit audit
                JOIN koreid.entanglement_outbox pending
                  ON pending.tenant_id = audit.tenant_id
                 AND pending.pairing_id = audit.pairing_id
                 AND pending.event_type = audit.event_type
                WHERE pending.tenant_id = @tenant
                  AND pending.pairing_id = @pairing
                  AND pending.event_type = @eventType
                  AND pending.event_id = @eventId
                  AND pending.lease_id = @lease
                """, transaction))
            {
                auditCmd.AddParam("tenant", _tenantId);
                auditCmd.AddParam("pairing", pairingId);
                auditCmd.AddParam("eventType", eventType);
                auditCmd.AddParam("eventId", eventId);
                auditCmd.AddParam("lease", leaseId);
                evidence = await auditCmd.ExecuteScalarAsync(ct) as string;
            }
            await transaction.CommitAsync(ct);
            if (evidence is null)
                throw new InvalidOperationException("KoreID outbox evidence is malformed.");
            var envelope = JsonSerializer.Deserialize<KoreIdEventEnvelope<JsonElement>>(evidence)
                ?? throw new InvalidOperationException("KoreID outbox evidence is malformed.");
            if (envelope.KoreId != eventId || string.IsNullOrWhiteSpace(envelope.SenderKoreId)
                || string.IsNullOrWhiteSpace(envelope.CorrelationId))
                throw new InvalidOperationException("KoreID outbox identity is invalid.");
            return new(eventId, leaseId, attempts, envelope);
        }
    }

    public Task<bool> CompleteEventAsync(KoreIdOutboxDelivery delivery, CancellationToken ct = default) =>
        UpdateDeliveryAsync(delivery, null, ct);

    public Task<bool> RetryEventAsync(KoreIdOutboxDelivery delivery, string errorCode, CancellationToken ct = default) =>
        UpdateDeliveryAsync(delivery, errorCode, ct);

    private async Task<bool> UpdateDeliveryAsync(KoreIdOutboxDelivery delivery, string? errorCode, CancellationToken ct)
    {
        await using var connection = KoreDb.CreateResolved(_connectionString);
        await connection.OpenAsync(ct);
        var sql = errorCode is null ? """
            UPDATE koreid.entanglement_outbox SET published_at_utc = SYSUTCDATETIME(),
                lease_id = NULL, lease_until_utc = NULL, last_error_code = NULL
            WHERE tenant_id = @tenant AND event_id = @event AND lease_id = @lease
              AND published_at_utc IS NULL AND lease_until_utc > SYSUTCDATETIME()
            """ : """
            UPDATE koreid.entanglement_outbox SET
                next_attempt_at_utc = DATEADD(SECOND,
                    CASE WHEN attempts * 5 > 300 THEN 300 ELSE attempts * 5 END,
                    SYSUTCDATETIME()),
                lease_id = NULL, lease_until_utc = NULL, last_error_code = @error
            WHERE tenant_id = @tenant AND event_id = @event AND lease_id = @lease
              AND published_at_utc IS NULL AND lease_until_utc > SYSUTCDATETIME()
            """;
        await using var command = connection.Command(sql, null);
        command.AddParam("tenant", _tenantId);
        command.AddParam("event", delivery.EventId);
        command.AddParam("lease", delivery.LeaseId);
        if (errorCode is not null) command.AddParam("error", errorCode);
        return await command.ExecuteNonQueryAsync(ct) == 1;
    }
}
