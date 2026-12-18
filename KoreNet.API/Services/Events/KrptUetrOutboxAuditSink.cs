using KoreNet.Common.Krpt;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.Persistence.SqlServer.Abstractions;
using KoreNet.Persistence.SqlServer.Krpt;
using KoreReconcile.Core.Validation;

namespace KoreNet.API.Messaging;

public sealed class KrptUetrOutboxAuditSink : IKrptUetrAuditSink
{
    private readonly Guid _tenantId;
    private readonly SqlServerKrptAuditOutbox _outbox;
    private readonly IKrptUetrAuditSink _delivery;

    public KrptUetrOutboxAuditSink(Guid tenantId, SqlServerKrptAuditOutbox outbox, IKrptUetrAuditSink delivery)
    {
        if (tenantId == Guid.Empty)
            throw new ArgumentException("A trusted tenant is required.", nameof(tenantId));
        ArgumentNullException.ThrowIfNull(outbox);
        ArgumentNullException.ThrowIfNull(delivery);
        _tenantId = tenantId;
        _outbox = outbox;
        _delivery = delivery;
    }

    public async Task PublishAsync(KrptUetrAudit audit, CancellationToken ct)
    {
        await EnqueueAsync(audit, ct);
    }

    public async Task<Guid> EnqueueAsync(KrptUetrAudit audit, CancellationToken ct = default)
    {
        ValidateAudit(audit);
        var payload = JsonSerializer.Serialize(audit);
        return await _outbox.EnqueueAsync(new OutboxMessage
        {
            TenantId = _tenantId, EventType = SqlServerKrptAuditOutbox.DeliveryEventType,
            Topic = SqlServerKrptAuditOutbox.DeliveryTopic, Payload = payload, CorrelationId = audit.CorrelationId,
            IdempotencyKey = IdempotencyKey(payload),
        }, ct);
    }

    public Task<bool> DeliverNextAsync(int maxAttempts, CancellationToken ct = default) =>
        DeliverNextAsync(maxAttempts, TimeSpan.FromSeconds(5), ct);

    public Task<bool> DeliverNextAsync(int maxAttempts, TimeSpan deliveryTimeout, CancellationToken ct = default)
    {
        if (deliveryTimeout <= TimeSpan.Zero || deliveryTimeout > TimeSpan.FromSeconds(30))
            throw new ArgumentOutOfRangeException(nameof(deliveryTimeout));
        return _outbox.DeliverNextAsync(_tenantId, async (message, token) =>
        {
            var audit = JsonSerializer.Deserialize<KrptUetrAudit>(message.Payload)
                ?? throw new InvalidOperationException("Persisted UETR audit is invalid.");
            ValidateAudit(audit);
            if (audit.CorrelationId != message.CorrelationId ||
                message.IdempotencyKey != IdempotencyKey(JsonSerializer.Serialize(audit)))
                throw new InvalidOperationException("Persisted UETR audit identity does not match its tenant-bound delivery.");
            using var deadline = CancellationTokenSource.CreateLinkedTokenSource(token);
            deadline.CancelAfter(deliveryTimeout);
            await _delivery.PublishAsync(audit, deadline.Token).WaitAsync(deadline.Token);
            deadline.Token.ThrowIfCancellationRequested();
        }, maxAttempts, ct);
    }

    private string IdempotencyKey(string payload)
    {
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes($"{_tenantId:D}\n{payload}"));
        return $"krpt-uetr:{Convert.ToHexStringLower(hash)}";
    }

    private static void ValidateAudit(KrptUetrAudit audit)
    {
        ArgumentNullException.ThrowIfNull(audit);
        if (audit.EventType?.StartsWith("krpt.uetr.", StringComparison.Ordinal) != true ||
            audit.TriggerId?.StartsWith("KRPT.UETR.", StringComparison.Ordinal) != true ||
            string.IsNullOrWhiteSpace(audit.CorrelationId) || string.IsNullOrWhiteSpace(audit.CausationId) ||
            audit.TimestampUtc == default || audit.TimestampUtc.Offset != TimeSpan.Zero)
            throw new ArgumentException("A correlated UTC UETR lifecycle audit is required.", nameof(audit));
    }
}
