using KoreNet.API.Messaging;
using KoreNet.Persistence.SqlServer.Krpt;
using KoreReconcile.Core.Validation;
using Microsoft.AspNetCore.Http;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Krpt.Tests;

[Collection(KrptSqlServerCollection.Name)]
public sealed class KrptUetrOutboxIntegrationTests(KrptSqlServerFixture fixture)
{
    [Fact]
    public async Task EnqueueAcceptanceDoesNotAttestDeliveryAndReplayLeavesFinancialRowsPending()
    {
        await using var source = fixture.CreateDataSource();
        var tenantId = Guid.NewGuid();
        var unrelatedId = Guid.NewGuid();
        var wrongTopicId = Guid.NewGuid();
        await using var insert = source.CreateCommand("""
            INSERT INTO payments_sa.outbox_messages
                (id, tenant_id, event_type, topic, payload, correlation_id, created_at, status, retry_count)
            VALUES (@unrelated, @tenant, 'payment.execute', 'payments', '{}', 'isolated-test', SYSUTCDATETIME(), 'pending', 0),
                (@wrongTopic, @tenant, 'krpt.uetr.audit.delivery.v1', 'unrelated', '{}', 'isolated-test', SYSUTCDATETIME(), 'pending', 0)
            """);
        insert.Parameters.Add(new SqlParameter("@unrelated", unrelatedId));
        insert.Parameters.Add(new SqlParameter("@tenant", tenantId));
        insert.Parameters.Add(new SqlParameter("@wrongTopic", wrongTopicId));
        await insert.ExecuteNonQueryAsync();
        var delivery = new RecordingDelivery();
        var sink = new KrptUetrOutboxAuditSink(tenantId,
            new SqlServerKrptAuditOutbox(source, NullLogger<SqlServerKrptAuditOutbox>.Instance), delivery);
        var audit = new KrptUetrAudit("krpt.uetr.failed", Guid.NewGuid().ToString(), Guid.NewGuid().ToString(),
            DateTimeOffset.UtcNow, "KRPT.UETR.INVALID", "INVALID_FORMAT");

        await sink.PublishAsync(audit, default);
        Assert.Empty(delivery.Audits);
        Assert.True(await sink.DeliverNextAsync(2));
        Assert.Equal(audit, Assert.Single(delivery.Audits));
        Assert.False(await sink.DeliverNextAsync(2));
        await using var query = source.CreateCommand("SELECT COUNT(*) FROM payments_sa.outbox_messages WHERE id IN (@a, @b) AND status = 'pending'");
        query.Parameters.Add(new SqlParameter("@a", unrelatedId));
        query.Parameters.Add(new SqlParameter("@b", wrongTopicId));
        Assert.Equal(2, (int)(await query.ExecuteScalarAsync())!);
    }

    [Fact]
    public async Task MissingPersistedIdentityConsumesRetryBudgetWithoutDelivery()
    {
        await using var source = fixture.CreateDataSource();
        var delivery = new RecordingDelivery();
        var sink = new KrptUetrOutboxAuditSink(Guid.NewGuid(),
            new SqlServerKrptAuditOutbox(source, NullLogger<SqlServerKrptAuditOutbox>.Instance), delivery);
        var id = await sink.EnqueueAsync(Audit());
        await using var corrupt = source.CreateCommand("UPDATE payments_sa.outbox_messages SET idempotency_key = NULL WHERE id = @id");
        corrupt.Parameters.Add(new SqlParameter("@id", id));
        await corrupt.ExecuteNonQueryAsync();

        for (var attempt = 0; attempt < 2; attempt++)
            await Assert.ThrowsAsync<InvalidOperationException>(() => sink.DeliverNextAsync(2));

        Assert.Empty(delivery.Audits);
        Assert.False(await sink.DeliverNextAsync(2));
        await using var query = source.CreateCommand("SELECT status + ':' + CONVERT(nvarchar(20), retry_count) FROM payments_sa.outbox_messages WHERE id = @id");
        query.Parameters.Add(new SqlParameter("@id", id));
        Assert.Equal("failed:2", await query.ExecuteScalarAsync());
    }

