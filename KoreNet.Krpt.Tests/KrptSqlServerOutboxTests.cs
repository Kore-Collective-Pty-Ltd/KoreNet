using KoreNet.API.Messaging;
using KoreNet.Persistence.SqlServer.Abstractions;
using KoreNet.Persistence.SqlServer.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

[Collection(KrptSqlServerCollection.Name)]
public sealed class KrptSqlServerOutboxTests(KrptSqlServerFixture fixture)
{
    [Fact]
    public async Task FailedDeliveryIsRetriedAfterAdapterRecreationWithoutDuplicateEnqueue()
    {
        var tenantId = Guid.NewGuid();
        var audit = new KrptUetrAudit("krpt.uetr.failed", Guid.NewGuid().ToString(), Guid.NewGuid().ToString(),
            DateTimeOffset.UtcNow, "KRPT.UETR.INVALID", "INVALID_FORMAT");
        await using (var source = fixture.CreateDataSource())
        {
            var failing = new KrptUetrOutboxAuditSink(tenantId,
                new SqlServerKrptAuditOutbox(source, NullLogger<SqlServerKrptAuditOutbox>.Instance), new Delivery(true));
            await failing.PublishAsync(audit, default);
            await failing.PublishAsync(audit, default);
            await Assert.ThrowsAsync<InvalidOperationException>(() => failing.DeliverNextAsync(3));
        }
        await using var reopened = fixture.CreateDataSource();
        var delivery = new Delivery(false);
        var recovered = new KrptUetrOutboxAuditSink(tenantId,
            new SqlServerKrptAuditOutbox(reopened, NullLogger<SqlServerKrptAuditOutbox>.Instance), delivery);
        Assert.True(await recovered.DeliverNextAsync(3));
        Assert.Equal(audit, Assert.Single(delivery.Audits));
        Assert.False(await recovered.DeliverNextAsync(3));
        await recovered.PublishAsync(audit, default);
        Assert.False(await recovered.DeliverNextAsync(3));
    }

    [Fact]
    public async Task QueuedAuditSurvivesDatabaseRestart()
    {
        var message = Message();
        using (var source = fixture.CreateDataSource())
            await Outbox(source).EnqueueAsync(message);
        await fixture.Container.StopAsync();
        await fixture.Container.StartAsync();
        await using var restarted = fixture.CreateDataSource();
        Assert.True(await Outbox(restarted).DeliverNextAsync(message.TenantId, (stored, _) =>
        {
            Assert.Equal(message.CorrelationId, stored.CorrelationId);
            Assert.Equal(message.IdempotencyKey, stored.IdempotencyKey);
            return Task.CompletedTask;
        }, 3));
    }

    [Fact]
    public async Task IndependentReplayInstancesCannotClaimTheSameRow()
    {
        var message = Message();
        await using var firstSource = fixture.CreateDataSource();
        await using var secondSource = fixture.CreateDataSource();
        var first = Outbox(firstSource);
        var second = Outbox(secondSource);
        await first.EnqueueAsync(message);
        var claimed = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var release = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var delivery = first.DeliverNextAsync(message.TenantId, async (_, token) =>
        {
            claimed.SetResult();
            await release.Task.WaitAsync(TimeSpan.FromSeconds(10), token);
        }, 3);
        try
        {
            await claimed.Task.WaitAsync(KrptTestTimeouts.HarnessGuard);
            Assert.False(await second.DeliverNextAsync(message.TenantId,
                (_, _) => throw new InvalidOperationException("Duplicate row claim."), 3));
        }
        finally
        {
            release.TrySetResult();
        }
        Assert.True(await delivery);
    }

    [Fact]
    public async Task TenantCannotReplayAnotherTenantsAudit()
    {
        await using var source = fixture.CreateDataSource();
        var outbox = Outbox(source);
        var message = Message();
        await outbox.EnqueueAsync(message);
        Assert.False(await outbox.DeliverNextAsync(Guid.NewGuid(),
            (_, _) => throw new InvalidOperationException("Cross-tenant delivery."), 3));
        Assert.True(await outbox.DeliverNextAsync(message.TenantId, (_, _) => Task.CompletedTask, 3));
    }

    [Fact]
    public async Task IdempotencyConflictCannotReplaceOriginalPayloadOrTenant()
    {
        await using var source = fixture.CreateDataSource();
        var outbox = Outbox(source);
        var original = Message();
        var id = await outbox.EnqueueAsync(original);
        var changed = Message();
        changed.IdempotencyKey = original.IdempotencyKey;
        await Assert.ThrowsAsync<InvalidOperationException>(() => outbox.EnqueueAsync(changed));
        changed.TenantId = original.TenantId;
        changed.CorrelationId = original.CorrelationId;
        changed.Payload = "{\"eventType\":\"different\"}";
        await Assert.ThrowsAsync<InvalidOperationException>(() => outbox.EnqueueAsync(changed));
        Assert.Equal(id, await outbox.EnqueueAsync(original));
    }

