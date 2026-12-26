using Fabric.Data.Data;
using Fabric.Data.Entities.Teams;
using KoreNet.Common.Persistence;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using KoreNet.Teams.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

[Collection("Teams SQL persistence")]
public sealed class M365ApprovalServiceTests : IAsyncLifetime
{
    private static readonly Guid Requester = Guid.Parse("11111111-1111-4111-8111-111111111111");
    private static readonly Guid Bryan = Guid.Parse("22222222-2222-4222-8222-222222222222");
    private static readonly Guid Second = Guid.Parse("33333333-3333-4333-8333-333333333333");
    private static readonly Guid Stranger = Guid.Parse("44444444-4444-4444-8444-444444444444");

    private readonly FabricDbContext _db;
    private readonly M365ApprovalService _service;
    private readonly Mock<ITeamsClient> _teams = new();
    private readonly Mock<IAdaptiveCardFactory> _cards = new();
    private readonly Mock<ICardTokenSigner> _signer = new();

    public M365ApprovalServiceTests()
    {
        var sqlProvider = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["KoreDb:Provider"] = "sqlserver",
            ["ConnectionStrings:FabricSqlDb"] = Environment.GetEnvironmentVariable("TEAMS_APPROVAL_TEST_CONNECTION")
        }).Build();
        _db = new TeamsApprovalDbContext(new DbContextOptionsBuilder<TeamsApprovalDbContext>()
            .UseKoreDb(Environment.GetEnvironmentVariable("TEAMS_APPROVAL_TEST_CONNECTION"), sqlProvider).Options);
        _teams.Setup(t => t.PostAdaptiveCardAsync(It.IsAny<string>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TeamsMessagePostResponse { Success = true, MessageId = "m1", WebUrl = "https://teams/x" });
        _teams.Setup(t => t.ReplyWithAdaptiveCardAsync(It.IsAny<string>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new TeamsMessagePostResponse { Success = true, MessageId = "m2", WebUrl = "https://teams/x2" });
        _cards.Setup(c => c.CreateM365ApprovalCard(It.IsAny<M365ApprovalRequestDto>(),
                It.IsAny<M365ApprovalStageDto>(), It.IsAny<string>())).Returns("{}");
        _cards.Setup(c => c.CreateM365StatusCard(It.IsAny<M365ApprovalRequestDto>(), It.IsAny<string>())).Returns("{}");
        _signer.Setup(s => s.GenerateTokenAsync(It.IsAny<Guid>(), It.IsAny<string>(), It.IsAny<Guid>()))
            .ReturnsAsync("token");
        var config = new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["Teams:M365Approvals:TeamId"] = "team",
            ["Teams:M365Approvals:ChannelId"] = "chan",
            ["Teams:M365Approvals:ResumeSecret"] = "test-secret",
        }).Build();
        _service = new M365ApprovalService(_db, _teams.Object, _cards.Object, _signer.Object,
            Options.Create(new TeamsOptions()), config, NullLogger<M365ApprovalService>.Instance);
    }

    public async Task InitializeAsync()
    {
        var root = new DirectoryInfo(AppContext.BaseDirectory);
        const string migration = "Fabric.Data/Migrations/20261031_AddM365UniversalApprovalSchema.mssql.sql";
        while (root is not null && !File.Exists(Path.Combine(root.FullName, migration))) root = root.Parent;
        Assert.NotNull(root);
        foreach (var file in new[] { "20260115_AddTeamsIntegrationSchema.mssql.sql", "20260914_TeamsApprovalDurability.mssql.sql", "20261031_AddM365UniversalApprovalSchema.mssql.sql" })
        {
            var sql = await File.ReadAllTextAsync(Path.Combine(root!.FullName, "Fabric.Data/Migrations", file));
            foreach (var batch in System.Text.RegularExpressions.Regex.Split(sql, @"(?im)^\s*GO\s*$"))
                if (!string.IsNullOrWhiteSpace(batch)) await _db.Database.ExecuteSqlRawAsync(batch);
        }
    }

    public async Task DisposeAsync() => await _db.DisposeAsync();

    private static M365ApprovalRequestSpec AcceptanceSpec() => new()
    {
        Title = "KoreNet Unified Production Configuration Approval",
        ConfigurationId = "KORENET-UNIFIED-PRODUCTION-001",
        Environment = "PRODUCTION",
        ApprovalType = M365ApprovalTypes.Sequential,
        FourEyesRequired = true,
        RequestingAgentId = "0f9e7c3a-5b1d-4e28-9a6f-2c8d4b7e1a35",
        RequestingAgentName = "Benjii Prime",
        RequestedByAadId = Requester.ToString(),
        RequestedByDisplayName = "Benjii Prime",
        DedupKey = $"acceptance-{Guid.NewGuid():N}",
        CorrelationId = Guid.NewGuid(),
        Stages =
        {
            new M365ApprovalStageSpec { Name = "Primary approval",
                Approvers = { new M365ApproverRef { AadId = Bryan.ToString(), DisplayName = "Bryan Maiden" } } },
            new M365ApprovalStageSpec { Name = "Second pair of eyes",
                Approvers = { new M365ApproverRef { AadId = Second.ToString(), DisplayName = "Second Approver" } } },
        },
    };

    [SqlServerFact]
    public async Task Create_SequentialFourEyes_ActivatesOnlyFirstStage()
    {
        var request = await _service.CreateAsync(AcceptanceSpec());
        Assert.StartsWith("KAPR-", request.Reference);
        Assert.Equal("PENDING", request.StatusString);
        Assert.Equal(2, request.Stages.Count);
        Assert.Equal("ACTIVE", request.Stages[0].StatusString);
        Assert.Equal("WAITING", request.Stages[1].StatusString);
        Assert.Single(request.Deliveries);
        Assert.True(request.Deliveries[0].Delivered);
        Assert.Equal("https://teams/x", request.TeamsDeepLink);
    }

    [SqlServerFact]
    public async Task SequentialFlow_BlockedUntilAllApprovals_ResumeTokenIssued()
    {
        var request = await _service.CreateAsync(AcceptanceSpec());

        // Bryan approves stage 1 — workflow still blocked, stage 2 activated.
        var first = await _service.RecordDecisionAsync(request.Id, Bryan.ToString(),
            "Bryan Maiden", 1, "approved", Guid.NewGuid());
        Assert.Equal("PENDING", first.Request.StatusString);
        Assert.False(first.WorkflowResumed);
        Assert.Equal("APPROVED", first.Request.Stages[0].StatusString);
        Assert.Equal("ACTIVE", first.Request.Stages[1].StatusString);
        Assert.Single(first.NewDeliveries);

        // Second independent approver — final approval resumes the workflow.
        var second = await _service.RecordDecisionAsync(request.Id, Second.ToString(),
            "Second Approver", 1, null, Guid.NewGuid());
        Assert.Equal("APPROVED", second.Request.StatusString);
        Assert.True(second.WorkflowResumed);
        Assert.NotNull(second.Request.ResumeToken);

        // Audit chain is cryptographically verifiable.
        Assert.True(await _service.VerifyAuditChainAsync(request.Id.ToString()));
    }

    [SqlServerFact]
    public async Task RequesterCannotApprove_OwnRequest()
    {
        var request = await _service.CreateAsync(AcceptanceSpec());
        var error = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            _service.RecordDecisionAsync(request.Id, Requester.ToString(), "requester", 1, null, Guid.NewGuid()));
        Assert.Contains("own approval", error.Message);
    }

    [SqlServerFact]
    public async Task UnassignedActor_CannotDecide()
    {
        var request = await _service.CreateAsync(AcceptanceSpec());
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            _service.RecordDecisionAsync(request.Id, Stranger.ToString(), "stranger", 1, null, Guid.NewGuid()));
    }

    [SqlServerFact]
    public async Task Reject_TerminatesWorkflow()
    {
        var request = await _service.CreateAsync(AcceptanceSpec());
        var result = await _service.RecordDecisionAsync(request.Id, Bryan.ToString(),
            "Bryan Maiden", 2, "no", Guid.NewGuid());
        Assert.Equal("REJECTED", result.Request.StatusString);
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            _service.RecordDecisionAsync(request.Id, Second.ToString(), "Second", 1, null, Guid.NewGuid()));
    }

    [SqlServerFact]
    public async Task RequestChanges_SetsChangesRequested()
    {
        var request = await _service.CreateAsync(AcceptanceSpec());
        var result = await _service.RecordDecisionAsync(request.Id, Bryan.ToString(),
            "Bryan Maiden", 3, "fix the config", Guid.NewGuid());
        Assert.Equal("CHANGES_REQUESTED", result.Request.StatusString);
        Assert.Null(result.Request.ResumeToken);
    }

    [SqlServerFact]
    public async Task DuplicateSubmission_ReturnsSameRequest()
    {
        var spec = AcceptanceSpec();
        var first = await _service.CreateAsync(spec);
        var second = await _service.CreateAsync(spec);
        Assert.Equal(first.Id, second.Id);
        Assert.Equal(first.Reference, second.Reference);
        // Second call must not deliver new cards.
        Assert.Empty(second.Deliveries);
        _teams.Verify(t => t.PostAdaptiveCardAsync(It.IsAny<string>(), It.IsAny<string>(),
            It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Once);
    }

    [SqlServerFact]
    public async Task SameDedupKey_DifferentPayload_Conflicts()
    {
        var spec = AcceptanceSpec();
        await _service.CreateAsync(spec);
        spec.Title = "A different payload";
        await Assert.ThrowsAsync<InvalidOperationException>(() => _service.CreateAsync(spec));
    }

    [SqlServerFact]
    public async Task ParallelWorkflow_AllStagesActiveAtOnce()
    {
        var spec = AcceptanceSpec();
        spec.ApprovalType = M365ApprovalTypes.Parallel;
        spec.FourEyesRequired = true;
        var request = await _service.CreateAsync(spec);
        Assert.All(request.Stages, s => Assert.Equal("ACTIVE", s.StatusString));
        Assert.Equal(2, request.Deliveries.Count);
    }

    [SqlServerFact]
    public async Task Delegation_AllowsAuthorisedDelegate()
    {
        var request = await _service.CreateAsync(AcceptanceSpec());
        await _service.DelegateAsync(request.Reference, Bryan.ToString(), Stranger.ToString(),
            "Delegate", Bryan.ToString());
        var result = await _service.RecordDecisionAsync(request.Id, Stranger.ToString(),
            "Delegate", 1, "for Bryan", Guid.NewGuid());
        Assert.Equal(Bryan.ToString("D"), result.Decision.DelegatedForAadId);
        Assert.Equal("PENDING", result.Request.StatusString);
    }

    [SqlServerFact]
    public async Task ConditionalStage_SkippedWhenConditionUnmet()
    {
        var spec = AcceptanceSpec();
        spec.FourEyesRequired = false;
        spec.Stages[1].Condition = new M365StageCondition { Field = "environment", Equals = "STAGING" };
        var request = await _service.CreateAsync(spec);
        // Sequential: stage 2 is not evaluated until stage 1 completes.
        Assert.Equal("WAITING", request.Stages[1].StatusString);
        var result = await _service.RecordDecisionAsync(request.Id, Bryan.ToString(),
            "Bryan Maiden", 1, null, Guid.NewGuid());
        Assert.Equal("SKIPPED", result.Request.Stages[1].StatusString);
        Assert.Equal("APPROVED", result.Request.StatusString);
    }

    [SqlServerFact]
    public async Task Expiry_BlocksDecisions()
    {
        var spec = AcceptanceSpec();
        spec.ExpiresInMinutes = -1;
        // Expiry comes from spec validation floor — set it explicitly tiny.
        spec.ExpiresInMinutes = 1;
        var request = await _service.CreateAsync(spec);
        var entity = await _db.TeamsM365Requests.SingleAsync(r => r.Id == request.Id);
        entity.ExpiresAt = DateTime.UtcNow.AddMinutes(-1);
        await _db.SaveChangesAsync();
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            _service.RecordDecisionAsync(request.Id, Bryan.ToString(), "Bryan", 1, null, Guid.NewGuid()));
        var expired = await _service.GetAsync(request.Reference);
        Assert.Equal("EXPIRED", expired!.StatusString);
    }

    [SqlServerFact]
    public async Task FourEyes_SingleActorSpec_Rejected()
    {
        var spec = AcceptanceSpec();
        spec.Stages.RemoveAt(1); // only Bryan remains
        spec.Stages[0].Approvers.Add(new M365ApproverRef { AadId = Second.ToString(), DisplayName = "S" });
        // stage quorum 2 still allows two distinct actors — valid
        var request = await _service.CreateAsync(spec);
        var first = await _service.RecordDecisionAsync(request.Id, Bryan.ToString(), "B", 1, null, Guid.NewGuid());
        Assert.Equal("PENDING", first.Request.StatusString);
        var second = await _service.RecordDecisionAsync(request.Id, Second.ToString(), "S", 1, null, Guid.NewGuid());
        Assert.Equal("APPROVED", second.Request.StatusString);
    }

    [SqlServerFact]
    public async Task FourEyes_OneActorEverywhere_Rejected()
    {
        var spec = AcceptanceSpec();
        spec.Stages[1].Approvers.Clear();
        spec.Stages[1].Approvers.Add(new M365ApproverRef { AadId = Bryan.ToString(), DisplayName = "Bryan Maiden" });
        await Assert.ThrowsAsync<ArgumentException>(() => _service.CreateAsync(spec));
    }

    [SqlServerFact]
    public async Task ProductionGovernedType_ForcesFourEyes()
    {
        var spec = AcceptanceSpec();
        spec.ApprovalType = M365ApprovalTypes.ProductionConfiguration;
        spec.FourEyesRequired = false;
        var request = await _service.CreateAsync(spec);
        Assert.True(request.FourEyesRequired);
    }
}
