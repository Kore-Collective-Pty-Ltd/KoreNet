using Common.Fabric.Audit;
using KoreNet.API.Services;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class BatchMigrationServiceTests
{
    [Fact]
    public async Task MigrateBatchAsync_StoresActualCountsAndCallsEachUserOnce()
    {
        var migration = new Mock<IUserMigrationService>(MockBehavior.Strict);
        migration
            .Setup(service => service.MigrateSandboxUserToProductionAsync(It.IsAny<SandboxUserMigrationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((SandboxUserMigrationRequest user, CancellationToken _) => new UserMigrationResult
            {
                Success = user.SandboxUserId != "failed-user",
                Stage = "COMPLETE"
            });
        var state = new BatchMigrationState();
        var service = CreateService(migration, state: state);
        var request = Request("successful-user", "failed-user", "another-user");

        var result = await service.MigrateBatchAsync(request);
        var status = await service.GetBatchStatusAsync(result.BatchId);

        Assert.Equal(3, result.TotalUsers);
        Assert.Equal(2, result.SuccessfulMigrations);
        Assert.Equal(1, result.FailedMigrations);
        Assert.Equal("COMPLETED_WITH_FAILURES", status.Status);
        Assert.Equal(3, status.ProcessedUsers);
        Assert.Equal(2, status.SuccessfulMigrations);
        Assert.Equal(1, status.FailedMigrations);
        Assert.Equal(100, status.Progress);
        foreach (var user in request.Users)
        {
            migration.Verify(
                item => item.MigrateSandboxUserToProductionAsync(user, It.IsAny<CancellationToken>()),
                Times.Once);
        }
    }

    [Fact]
    public async Task MigrateBatchAsync_ConcurrentStatusAccountingRemainsExact()
    {
        var migration = new Mock<IUserMigrationService>(MockBehavior.Strict);
        migration
            .Setup(service => service.MigrateSandboxUserToProductionAsync(
                It.IsAny<SandboxUserMigrationRequest>(), It.IsAny<CancellationToken>()))
            .Returns(async (SandboxUserMigrationRequest user, CancellationToken ct) =>
            {
                await Task.Yield();
                ct.ThrowIfCancellationRequested();
                return new UserMigrationResult
                {
                    Success = int.Parse(user.SandboxUserId.AsSpan(5)) % 4 != 0,
                    Stage = "COMPLETE"
                };
            });
        var state = new BatchMigrationState();
        var service = CreateService(migration, state: state);
        var request = Request(Enumerable.Range(0, 250).Select(index => $"user-{index}").ToArray());

        var result = await service.MigrateBatchAsync(request);
        var status = state.Get(result.BatchId);

        Assert.Equal(250, status.TotalUsers);
        Assert.Equal(250, status.ProcessedUsers);
        Assert.Equal(status.TotalUsers, status.SuccessfulMigrations + status.FailedMigrations);
        Assert.Equal(result.SuccessfulMigrations, status.SuccessfulMigrations);
        Assert.Equal(result.FailedMigrations, status.FailedMigrations);
        Assert.Equal(100, status.Progress);
    }

    [Fact]
    public async Task GetBatchStatusAsync_UnknownBatchThrows()
    {
        var service = CreateService(new Mock<IUserMigrationService>(MockBehavior.Strict));

        await Assert.ThrowsAsync<KeyNotFoundException>(() => service.GetBatchStatusAsync("missing"));
    }

    [Fact]
    public async Task MigrateBatchAsync_IsolatesUserExceptions()
    {
        var migration = new Mock<IUserMigrationService>(MockBehavior.Strict);
        migration
            .Setup(service => service.MigrateSandboxUserToProductionAsync(
                It.Is<SandboxUserMigrationRequest>(user => user.SandboxUserId == "throws"),
                It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("isolated failure"));
        migration
            .Setup(service => service.MigrateSandboxUserToProductionAsync(
                It.Is<SandboxUserMigrationRequest>(user => user.SandboxUserId == "succeeds"),
                It.IsAny<CancellationToken>()))
            .ReturnsAsync(new UserMigrationResult { Success = true, Stage = "COMPLETE" });
        var service = CreateService(migration);

        var result = await service.MigrateBatchAsync(Request("throws", "succeeds"));

        Assert.Equal(1, result.SuccessfulMigrations);
        Assert.Equal(1, result.FailedMigrations);
        var failure = Assert.Single(result.IndividualResults, item => !item.Success);
        Assert.Equal("isolated failure", failure.ErrorMessage);
        Assert.Equal("BATCH_MIGRATION", failure.Stage);
        Assert.Contains("InvalidOperationException", failure.ValidationErrors);
    }

    [Fact]
    public async Task MigrateBatchAsync_HonorsWebhookOptionAndContinuesAfterWebhookFailure()
    {
        var migration = SuccessfulMigrationMock();
        var webhooks = new Mock<IWebhookService>(MockBehavior.Strict);
        webhooks
            .Setup(service => service.SendMigrationWebhookAsync(It.IsAny<WebhookEvent>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new HttpRequestException("notification unavailable"));
        var audit = AuditMock();
        var service = CreateService(migration, webhooks: webhooks, audit: audit);

        var enabledResult = await service.MigrateBatchAsync(Request("enabled"));
        var disabledRequest = Request("disabled");
        disabledRequest.TriggerWebhooks = false;
        var disabledResult = await service.MigrateBatchAsync(disabledRequest);

        Assert.Equal(1, enabledResult.SuccessfulMigrations);
        Assert.Equal(1, disabledResult.SuccessfulMigrations);
        webhooks.Verify(
            item => item.SendMigrationWebhookAsync(It.IsAny<WebhookEvent>(), It.IsAny<CancellationToken>()),
            Times.Exactly(2));
        audit.Verify(
            item => item.LogAsync("BATCH_MIGRATION_WEBHOOK_FAILED", It.IsAny<object>()),
            Times.Exactly(2));
    }

    [Fact]
    public async Task MigrateBatchAsync_RejectsInvalidAndDuplicateUsers()
    {
        var migration = new Mock<IUserMigrationService>(MockBehavior.Strict);
        var service = CreateService(migration);
        var duplicates = Request("same", "SAME");
        var oversized = new BatchMigrationRequest
        {
            Users = Enumerable.Range(0, 1001)
                .Select(index => new SandboxUserMigrationRequest { SandboxUserId = $"user-{index}" })
                .ToList()
        };

        await Assert.ThrowsAsync<ArgumentNullException>(() => service.MigrateBatchAsync(null!));
        await Assert.ThrowsAsync<ArgumentException>(() => service.MigrateBatchAsync(new BatchMigrationRequest()));
        await Assert.ThrowsAsync<ArgumentException>(() => service.MigrateBatchAsync(duplicates));
        await Assert.ThrowsAsync<ArgumentOutOfRangeException>(() => service.MigrateBatchAsync(oversized));
        migration.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task MigrateBatchAsync_CancellationIsPropagatedAndStatusIsCanceled()
    {
        var enteredMigration = new TaskCompletionSource(TaskCreationOptions.RunContinuationsAsynchronously);
        var migration = new Mock<IUserMigrationService>(MockBehavior.Strict);
        migration
            .Setup(service => service.MigrateSandboxUserToProductionAsync(It.IsAny<SandboxUserMigrationRequest>(), It.IsAny<CancellationToken>()))
            .Returns(async (SandboxUserMigrationRequest _, CancellationToken ct) =>
            {
                enteredMigration.SetResult();
                await Task.Delay(Timeout.InfiniteTimeSpan, ct);
                return new UserMigrationResult { Success = true };
            });
        var state = new BatchMigrationState();
        var audit = AuditMock();
        string? batchId = null;
        audit
            .Setup(trail => trail.LogAsync("BATCH_MIGRATION_STARTED", It.IsAny<object>()))
            .Callback<string, object>((_, data) => batchId = ReadStringProperty(data, "batchId"))
            .Returns(Task.CompletedTask);
        var service = CreateService(migration, state: state, audit: audit);
        using var cancellation = new CancellationTokenSource();

        var operation = service.MigrateBatchAsync(Request("cancel-me"), cancellation.Token);
        await enteredMigration.Task;
        cancellation.Cancel();

        await Assert.ThrowsAnyAsync<OperationCanceledException>(() => operation);
        Assert.NotNull(batchId);
        Assert.Equal("CANCELED", state.Get(batchId!).Status);
        audit.Verify(trail => trail.LogAsync("BATCH_MIGRATION_CANCELED", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public void BatchMigrationState_ReturnsDefensiveSnapshots()
    {
        var state = new BatchMigrationState();
        state.Create(new BatchMigrationStatus
        {
            BatchId = "batch-1",
            Status = "RUNNING",
            TotalUsers = 2,
            ProcessedUsers = 1,
            Progress = 50
        });

        var first = state.Get("batch-1");
        first.Status = "CORRUPTED";
        first.ProcessedUsers = 99;
        var second = state.Get("batch-1");

        Assert.Equal("RUNNING", second.Status);
        Assert.Equal(1, second.ProcessedUsers);
        Assert.NotSame(first, second);
    }

    [Fact]
    public void ProductionRegistration_UsesSingletonStateAndScopedService()
    {
        var programSource = File.ReadAllText(Path.Combine(RepositoryRoot(), "KoreNet.API", "Program.cs"));
        Assert.Contains("AddSingleton<KoreNet.API.Services.BatchMigrationState>()", programSource, StringComparison.Ordinal);
        Assert.Contains(
            "AddScoped<KoreNet.API.Services.IBatchMigrationService, KoreNet.API.Services.BatchMigrationService>()",
            programSource,
            StringComparison.Ordinal);

        var services = new ServiceCollection();
        services.AddLogging();
        services.AddSingleton(Mock.Of<IUserMigrationService>());
        services.AddSingleton(Mock.Of<IAuditTrail>());
        services.AddSingleton(Mock.Of<IWebhookService>());
        services.AddSingleton<BatchMigrationState>();
        services.AddScoped<IBatchMigrationService, BatchMigrationService>();
        using var provider = services.BuildServiceProvider();
        using var firstScope = provider.CreateScope();
        using var secondScope = provider.CreateScope();

        Assert.NotSame(
            firstScope.ServiceProvider.GetRequiredService<IBatchMigrationService>(),
            secondScope.ServiceProvider.GetRequiredService<IBatchMigrationService>());
        Assert.Same(
            firstScope.ServiceProvider.GetRequiredService<BatchMigrationState>(),
            secondScope.ServiceProvider.GetRequiredService<BatchMigrationState>());
    }

    private static BatchMigrationService CreateService(
        Mock<IUserMigrationService> migration,
        BatchMigrationState? state = null,
        Mock<IWebhookService>? webhooks = null,
        Mock<IAuditTrail>? audit = null)
    {
        if (webhooks is null)
        {
            webhooks = new Mock<IWebhookService>(MockBehavior.Strict);
            webhooks
                .Setup(service => service.SendMigrationWebhookAsync(It.IsAny<WebhookEvent>(), It.IsAny<CancellationToken>()))
                .Returns(Task.CompletedTask);
        }

        return new BatchMigrationService(
            NullLogger<BatchMigrationService>.Instance,
            migration.Object,
            (audit ?? AuditMock()).Object,
            webhooks.Object,
            state ?? new BatchMigrationState());
    }

    private static Mock<IUserMigrationService> SuccessfulMigrationMock()
    {
        var migration = new Mock<IUserMigrationService>(MockBehavior.Strict);
        migration
            .Setup(service => service.MigrateSandboxUserToProductionAsync(It.IsAny<SandboxUserMigrationRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new UserMigrationResult { Success = true, Stage = "COMPLETE" });
        return migration;
    }

    private static Mock<IAuditTrail> AuditMock()
    {
        var audit = new Mock<IAuditTrail>(MockBehavior.Loose);
        audit
            .Setup(trail => trail.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
            .Returns(Task.CompletedTask);
        return audit;
    }

    private static BatchMigrationRequest Request(params string[] userIds) => new()
    {
        Users = userIds
            .Select(userId => new SandboxUserMigrationRequest
            {
                SandboxUserId = userId,
                Email = $"{userId}@example.test"
            })
            .ToList()
    };

    private static string? ReadStringProperty(object value, string propertyName)
        => value.GetType().GetProperty(propertyName)?.GetValue(value) as string;

    private static string RepositoryRoot()
        => Path.GetFullPath(Path.Combine(AppContext.BaseDirectory, "..", "..", "..", ".."));
}