    [Fact]
    public async Task DeliveryDeadlineConsumesRetryBudgetInsteadOfRollingBackForever()
    {
        await using var source = fixture.CreateDataSource();
        var sink = new KrptUetrOutboxAuditSink(Guid.NewGuid(),
            new SqlServerKrptAuditOutbox(source, NullLogger<SqlServerKrptAuditOutbox>.Instance), new HangingDelivery());
        var id = await sink.EnqueueAsync(Audit());
        for (var attempt = 0; attempt < 2; attempt++)
            await Assert.ThrowsAsync<InvalidOperationException>(() => sink.DeliverNextAsync(2, TimeSpan.FromMilliseconds(50)));
        Assert.False(await sink.DeliverNextAsync(2));
        await using var query = source.CreateCommand("SELECT status + ':' + CONVERT(nvarchar(20), retry_count) FROM payments_sa.outbox_messages WHERE id = @id");
        query.Parameters.Add(new SqlParameter("@id", id));
        Assert.Equal("failed:2", await query.ExecuteScalarAsync());
    }

    [Theory]
    [InlineData("event")]
    [InlineData("correlation")]
    [InlineData("identity")]
    public async Task CorruptedPersistedAuditNeverReachesDelivery(string change)
    {
        await using var source = fixture.CreateDataSource();
        var delivery = new RecordingDelivery();
        var sink = new KrptUetrOutboxAuditSink(Guid.NewGuid(),
            new SqlServerKrptAuditOutbox(source, NullLogger<SqlServerKrptAuditOutbox>.Instance), delivery);
        var audit = Audit();
        var id = await sink.EnqueueAsync(audit);
        var corrupted = change switch
        {
            "event" => audit with { EventType = "payment.execute" },
            "correlation" => audit with { CorrelationId = "other-correlation" },
            _ => audit with { Status = "altered-status" },
        };
        await using var update = source.CreateCommand("UPDATE payments_sa.outbox_messages SET payload = @payload WHERE id = @id");
        update.Parameters.Add(new SqlParameter("@id", id));
        update.Parameters.Add(new SqlParameter("@payload", System.Text.Json.JsonSerializer.Serialize(corrupted)));
        await update.ExecuteNonQueryAsync();
        await Assert.ThrowsAsync<InvalidOperationException>(() => sink.DeliverNextAsync(1));
        Assert.Empty(delivery.Audits);
        Assert.False(await sink.DeliverNextAsync(1));
    }

    [Fact]
    public async Task LoweredRetryLimitDoesNotDeliverAnAlreadyExhaustedPendingRow()
    {
        await using var source = fixture.CreateDataSource();
        var outbox = new SqlServerKrptAuditOutbox(source, NullLogger<SqlServerKrptAuditOutbox>.Instance);
        var tenantId = Guid.NewGuid();
        var sink = new KrptUetrOutboxAuditSink(tenantId, outbox, new RecordingDelivery());
        await sink.EnqueueAsync(Audit());
        await Assert.ThrowsAsync<InvalidOperationException>(() => outbox.DeliverNextAsync(tenantId,
            (_, _) => throw new IOException("isolated failure"), 3));
        var delivered = false;
        await Assert.ThrowsAsync<InvalidOperationException>(() => outbox.DeliverNextAsync(tenantId, (_, _) =>
        {
            delivered = true;
            return Task.CompletedTask;
        }, 1));
        Assert.False(delivered);
        Assert.False(await sink.DeliverNextAsync(1));
    }