    [Fact]
    public async Task RetryExhaustionIsPersistedAndNoLongerAutomaticallyDelivered()
    {
        await using var source = fixture.CreateDataSource();
        var outbox = Outbox(source);
        var message = Message();
        var id = await outbox.EnqueueAsync(message);
        for (var attempt = 0; attempt < 2; attempt++)
            await Assert.ThrowsAsync<InvalidOperationException>(() => outbox.DeliverNextAsync(message.TenantId,
                (_, _) => throw new IOException("Private transport detail must not be persisted."), 2));
        Assert.False(await outbox.DeliverNextAsync(message.TenantId, (_, _) => Task.CompletedTask, 2));
        await using var query = source.CreateCommand("SELECT status, retry_count, error_message, failed_at FROM payments_sa.outbox_messages WHERE id = @id");
        query.Parameters.Add(new Microsoft.Data.SqlClient.SqlParameter("@id", id));
        await using var reader = await query.ExecuteReaderAsync();
        Assert.True(await reader.ReadAsync());
        Assert.Equal("failed", reader.GetString(0));
        Assert.Equal(2, reader.GetInt32(1));
        Assert.Equal("AUDIT_DELIVERY_FAILED", reader.GetString(2));
        Assert.False(reader.IsDBNull(3));
    }

    [Fact]
    public async Task CancellationReleasesClaimWithoutAcknowledgingDelivery()
    {
        await using var source = fixture.CreateDataSource();
        var outbox = Outbox(source);
        var message = Message();
        await outbox.EnqueueAsync(message);
        using var cancellation = new CancellationTokenSource();
        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => outbox.DeliverNextAsync(message.TenantId,
            (_, token) =>
            {
                cancellation.Cancel();
                token.ThrowIfCancellationRequested();
                return Task.CompletedTask;
            }, 3, cancellation.Token));
        Assert.True(await outbox.DeliverNextAsync(message.TenantId, (_, _) => Task.CompletedTask, 3));
    }

    [Fact]
    public async Task AmbiguousAcknowledgementRetriesTheSamePersistedIdentity()
    {
        await using var source = fixture.CreateDataSource();
        var outbox = Outbox(source);
        var message = Message();
        var id = await outbox.EnqueueAsync(message);
        var delivered = new List<Guid>();
        await Assert.ThrowsAsync<InvalidOperationException>(() => outbox.DeliverNextAsync(message.TenantId,
            (stored, _) =>
            {
                delivered.Add(stored.Id);
                throw new IOException("Delivery accepted but acknowledgement lost.");
            }, 3));
        Assert.True(await outbox.DeliverNextAsync(message.TenantId, (stored, _) =>
        {
            delivered.Add(stored.Id);
            return Task.CompletedTask;
        }, 3));
        Assert.Equal(new[] { id, id }, delivered);
    }

    [Fact]
    public async Task MissingTenantIsRejectedBeforeEnqueueOrClaim()
    {
        await using var source = fixture.CreateDataSource();
        var outbox = Outbox(source);
        var message = Message();
        message.TenantId = Guid.Empty;
        await Assert.ThrowsAsync<ArgumentException>(() => outbox.EnqueueAsync(message));
        await Assert.ThrowsAsync<ArgumentException>(() => outbox.DeliverNextAsync(Guid.Empty, (_, _) => Task.CompletedTask, 3));
    }

    private static SqlServerKrptAuditOutbox Outbox(System.Data.Common.DbDataSource source) =>
        new(source, NullLogger<SqlServerKrptAuditOutbox>.Instance);

    private static OutboxMessage Message() => new()
    {
        TenantId = Guid.NewGuid(), EventType = SqlServerKrptAuditOutbox.DeliveryEventType,
        CorrelationId = Guid.NewGuid().ToString(), Topic = "krpt-uetr-audit",
        IdempotencyKey = Guid.NewGuid().ToString(), Payload = "{\"eventType\":\"krpt.uetr.failed\"}",
    };

    private sealed class Delivery(bool fail) : IKrptUetrAuditSink
    {
        public List<KrptUetrAudit> Audits { get; } = [];
        public Task PublishAsync(KrptUetrAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            if (fail)
                throw new IOException("Isolated transport failure.");
            Audits.Add(audit);
            return Task.CompletedTask;
        }
    }
}
