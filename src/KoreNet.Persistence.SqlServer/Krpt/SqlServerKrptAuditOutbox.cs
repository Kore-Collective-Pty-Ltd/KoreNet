using System.Data;
using System.Data.Common;
using KoreNet.Common.Persistence;
using KoreNet.Persistence.SqlServer.Abstractions;
using Microsoft.Extensions.Logging;

namespace KoreNet.Persistence.SqlServer.Krpt;

/// <summary>
/// MSSQL KRPT audit-delivery outbox. SqlServer-only equivalent of
/// PostgresKrptAuditOutbox: MERGE-based idempotent enqueue, UPDLOCK/READPAST/
/// HOLDLOCK single-row claim, and durable retry-state update. Identical
/// semantics — a duplicate idempotency key with identical content is a no-op,
/// a conflicting one throws. Default table is payments_sa.outbox_messages to
/// match the consolidated schema.
/// </summary>
public sealed class SqlServerKrptAuditOutbox
{
    private readonly DbDataSource _dataSource;
    private readonly ILogger<SqlServerKrptAuditOutbox> _logger;
    private readonly string _table;

    public SqlServerKrptAuditOutbox(DbDataSource dataSource, ILogger<SqlServerKrptAuditOutbox> logger,
        string schema = "payments_sa", string table = "outbox_messages")
    {
        _dataSource = dataSource;
        _logger = logger;
        // payments_sa is the consolidated home of outbox_messages in KoreNetProd.
        _table = $"{schema}.{table}";
    }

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

        var sql = $"""
        MERGE {_table} AS t
        USING (SELECT @p1 AS id, @p2 AS tenant_id, @p3 AS event_type, @p4 AS topic,
                      @p5 AS payload, @p6 AS correlation_id, @p7 AS idempotency_key) AS s
        ON t.idempotency_key = s.idempotency_key AND s.idempotency_key IS NOT NULL
        WHEN MATCHED AND t.tenant_id = s.tenant_id AND t.event_type = s.event_type
            AND t.topic = s.topic
            AND HASHBYTES('SHA2_256', t.payload) = HASHBYTES('SHA2_256', s.payload)
            AND t.correlation_id = s.correlation_id
            THEN UPDATE SET idempotency_key = s.idempotency_key
        WHEN NOT MATCHED THEN INSERT
            (id, tenant_id, event_type, topic, payload, correlation_id, idempotency_key, created_at, status, retry_count)
            VALUES (s.id, s.tenant_id, s.event_type, s.topic, s.payload, s.correlation_id,
                    s.idempotency_key, SYSUTCDATETIME(), 'pending', 0)
        OUTPUT INSERTED.id;
        """;
        await using var command = _dataSource.CreateCommand(sql);
        command.AddParam(Guid.NewGuid());
        command.AddParam(message.TenantId);
        command.AddParam(message.EventType);
        command.AddParam(message.Topic);
        command.AddParam(message.Payload).DbType = DbType.String;
        command.AddParam(message.CorrelationId);
        command.AddParam(message.IdempotencyKey);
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
        await using var connection = await _dataSource.OpenConnectionAsync(ct);
        await using var transaction = await connection.BeginTransactionAsync(ct);
        var claimSql = $"""
        SELECT TOP 1 id, CAST(payload AS nvarchar(max)), correlation_id, topic, idempotency_key, retry_count
        FROM {_table} WITH (UPDLOCK, READPAST, HOLDLOCK)
        WHERE tenant_id = @p1 AND event_type = @p2 AND topic = @p3 AND status = 'pending'
        ORDER BY created_at, id
        """;
        await using var claim = connection.CreateCommand();
        claim.CommandText = claimSql;
        claim.Transaction = transaction;
        claim.AddParam(tenantId);
        claim.AddParam(DeliveryEventType);
        claim.AddParam(DeliveryTopic);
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

        await using var update = connection.CreateCommand();
        update.CommandText = $"""
        UPDATE {_table}
        SET status = @p2, retry_count = @p3,
            dispatched_at = CASE WHEN @p2 = 'dispatched' THEN SYSUTCDATETIME() ELSE NULL END,
            failed_at = CASE WHEN @p2 = 'failed' THEN SYSUTCDATETIME() ELSE NULL END,
            error_message = @p4
        WHERE id = @p1
        """;
        update.Transaction = transaction;
        var attempts = message.RetryCount + (deliveryFailed && !alreadyExhausted ? 1 : 0);
        var status = deliveryFailed ? attempts >= maxAttempts ? OutboxStatus.Failed : OutboxStatus.Pending : OutboxStatus.Dispatched;
        update.AddParam(message.Id);
        update.AddParam(status);
        update.AddParam(attempts);
        update.AddParam(deliveryFailed ? "AUDIT_DELIVERY_FAILED" : DBNull.Value).DbType = DbType.String;
        await update.ExecuteNonQueryAsync(ct);
        await transaction.CommitAsync(ct);
        if (deliveryFailed)
        {
            _logger.LogError("{KrptAuditDeliveryFailure}", System.Text.Json.JsonSerializer.Serialize(new
            {
                eventType = "krpt.uetr.audit.failed", messageId = message.Id,
                correlationId = message.CorrelationId, severity = "HIGH", source = "krpt-sqlserver-outbox",
                timestampUtc = DateTimeOffset.UtcNow, status, retryCount = attempts,
            }));
            throw new InvalidOperationException("KRPT audit delivery failed; durable retry state recorded.");
        }
        return true;
    }
}