    [Fact]
    public async Task ExplicitAcceptanceIsTenantBoundAndDoesNotReplaceSynchronousSink()
    {
        await using var source = fixture.CreateDataSource();
        var tenantId = Guid.NewGuid();
        var binding = new KrptUetrOutboxHostBinding(source,
            new Dictionary<string, Guid> { ["tenant-a"] = tenantId }, "isolated-fixture:exclusive-uetr-consumer");
        var publisher = new KrptUetrOutboxRegistrationTests.Publisher();
        using var provider = KrptUetrOutboxRegistrationTests.CreateProvider(publisher, new(), binding);
        await using var scope = provider.CreateAsyncScope();
        var accessor = provider.GetRequiredService<IHttpContextAccessor>();
        var acceptance = scope.ServiceProvider.GetRequiredService<KrptUetrAuditAcceptance>();
        var audit = Audit();
        await Assert.ThrowsAsync<UnauthorizedAccessException>(() => acceptance.EnqueueAsync(audit));
        accessor.HttpContext = new DefaultHttpContext { User = KrptUetrOutboxRegistrationTests.Principal(true, "tenant-b") };
        await Assert.ThrowsAsync<UnauthorizedAccessException>(() => acceptance.EnqueueAsync(audit));
        accessor.HttpContext.User = KrptUetrOutboxRegistrationTests.Principal(true, "tenant-a");
        var receipt = await acceptance.EnqueueAsync(audit);
        Assert.Equal(receipt, await acceptance.EnqueueAsync(audit));
        Assert.Equal(tenantId, receipt.TenantId);
        Assert.Equal("DURABLY_ACCEPTED", receipt.Status);
        Assert.False(receipt.DeliveryConfirmed);
        Assert.Empty(publisher.Topics);
        Assert.IsType<KrptUetrAuditSink>(scope.ServiceProvider.GetRequiredService<IKrptUetrAuditSink>());
        var worker = Assert.IsType<KrptUetrOutboxReplayWorker>(Assert.Single(provider.GetServices<IHostedService>()));
        await Assert.ThrowsAsync<UnauthorizedAccessException>(() => worker.ReplayTenantOnceAsync(Guid.NewGuid(), default));
        Assert.True(await worker.ReplayTenantOnceAsync(tenantId, default));
        Assert.False(await worker.ReplayTenantOnceAsync(tenantId, default));
        Assert.Contains("korenet-payment-errors", publisher.Topics);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task WorkerRoutesFailuresAndStopsIfFailureRoutingCannotComplete(bool reportingFails)
    {
        await using var source = fixture.CreateDataSource();
        var tenantId = Guid.NewGuid();
        var binding = new KrptUetrOutboxHostBinding(source,
            new Dictionary<string, Guid> { ["tenant-a"] = tenantId }, "isolated-fixture:exclusive-uetr-consumer");
        var publisher = new KrptUetrOutboxRegistrationTests.Publisher { FailAudit = true, FailReporting = reportingFails };
        var teams = new KrptUetrOutboxRegistrationTests.Teams();
        using var provider = KrptUetrOutboxRegistrationTests.CreateProvider(publisher, teams, binding);
        var sink = new KrptUetrOutboxAuditSink(tenantId,
            new SqlServerKrptAuditOutbox(source, NullLogger<SqlServerKrptAuditOutbox>.Instance), new RecordingDelivery());
        await sink.EnqueueAsync(Audit());
        var worker = Assert.IsType<KrptUetrOutboxReplayWorker>(Assert.Single(provider.GetServices<IHostedService>()));
        if (reportingFails)
            await Assert.ThrowsAsync<InvalidOperationException>(() => worker.ReplayTenantOnceAsync(tenantId, default));
        else
        {
            Assert.False(await worker.ReplayTenantOnceAsync(tenantId, default));
            Assert.False(await worker.ReplayTenantOnceAsync(tenantId, default));
            publisher.FailAudit = false;
            Assert.False(await worker.ReplayTenantOnceAsync(tenantId, default));
        }
        Assert.Contains("korenet-infrastructure-errors", publisher.Topics);
        Assert.Contains(teams.Alerts, alert => alert.AlertType == "KRPT_UETR_OUTBOX" && alert.AdditionalInfo!.ContainsKey("correlationId"));
    }

    private static KrptUetrAudit Audit() => new("krpt.uetr.failed", Guid.NewGuid().ToString(), Guid.NewGuid().ToString(),
        DateTimeOffset.UtcNow, "KRPT.UETR.INVALID", "INVALID_FORMAT");

    private sealed class HangingDelivery : IKrptUetrAuditSink
    {
        public Task PublishAsync(KrptUetrAudit audit, CancellationToken ct) => Task.Delay(Timeout.InfiniteTimeSpan, ct);
    }

    private sealed class RecordingDelivery : IKrptUetrAuditSink
    {
        public List<KrptUetrAudit> Audits { get; } = [];

        public Task PublishAsync(KrptUetrAudit audit, CancellationToken ct)
        {
            ct.ThrowIfCancellationRequested();
            Audits.Add(audit);
            return Task.CompletedTask;
        }
    }
}
