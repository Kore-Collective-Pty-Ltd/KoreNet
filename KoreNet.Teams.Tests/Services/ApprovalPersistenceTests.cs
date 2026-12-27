using Fabric.Data.Data;
using Fabric.Data.Entities.Teams;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.Interfaces;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Teams.Extensions;
using KoreNet.Teams.Services;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Diagnostics.HealthChecks;
using Moq;
using Xunit;
using KoreNet.Common.Persistence;
using System.Text.RegularExpressions;
using Microsoft.EntityFrameworkCore.Infrastructure;
using Microsoft.EntityFrameworkCore.Migrations;

namespace KoreNet.Teams.Tests.Services;

public sealed class SqlServerFactAttribute : FactAttribute
{
    public SqlServerFactAttribute()
    {
        if (string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("TEAMS_APPROVAL_TEST_CONNECTION")))
            Skip = "Requires a disposable SQL Server database via TEAMS_APPROVAL_TEST_CONNECTION";
    }
}

[Collection("Teams SQL persistence")]
public sealed class ApprovalPersistenceTests
{
    private const string Requester = "11111111-1111-4111-8111-111111111111";
    private const string TreasuryActor = "AAAAAAAA-AAAA-4AAA-8AAA-AAAAAAAAAAAA";
    private const string ComplianceActor = "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb";
    private readonly TeamsOptions _options = new();

