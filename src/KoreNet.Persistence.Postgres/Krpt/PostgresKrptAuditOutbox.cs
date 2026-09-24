using KoreNet.Persistence.Postgres.Abstractions;
using Microsoft.Extensions.Logging;
using Npgsql;
using NpgsqlTypes;

namespace KoreNet.Persistence.Postgres.Krpt;

public sealed class PostgresKrptAuditOutbox(NpgsqlDataSource dataSource, ILogger<PostgresKrptAuditOutbox> logger)
{
    public const string DeliveryEventType = "krpt.uetr.audit.delivery.v1";
    public const string DeliveryTopic = "krpt-uetr-audit";

    public async Task<Guid> EnqueueAsync(OutboxMessage message, CancellationToken ct = default)
    {
        ArgumentNullException.ThrowIfNull(message);
        if (message.TenantId == Guid.Empty || message.EventType != DeliveryEventType ||
            string.IsNullOrWhiteSpace(message.CorrelationId) || message.CorrelationId.Length > 128 ||
            string.IsNullOrWhiteSpace(message.IdempotencyKey) || message.IdempotencyKey.Length > 256 ||
            message.Topic != DeliveryTopic)
            throw new ArgumentException("A tenant-bound KRPT audit delivery and idempotency key are required.", nameof(message));

        await using var command = dataSource.CreateCommand("""
            INSERT INTO public.outbox_messages
                (id, tenant_id, event_type, topic, payload, correlation_id, idempotency_key, created_at, status, retry_count)
            VALUES ($1, $2, $3, $4, $5, $6, $7, CURRENT_TIMESTAMP, 'pending', 0)
            ON CONFLICT (idempotency_key) WHERE idempotency_key IS NOT NULL
            DO UPDATE SET idempotency_key = EXCLUDED.idempotency_key
            WHERE outbox_messages.tenant_id = EXCLUDED.tenant_id
                AND outbox_messages.event_type = EXCLUDED.event_type
                AND outbox_messages.topic = EXCLUDED.topic
                AND outbox_messages.payload = EXCLUDED.payload
                AND outbox_messages.correlation_id = EXCLUDED.correlation_id
            RETURNING id
            """);
        command.Parameters.AddWithValue(Guid.NewGuid());
        command.Parameters.AddWithValue(message.TenantId);
        command.Parameters.AddWithValue(message.EventType);
        command.Parameters.AddWithValue(message.Topic);
        command.Parameters.AddWithValue(NpgsqlDbType.Jsonb, message.Payload);
        command.Parameters.AddWithValue(message.CorrelationId);
        command.Parameters.AddWithValue(message.IdempotencyKey);
        return await command.ExecuteScalarAsync(ct) is Guid id
            ? id : throw new InvalidOperationException("KRPT audit idempotency key conflicts with an existing delivery.");
    }

    public async Task<bool> DeliverNextAsync(
        Guid tenantId, Func<OutboxMessage, CancellationToken, Task> deliver, int maxAttempts, CancellationToken ct = default)
    {
        if (tenantId == Guid.Empty)
            throw new ArgumentException("A trusted tenant is required.", nameof(tenantId));
        ArgumentNullException.ThrowIfNull(deliver);
        ArgumentOutOfRangeException.ThrowIfLessThan(maxAttempts, 1);
        await using var connection = await dataSource.OpenConnectionAsync(ct);
        await using var transaction = await connection.BeginTransactionAsync(ct);
        await using var claim = new NpgsqlCommand("""
            SELECT id, payload::text, correlation_id, topic, idempotency_key, retry_count
            FROM public.outbox_messages
            WHERE tenant_id = $1 AND event_type = $2 AND topic = $3 AND status = 'pending'
            ORDER BY created_at, id
            LIMIT 1 FOR UPDATE SKIP LOCKED
            """, connection, transaction);
        claim.Parameters.AddWithValue(tenantId);
        claim.Parameters.AddWithValue(DeliveryEventType);
        claim.Parameters.AddWithValue(DeliveryTopic);
        OutboxMessage message;
        await using (var reader = await claim.ExecuteReaderAsync(ct))
        {
            if (!await reader.ReadAsync(ct))
                return false;
            message = new OutboxMessage
            {
                Id = reader.GetGuid(0), TenantId = tenantId, EventType = DeliveryEventType,
                Payload = reader.GetString(1), CorrelationId = reader.GetString(2), Topic = reader.GetString(3),
                IdempotencyKey = reader.IsDBNull(4) ? null : reader.GetString(4), RetryCount = reader.GetInt32(5),
            };
        }

        var alreadyExhausted = message.RetryCount >= maxAttempts;
        var deliveryFailed = alreadyExhausted;
        try
        {
            if (!alreadyExhausted)
                await deliver(message, ct).WaitAsync(ct);
            ct.ThrowIfCancellationRequested();
        }
        catch (Exception) when (!ct.IsCancellationRequested)
        {
            deliveryFailed = true;
        }

        await using var update = new NpgsqlCommand("""
            UPDATE public.outbox_messages
            SET status = $2, retry_count = $3,
                dispatched_at = CASE WHEN $2 = 'dispatched' THEN CURRENT_TIMESTAMP ELSE NULL END,
                failed_at = CASE WHEN $2 = 'failed' THEN CURRENT_TIMESTAMP ELSE NULL END,
                error_message = $4
            WHERE id = $1
            """, connection, transaction);
        var attempts = message.RetryCount + (deliveryFailed && !alreadyExhausted ? 1 : 0);
        var status = deliveryFailed ? attempts >= maxAttempts ? OutboxStatus.Failed : OutboxStatus.Pending : OutboxStatus.Dispatched;
        update.Parameters.AddWithValue(message.Id);
        update.Parameters.AddWithValue(status);
        update.Parameters.AddWithValue(attempts);
        update.Parameters.AddWithValue(NpgsqlDbType.Text, deliveryFailed ? "AUDIT_DELIVERY_FAILED" : DBNull.Value);
        await update.ExecuteNonQueryAsync(ct);
        await transaction.CommitAsync(ct);
        if (deliveryFailed)
        {
            logger.LogError("{KrptAuditDeliveryFailure}", System.Text.Json.JsonSerializer.Serialize(new
            {
                eventType = "krpt.uetr.audit.failed", messageId = message.Id,
                correlationId = message.CorrelationId, severity = "HIGH", source = "krpt-postgres-outbox",
                timestampUtc = DateTimeOffset.UtcNow, status, retryCount = attempts,
            }));
            throw new InvalidOperationException("KRPT audit delivery failed; durable retry state recorded.");
        }
        return true;
    }
}