    private static IConfiguration SqlProvider => new ConfigurationBuilder()
        .AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreDb:Provider"] = "sqlserver",
            ["ConnectionStrings:FabricSqlDb"] = Environment.GetEnvironmentVariable("TEAMS_APPROVAL_TEST_CONNECTION")
        })
        .Build();

    private FabricDbContext Open() => new(new DbContextOptionsBuilder<FabricDbContext>()
        .UseKoreDb(Environment.GetEnvironmentVariable("TEAMS_APPROVAL_TEST_CONNECTION"), SqlProvider).Options);

    private ApprovalService Service(FabricDbContext database) => new(Options.Create(_options),
        NullLogger<ApprovalService>.Instance, Mock.Of<ITeamsClient>(), Mock.Of<ITeamsMessageComposer>(),
        Mock.Of<IAdaptiveCardFactory>(), database);

    private async Task<Guid> SeedCaseAsync()
    {
        var connectionString = Environment.GetEnvironmentVariable("TEAMS_APPROVAL_TEST_CONNECTION")!;
        var builder = new SqlConnectionStringBuilder(connectionString);
        Assert.Matches(@"(localhost|127\.0\.0\.1)", builder.DataSource);
        Assert.Equal("teams_approval_test", builder.InitialCatalog);
        await using var database = Open();
        var root = new DirectoryInfo(AppContext.BaseDirectory);
        while (root is not null && !File.Exists(Path.Combine(root.FullName, "Fabric.Data/Migrations/20260115_AddTeamsIntegrationSchema.sql"))) root = root.Parent;
        Assert.NotNull(root);
        await database.Database.ExecuteSqlRawAsync(
            database.GetService<IHistoryRepository>().GetCreateIfNotExistsScript());
        await ApplySchemaAsync(database, Path.Combine(root!.FullName, "Fabric.Data/Migrations/20260115_AddTeamsIntegrationSchema.sql"));
        await ApplySchemaAsync(database, Path.Combine(root.FullName, "Fabric.Data/Migrations/20260914_TeamsApprovalDurability.sql"));
        var caseId = Guid.NewGuid();
        var koreId = Guid.NewGuid();
        await database.Database.ExecuteSqlInterpolatedAsync($"INSERT INTO teams.teams_case (id, kore_id, bank, teams_team_id, teams_channel_id) VALUES ({caseId}, {koreId}, 'TEST', 'test-team', 'test-channel')");
        return caseId;
    }

    private static async Task ApplySchemaAsync(FabricDbContext database, string file)
    {
        var sql = await File.ReadAllTextAsync(file);
        foreach (var batch in Regex.Split(sql, @"^[\t ]*GO[\t ]*\r?$",
            RegexOptions.Multiline | RegexOptions.IgnoreCase | RegexOptions.CultureInvariant, TimeSpan.FromSeconds(1)))
        {
            if (!string.IsNullOrWhiteSpace(batch))
                await database.Database.ExecuteSqlRawAsync(batch);
        }
    }

    [SqlServerFact]
    public async Task RequestsDecisionsAndAuditSurviveFreshInstancesAndReplay()
    {
        var caseId = await SeedCaseAsync();
        var correlationId = Guid.NewGuid();
        Guid approvalId;
        Guid decisionId;
        await using (var first = Open())
        {
            var service = Service(first);
            var approval = await service.CreateApprovalAsync(caseId, "ACTIVATE_R1", Requester, "Requester", correlationId);
            approvalId = approval.Id;
            var retry = await service.CreateApprovalAsync(caseId, "ACTIVATE_R1", Requester, "Requester", correlationId);
            Assert.Equal(approvalId, retry.Id);
            var caseInsensitiveRetry = await service.CreateApprovalAsync(caseId, "activate_r1", Requester, "Requester", correlationId);
            Assert.Equal(approvalId, caseInsensitiveRetry.Id);
            decisionId = (await service.RecordDecisionAsync(approvalId, TreasuryActor, "Treasury", _options.Approval.TreasuryGroupName, 1)).Id;
        }
        await using (var second = Open())
        {
            var service = Service(second);
            Assert.True(await service.IsPendingAsync(approvalId));
            Assert.Equal(decisionId, (await service.RecordDecisionAsync(approvalId, TreasuryActor.ToLowerInvariant(), "Name changed", _options.Approval.TreasuryGroupName, 1)).Id);
            await service.RecordDecisionAsync(approvalId, ComplianceActor, "Compliance", _options.Approval.ComplianceGroupName, 1);
        }
        await using var third = Open();
        Assert.True(await Service(third).IsApprovedAsync(approvalId));
        Assert.Equal(2, await third.TeamsApprovalDecisions.CountAsync(entry => entry.ApprovalId == approvalId));
        Assert.Equal(3, await third.TeamsAuditLogs.CountAsync(entry => entry.CorrelationId == correlationId));
    }

    [SqlServerFact]
    public async Task ParallelDistinctGroupsBothPersistWithoutLostVote()
    {
        var caseId = await SeedCaseAsync();
        await using var creator = Open();
        var approval = await Service(creator).CreateApprovalAsync(caseId, "ACTIVATE_R1", Requester, "Requester", Guid.NewGuid());
        await using var first = Open();
        await using var second = Open();
        await Task.WhenAll(
            Service(first).RecordDecisionAsync(approval.Id, TreasuryActor, "Treasury", _options.Approval.TreasuryGroupName, 1),
            Service(second).RecordDecisionAsync(approval.Id, ComplianceActor, "Compliance", _options.Approval.ComplianceGroupName, 1));
        await using var reader = Open();
        Assert.True(await Service(reader).IsApprovedAsync(approval.Id));
        Assert.Equal(2, await reader.TeamsApprovalDecisions.CountAsync(entry => entry.ApprovalId == approval.Id));
    }

    [SqlServerFact]
    public async Task ParallelIdenticalCallbacksReturnOneDurableDecision()
    {
        var caseId = await SeedCaseAsync();
        await using var creator = Open();
        var approval = await Service(creator).CreateApprovalAsync(caseId, "ACTIVATE_R1", Requester, "Requester", Guid.NewGuid());
        await using var first = Open();
        await using var second = Open();
        var results = await Task.WhenAll(
            Service(first).RecordDecisionAsync(approval.Id, TreasuryActor, "Treasury", _options.Approval.TreasuryGroupName, 1),
            Service(second).RecordDecisionAsync(approval.Id, TreasuryActor.ToLowerInvariant(), "Treasury", _options.Approval.TreasuryGroupName, 1));
        Assert.Equal(results[0].Id, results[1].Id);
        await using var reader = Open();
        Assert.Single(await Service(reader).GetDecisionsAsync(approval.Id));
    }

    [SqlServerFact]
    public async Task RejectsConflictsSelfApprovalInvalidVoteAndTerminalRewrite()
    {
        var caseId = await SeedCaseAsync();
        await using var database = Open();
        var service = Service(database);
        var approval = await service.CreateApprovalAsync(caseId, "ACTIVATE_R1", Requester, "Requester", Guid.NewGuid());
        await Assert.ThrowsAsync<ArgumentOutOfRangeException>(() => service.RecordDecisionAsync(approval.Id, TreasuryActor, "Treasury", _options.Approval.TreasuryGroupName, 9));
        await Assert.ThrowsAsync<InvalidOperationException>(() => service.RecordDecisionAsync(approval.Id, Requester, "Requester", _options.Approval.TreasuryGroupName, 1));
        await service.RecordDecisionAsync(approval.Id, TreasuryActor, "Treasury", _options.Approval.TreasuryGroupName, 2, "Rejected");
        await Assert.ThrowsAsync<InvalidOperationException>(() => service.RecordDecisionAsync(approval.Id, TreasuryActor, "Treasury", _options.Approval.TreasuryGroupName, 1));
        await Assert.ThrowsAsync<InvalidOperationException>(() => service.CancelApprovalAsync(approval.Id, Requester, "cancel"));
        Assert.True(await service.IsRejectedAsync(approval.Id));
    }

    [SqlServerFact]
    public async Task ExpiryPersistsAndDatabaseFailureDoesNotFallBackToMemory()
    {
        var caseId = await SeedCaseAsync();
        await using var database = Open();
        var service = Service(database);
        var approval = await service.CreateApprovalAsync(caseId, "ACTIVATE_R1", Requester, "Requester", Guid.NewGuid());
        await Assert.ThrowsAsync<InvalidOperationException>(() => service.ExpireApprovalAsync(approval.Id));
        var expired = DateTime.UtcNow.AddMinutes(-1);
        await database.Database.ExecuteSqlInterpolatedAsync($"UPDATE teams.teams_approval SET expires_at={expired} WHERE id={approval.Id}");
        await Assert.ThrowsAsync<InvalidOperationException>(() => service.RecordDecisionAsync(approval.Id, TreasuryActor, "Treasury", _options.Approval.TreasuryGroupName, 1));
        await using var reader = Open();
        Assert.Equal(3, (await reader.TeamsApprovals.AsNoTracking().SingleAsync(entry => entry.Id == approval.Id)).Status);
        Assert.Empty(await Service(reader).GetDecisionsAsync(approval.Id));
        await reader.DisposeAsync();
        await Assert.ThrowsAsync<ObjectDisposedException>(() => Service(reader).GetApprovalAsync(approval.Id));
    }

    [SqlServerFact]
    public async Task AuditAndNotificationIntentCommitTogetherAndRetryOnlyFailedDestination()
    {
        var caseId = await SeedCaseAsync();
        var correlationId = Guid.NewGuid();
        Guid auditId;
        await using (var writer = Open())
        {
            var audit = new AuditWriter(Options.Create(_options), NullLogger<AuditWriter>.Instance, writer);
            var result = await audit.WriteCardActionAsync(caseId, Requester, "Requester", "approve",
                "private-test-card-token", false, correlationId, false);
            auditId = result.Id;
            Assert.DoesNotContain("private-test-card-token", result.PayloadJson!);
        }
        await using (var reader = Open())
        {
            var audit = new AuditWriter(Options.Create(_options), NullLogger<AuditWriter>.Instance, reader);
            Assert.Single(await audit.GetAuditLogsByCorrelationAsync(correlationId));
            Assert.True(await reader.TeamsApprovalOutbox.AnyAsync(entry => entry.Id == auditId));
            await reader.Database.ExecuteSqlInterpolatedAsync($"UPDATE teams.teams_approval_outbox SET next_attempt_at=DATEADD(DAY, 1, SYSUTCDATETIME()) WHERE id <> {auditId}");
        }
        var sink = new Mock<ITeamsApprovalNotificationSink>();
        sink.Setup(service => service.SendBusAsync(It.IsAny<TeamsApprovalOutboxEntry>(), It.IsAny<CancellationToken>())).Returns(Task.CompletedTask);
        sink.Setup(service => service.SendTeamsAsync(It.IsAny<TeamsApprovalOutboxEntry>(), It.IsAny<CancellationToken>())).ThrowsAsync(new HttpRequestException("test destination unavailable"));
        await using (var first = Open())
            Assert.True(await new TeamsApprovalOutboxDispatcher(first, sink.Object, NullLogger<TeamsApprovalOutboxDispatcher>.Instance).DispatchOneAsync(default));
        await using (var reader = Open())
        {
            var pending = await reader.TeamsApprovalOutbox.AsNoTracking().SingleAsync(entry => entry.Id == auditId);
            Assert.True(pending.BusDelivered);
            Assert.False(pending.TeamsDelivered);
            Assert.Equal(1, pending.Attempts);
            Assert.DoesNotContain("test destination unavailable", pending.LastError!);
            await reader.Database.ExecuteSqlInterpolatedAsync($"UPDATE teams.teams_approval_outbox SET next_attempt_at=SYSUTCDATETIME() WHERE id={auditId}");
        }
        sink.Setup(service => service.SendTeamsAsync(It.IsAny<TeamsApprovalOutboxEntry>(), It.IsAny<CancellationToken>())).Returns(Task.CompletedTask);
        await using (var retry = Open())
            Assert.True(await new TeamsApprovalOutboxDispatcher(retry, sink.Object, NullLogger<TeamsApprovalOutboxDispatcher>.Instance).DispatchOneAsync(default));
        sink.Verify(service => service.SendBusAsync(It.IsAny<TeamsApprovalOutboxEntry>(), It.IsAny<CancellationToken>()), Times.Once);
        await using var completed = Open();
        Assert.True((await completed.TeamsApprovalOutbox.SingleAsync(entry => entry.Id == auditId)).TeamsDelivered);
    }

    [SqlServerFact]
    public async Task FailedTransactionPersistsNeitherAuditNorOutbox()
    {
        await SeedCaseAsync();
        var eventId = Guid.NewGuid();
        await using (var writer = Open())
        {
            await using var transaction = await writer.Database.BeginTransactionAsync();
            writer.TeamsAuditLogs.Add(new TeamsAuditLogEntity { Id = eventId, Action = "TEST_ROLLBACK", CorrelationId = Guid.NewGuid(),
                Success = true, Timestamp = DateTime.UtcNow });
            await writer.SaveChangesAsync();
            await transaction.RollbackAsync();
        }
        await using var reader = Open();
        Assert.False(await reader.TeamsAuditLogs.AnyAsync(entry => entry.Id == eventId));
        Assert.False(await reader.TeamsApprovalOutbox.AnyAsync(entry => entry.Id == eventId));
    }

    [SqlServerFact]
    public async Task CaseUpdatesSurviveFreshInstances()
    {
        var caseId = await SeedCaseAsync();
        CaseService Cases(FabricDbContext database) => new(Options.Create(_options), NullLogger<CaseService>.Instance,
            Mock.Of<ITeamsClient>(), Mock.Of<ITeamsRoutingPolicy>(), Mock.Of<ITeamsMessageComposer>(), Mock.Of<ICaseStateMachine>(), database);
        await using (var writer = Open())
        {
            var service = Cases(writer);
            await service.UpdateCaseDetailsAsync(caseId, "Persisted summary", "Review", "PENDING");
            await service.UpdateTeamsThreadAsync(caseId, "team", "channel", "message", "https://example.invalid/thread");
            await service.SetPackUrlAsync(caseId, "https://example.invalid/pack");
        }
        await using var reader = Open();
        var restored = await Cases(reader).GetCaseAsync(caseId);
        Assert.Equal("Persisted summary", restored!.HumanSummary);
        Assert.Equal("message", restored.TeamsMessageId);
        Assert.Equal("https://example.invalid/pack", restored.PackUrl);
        Assert.Contains(await Cases(reader).GetOpenCasesAsync(), entry => entry.Id == caseId);
    }

    [SqlServerFact]
    public async Task CompetingActorsForOneGroupCannotBothVote()
    {
        var caseId = await SeedCaseAsync();
        await using var creator = Open();
        var approval = await Service(creator).CreateApprovalAsync(caseId, "ACTIVATE_R1", Requester, "Requester", Guid.NewGuid());
        await using var first = Open();
        await using var second = Open();
        var outcomes = await Task.WhenAll(
            Record.ExceptionAsync(() => Service(first).RecordDecisionAsync(approval.Id, TreasuryActor, "First", _options.Approval.TreasuryGroupName, 1)),
            Record.ExceptionAsync(() => Service(second).RecordDecisionAsync(approval.Id, ComplianceActor, "Second", _options.Approval.TreasuryGroupName, 1)));
        Assert.Single(outcomes, result => result is null);
        Assert.Single(outcomes, result => result is InvalidOperationException);
        await using var reader = Open();
        Assert.Single(await Service(reader).GetDecisionsAsync(approval.Id));
        Assert.True(await Service(reader).IsPendingAsync(approval.Id));
    }

    [SqlServerFact]
    public async Task CaseCreationRetryUsesStoredIdentityAndThread()
    {
        await SeedCaseAsync();
        var routing = new Mock<ITeamsRoutingPolicy>();
        routing.Setup(service => service.GetRoutingForEvent(It.IsAny<KoreNetEventDto>()))
            .Returns(new ChannelRoutingResult { TeamId = "test-team", ChannelId = "test-channel" });
        var client = new Mock<ITeamsClient>();
        client.Setup(service => service.PostMessageAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(),
            It.IsAny<string>(), It.IsAny<CancellationToken>())).ReturnsAsync(new TeamsMessagePostResponse
                { Success = true, MessageId = "persisted-message", WebUrl = "https://example.invalid/message" });
        var request = new KoreNetEventDto { CorrelationId = Guid.NewGuid(), KoreId = Guid.NewGuid(), Bank = "TEST",
            Amount = 1.2345m, Currency = "ZAR", Severity = "INFO", HumanSummary = "Test case" };
        CaseService Cases(FabricDbContext database) => new(Options.Create(_options), NullLogger<CaseService>.Instance,
            client.Object, routing.Object, Mock.Of<ITeamsMessageComposer>(), Mock.Of<ICaseStateMachine>(), database);
        Guid caseId;
        await using (var first = Open()) caseId = (await Cases(first).CreateCaseAsync(request)).Id;
        await using var second = Open();
        var retry = await Cases(second).CreateCaseAsync(request);
        Assert.Equal(caseId, retry.Id);
        Assert.Equal("persisted-message", retry.TeamsMessageId);
        Assert.Equal(1.2345m, retry.Amount);
        client.Verify(service => service.PostMessageAsync(It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(),
            It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Once);
        var approval = await Service(second).CreateApprovalAsync(caseId, "ACTIVATE_R1", Requester, "Requester", Guid.NewGuid());
        Assert.Equal(caseId, approval.CaseId);
    }

    [Fact]
    public async Task ReadinessFailsWhenPersistenceIsNotConfigured()
    {
        var services = new ServiceCollection();
        services.AddScoped<FabricDbContext>(_ => throw new InvalidOperationException("unconfigured"));
        using var provider = services.BuildServiceProvider();
        var check = new TeamsApprovalPersistenceHealthCheck(provider.GetRequiredService<IServiceScopeFactory>());
        Assert.Equal(HealthStatus.Unhealthy, (await check.CheckHealthAsync(new HealthCheckContext())).Status);
    }

    private const string VerifiedConnection =
        "Server=teams-db.database.windows.net;Initial Catalog=korenet_fabric;User ID=test;Password=test;Encrypt=True;TrustServerCertificate=False";

    private static IReadOnlyCollection<string> RegisteredHealthChecks(params (string Key, string? Value)[] settings)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(settings.Select(s => new KeyValuePair<string, string?>(s.Key, s.Value))).Build();
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(configuration);
        services.AddLogging();
        services.AddTeamsIntegration(configuration);
        using var provider = services.BuildServiceProvider();
        return provider.GetRequiredService<IOptions<HealthCheckServiceOptions>>()
            .Value.Registrations.Select(registration => registration.Name).ToList();
    }

    // An approval database that was never configured must not gate readiness for the whole
    // service; #7357 shipped this gate unconditionally and made the API undeployable.
    [Fact]
    public void ApprovalReadinessGateIsNotRegisteredWhenPersistenceIsUnconfigured()
    {
        Assert.DoesNotContain("teams-approval-persistence",
            RegisteredHealthChecks(("ConnectionStrings:FabricDb", VerifiedConnection)));
        Assert.DoesNotContain("teams-approval-persistence",
            RegisteredHealthChecks(("Teams:ApprovalPersistence:ExpectedDatabase", "korenet_fabric")));
    }

    [Fact]
    public void ApprovalReadinessGateIsRegisteredWhenPersistenceIsConfigured()
    {
        Assert.Contains("teams-approval-persistence", RegisteredHealthChecks(
            ("ConnectionStrings:FabricDb", VerifiedConnection),
            ("Teams:ApprovalPersistence:ExpectedDatabase", "korenet_fabric")));
    }

    // Fail-closed must survive: configured but non-conformant still registers AND fails.
    [Fact]
    public async Task ConfiguredButInvalidApprovalPersistenceStillFailsClosed()
    {
        var settings = new (string, string?)[]
        {
            ("ConnectionStrings:FabricDb", "Host=db.example.com;Database=korenet_fabric;Username=u;Password=p;SSL Mode=Require"),
            ("Teams:ApprovalPersistence:ExpectedDatabase", "korenet_fabric"),
        };
        Assert.Contains("teams-approval-persistence", RegisteredHealthChecks(settings));

        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(settings.Select(s => new KeyValuePair<string, string?>(s.Item1, s.Item2))).Build();
        var services = new ServiceCollection();
        services.AddSingleton<IConfiguration>(configuration);
        services.AddLogging();
        services.AddTeamsIntegration(configuration);
        using var provider = services.BuildServiceProvider();
        var check = new TeamsApprovalPersistenceHealthCheck(provider.GetRequiredService<IServiceScopeFactory>());
        Assert.Equal(HealthStatus.Unhealthy, (await check.CheckHealthAsync(new HealthCheckContext())).Status);
    }

    [SqlServerFact]
    public async Task R1ParametersPersistAndChangedRetriesRequireNewReview()
    {
        var caseId = await SeedCaseAsync();
        var correlation = Guid.NewGuid();
        Guid approvalId;
        await using (var first = Open())
        {
            var service = Service(first);
            var approval = await service.CreateR1ActivationApprovalAsync(caseId, Requester, "Requester", correlation,
                R1ActivationBindingTests.Parameters());
            approvalId = approval.Id;
            Assert.NotEqual(service.ComputeActionHash(caseId, R1ActivationBinding.ActionName, correlation), approval.ActionHash);
        }
        await using var second = Open();
        var restored = await Service(second).CreateR1ActivationApprovalAsync(caseId, Requester, "Requester", correlation,
            R1ActivationBindingTests.Parameters());
        Assert.Equal(approvalId, restored.Id);
        Assert.Contains(R1ActivationBinding.Validate(R1ActivationBindingTests.Parameters()).ParametersSha256, restored.ReviewContextJson!);
        await Assert.ThrowsAsync<InvalidOperationException>(() => Service(second).CreateR1ActivationApprovalAsync(caseId,
            Requester, "Requester", correlation, R1ActivationBindingTests.Parameters(true)));
        await Assert.ThrowsAsync<ArgumentException>(() => Service(second).CreateApprovalAsync(caseId,
            R1ActivationBinding.ActionName, Requester, "Requester", Guid.NewGuid()));
    }

    [SqlServerFact]
    public async Task SharedApprovalCardSupportsTwoDurableVotesAcrossRestart()
    {
        var caseId = await SeedCaseAsync();
        var services = new ServiceCollection();
        services.AddDbContext<TeamsApprovalDbContext>(options =>
            options.UseKoreDb(Environment.GetEnvironmentVariable("TEAMS_APPROVAL_TEST_CONNECTION"), SqlProvider));
        _options.CardSecurity.HmacSecret = "isolated-approval-card-test-signing-key";
        TeamsApprovalDto approval;
        string token;
        using (var provider = services.BuildServiceProvider())
        {
            await using var database = Open();
            approval = await Service(database).CreateApprovalAsync(caseId, "ACTIVATE_R1", Requester,
                "Requester", Guid.NewGuid());
            var signer = new CardTokenSigner(Options.Create(_options), NullLogger<CardTokenSigner>.Instance,
                new SqlCardNonceStore(provider.GetRequiredService<IServiceScopeFactory>()));
            token = signer.CreateApprovalToken(approval);
            Assert.True(signer.VerifyApprovalToken(token, approval, Guid.Parse(TreasuryActor)).IsValid);
            await Service(database).RecordDecisionAsync(approval.Id, TreasuryActor, "Treasury",
                _options.Approval.TreasuryGroupName, 1);
            Assert.True(await Service(database).IsPendingAsync(approval.Id));
        }
        using var restarted = services.BuildServiceProvider();
        var restoredSigner = new CardTokenSigner(Options.Create(_options), NullLogger<CardTokenSigner>.Instance,
            new SqlCardNonceStore(restarted.GetRequiredService<IServiceScopeFactory>()));
        Assert.False(restoredSigner.VerifyApprovalToken(token, approval, Guid.Parse(TreasuryActor)).IsValid);
        Assert.True(restoredSigner.VerifyApprovalToken(token, approval, Guid.Parse(ComplianceActor)).IsValid);
        await using var reader = Open();
        await Service(reader).RecordDecisionAsync(approval.Id, ComplianceActor, "Compliance",
            _options.Approval.ComplianceGroupName, 1);
        Assert.True(await Service(reader).IsApprovedAsync(approval.Id));
        Assert.Equal(2, await reader.TeamsApprovalDecisions.CountAsync(entry => entry.ApprovalId == approval.Id));
        Assert.False(restoredSigner.VerifyApprovalToken(token, approval, Guid.Parse(ComplianceActor)).IsValid);
    }

    [SqlServerFact]
    public async Task NonceClaimsAreAtomicAcrossInstancesAndSurviveRestart()
    {
        await SeedCaseAsync();
        var services = new ServiceCollection();
        services.AddDbContext<TeamsApprovalDbContext>(options =>
            options.UseKoreDb(Environment.GetEnvironmentVariable("TEAMS_APPROVAL_TEST_CONNECTION"), SqlProvider));
        var nonce = Guid.NewGuid().ToString();
        using (var provider = services.BuildServiceProvider())
        {
            var first = new SqlCardNonceStore(provider.GetRequiredService<IServiceScopeFactory>());
            var second = new SqlCardNonceStore(provider.GetRequiredService<IServiceScopeFactory>());
            var results = await Task.WhenAll(Task.Run(() => first.TryConsume(nonce, DateTimeOffset.UtcNow.AddMinutes(5))),
                Task.Run(() => second.TryConsume(nonce, DateTimeOffset.UtcNow.AddMinutes(5))));
            Assert.Single(results, result => result);
        }
        using var restarted = services.BuildServiceProvider();
        var restored = new SqlCardNonceStore(restarted.GetRequiredService<IServiceScopeFactory>());
        Assert.True(restored.Contains(nonce));
        Assert.False(restored.TryConsume(nonce, DateTimeOffset.UtcNow.AddMinutes(5)));
        await using var reader = Open();
        var rawCount = await reader.Database.SqlQuery<int>($"SELECT COUNT(*) AS [Value] FROM teams.teams_card_nonce WHERE nonce_sha256={nonce}").SingleAsync();
        Assert.Equal(0, rawCount);
    }

    [Theory]
    [InlineData("korenet_fabric", "true", "false", true)]
    [InlineData("wrong_database", "true", "false", false)]
    [InlineData("korenet_fabric", "false", "false", false)]
    [InlineData("korenet_fabric", "true", "true", false)]
    public void SqlServerPersistenceRequiresApprovedDatabaseAndVerifiedTls(
        string database, string encrypt, string trustServerCertificate, bool valid)
    {
        var connection = $"Server=teams-db.database.windows.net;Initial Catalog={database};" +
            $"User ID=test;Password=test;Encrypt={encrypt};TrustServerCertificate={trustServerCertificate}";
        if (valid) TeamsApprovalDatabaseTarget.Validate(connection, "korenet_fabric");
        else Assert.Throws<InvalidOperationException>(() =>
            TeamsApprovalDatabaseTarget.Validate(connection, "korenet_fabric"));
    }

    [Fact]
    public void SqlServerPersistenceRejectsNpgsqlSyntax()
    {
        Assert.Throws<InvalidOperationException>(() => TeamsApprovalDatabaseTarget.Validate(
            "Host=db.example.com;Database=korenet_fabric;Username=u;Password=p;SSL Mode=VerifyFull",
            "korenet_fabric"));
    }

    [Theory]
    [InlineData("#{SERVICEBUS_CONNECTION_STRING}#")]
    [InlineData("${SERVICEBUS_CONNECTION_STRING}")]
    public async Task NotificationSinkSkipsUnresolvedPlaceholdersAndUsesResolvedEnvironmentValue(string placeholder)
    {
        var key = Convert.ToBase64String(new byte[32]);
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["MessageBus:ServiceBusConnectionString"] = placeholder,
            ["SERVICEBUS_CONNECTION_STRING"] =
                "Endpoint=sb://unit-test.servicebus.windows.net/;" +
                "SharedAccessKeyName=unit-test;SharedAccessKey=" + key
        }).Build();

        await using var sink = new TeamsApprovalNotificationSink(
            configuration, Mock.Of<IHttpClientFactory>());

        Assert.NotNull(sink);
    }

    private static bool OutboxWorkerRegistered(params (string Key, string? Value)[] settings)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(settings.Select(s => new KeyValuePair<string, string?>(s.Key, s.Value))).Build();
        var services = new ServiceCollection();
        services.AddTeamsIntegration(configuration);
        return services.Any(descriptor =>
            descriptor.ServiceType == typeof(Microsoft.Extensions.Hosting.IHostedService)
            && descriptor.ImplementationType == typeof(TeamsApprovalOutboxWorker));
    }

    [Theory]
    [InlineData("Teams:ApprovalNotifications:ConnectionString")]
    [InlineData("MessageBus:ServiceBusConnectionString")]
    [InlineData("SERVICEBUS_CONNECTION_STRING")]
    [InlineData("Teams:ApprovalNotifications:ServiceBusNamespace")]
    [InlineData("SERVICE_BUS_NAMESPACE_FQDN")]
    [InlineData("MessageBus:Namespace")]
    public void OutboxWorkerRecognizesEverySupportedTransportKey(string key)
    {
        var value = key.Contains("ConnectionString") || key == "SERVICEBUS_CONNECTION_STRING"
            ? "Endpoint=sb://unit-test.servicebus.windows.net/;SharedAccessKeyName=unit-test;SharedAccessKey=" + Convert.ToBase64String(new byte[32])
            : "unit-test.servicebus.windows.net";
        Assert.True(OutboxWorkerRegistered((key, value)));
    }

    [Theory]
    [InlineData("#{UNRESOLVED}#")]
    [InlineData("${UNRESOLVED}")]
    [InlineData("  ")]
    public void OutboxWorkerSkipsUnresolvedHigherPriorityConfiguration(string placeholder)
    {
        Assert.True(OutboxWorkerRegistered(
            ("Teams:ApprovalNotifications:ServiceBusNamespace", placeholder),
            ("SERVICE_BUS_NAMESPACE_FQDN", placeholder),
            ("MessageBus:Namespace", "unit-test.servicebus.windows.net")));
        Assert.True(OutboxWorkerRegistered(
            ("Teams:ApprovalNotifications:ConnectionString", placeholder),
            ("MessageBus:ServiceBusConnectionString", placeholder),
            ("SERVICEBUS_CONNECTION_STRING", "Endpoint=sb://unit-test.servicebus.windows.net/;SharedAccessKeyName=unit-test;SharedAccessKey=" + Convert.ToBase64String(new byte[32]))));
    }

    [Fact]
    public void OutboxWorkerStaysUnregisteredWithoutResolvedTransport()
    {
        Assert.False(OutboxWorkerRegistered());
        Assert.False(OutboxWorkerRegistered(
            ("Teams:ApprovalNotifications:ConnectionString", "#{UNRESOLVED}#"),
            ("MessageBus:ServiceBusConnectionString", "${UNRESOLVED}"),
            ("SERVICEBUS_CONNECTION_STRING", " "),
            ("Teams:ApprovalNotifications:ServiceBusNamespace", "#{UNRESOLVED}#"),
            ("SERVICE_BUS_NAMESPACE_FQDN", "${UNRESOLVED}"),
            ("MessageBus:Namespace", "")));
    }
}
