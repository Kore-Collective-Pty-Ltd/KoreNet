using System.Text.Json;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Seeding;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// Approval engine + chain service tests (§33): serial order enforcement,
/// parallel all-required, threshold count, quorum percentage math, delegated
/// authority windows, and the seeded bank | sovereign | vendor chains.
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class ApprovalEngineTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly ApprovalChainService _chains;

    public ApprovalEngineTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"approval-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        _db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        _db.Templates.AddRange(CatalogueSeed.Templates());
        _db.JurisdictionPacks.AddRange(CatalogueSeed.Jurisdictions());
        _db.Policies.AddRange(CatalogueSeed.Policies());
        _db.SaveChanges();

        var hasher = new DsmHasher();
        var audit = new AuditFabric(_db, hasher);
        _onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(),
            audit, new RegistryQueryService(_db));
        _chains = new ApprovalChainService(_db, _onboarding, audit);
    }

    public void Dispose() => _db.Dispose();

    private Task<OnboardingApplicationEntity> InitiateAsync(string kind = "BANK")
        => _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: kind, Subtype: "commercial-bank", EntityName: "Chain Test Bank",
            Jurisdiction: "ZA", EntryChannel: "admin", TemplateKey: null,
            Payload: null, ParentOnboardingId: null, IdempotencyKey: null, Actor: "tester"));

    private Task<ApprovalChainDefinitionEntity> DefineAsync(
        string key, string mode, List<ApprovalEngine.StageDef> stages,
        int? threshold = null, int? quorum = null,
        List<ApprovalEngine.DelegationRule>? rules = null, bool active = true)
        => _chains.DefineChainAsync(key, "submission", mode, stages,
            threshold, quorum, rules, null, active, "tester");

    private Task<ApprovalChainService.DecideResult> DecideAsync(
        string onboardingId, string chainKey, string stage, string role,
        string decision = "APPROVED", string approver = "approver")
        => _chains.DecideAsync(onboardingId, "submission", chainKey, stage,
            approver, role, decision, null, "tester");

    // ---------- serial ----------

    [Fact]
    public async Task Serial_EnforcesDeclaredOrder_AndExposesBlockedStages()
    {
        var app = await InitiateAsync();
        await DefineAsync("serial-bank", "serial", new()
        {
            new("compliance", "compliance", true, 1),
            new("risk", "risk", true, 2),
            new("final", "final", true, 3),
        });

        // Head-of-line only: risk cannot be approved before compliance.
        var jump = () => DecideAsync(app.OnboardingId, "serial-bank", "risk", "risk");
        await jump.Should().ThrowAsync<InvalidOperationException>().WithMessage("*before*");

        var first = await DecideAsync(app.OnboardingId, "serial-bank", "compliance", "compliance");
        first.Satisfied.Should().BeFalse();
        first.PendingStages.Should().Equal("risk");   // next stage only, not the whole tail

        var status = (await _chains.ChainStatusAsync(app.OnboardingId, "submission", "serial-bank")).Single();
        status.Stages.Single(s => s.Stage == "compliance").Status.Should().Be("APPROVED");
        status.Stages.Single(s => s.Stage == "risk").Status.Should().Be("PENDING");
        status.Stages.Single(s => s.Stage == "final").Status.Should().Be("BLOCKED");

        await DecideAsync(app.OnboardingId, "serial-bank", "risk", "risk");
        var done = await DecideAsync(app.OnboardingId, "serial-bank", "final", "final");
        done.Satisfied.Should().BeTrue();
        done.ChainState.Should().Be("SATISFIED");
        done.PendingStages.Should().BeEmpty();
    }

    // ---------- parallel ----------

    [Fact]
    public async Task Parallel_RequiresAllRequiredStages_InAnyOrder()
    {
        var app = await InitiateAsync();
        await DefineAsync("par", "parallel", new()
        {
            new("procurement", "procurement", true, 1),
            new("security", "security", true, 2),
            new("compliance", "compliance", true, 3),
        });

        var d1 = await DecideAsync(app.OnboardingId, "par", "security", "security");  // out of declared order — allowed
        d1.Satisfied.Should().BeFalse();
        d1.PendingStages.Should().BeEquivalentTo("procurement", "compliance");

        var d2 = await DecideAsync(app.OnboardingId, "par", "procurement", "procurement");
        d2.Satisfied.Should().BeFalse();
        d2.PendingStages.Should().Equal("compliance");

        var d3 = await DecideAsync(app.OnboardingId, "par", "compliance", "compliance");
        d3.Satisfied.Should().BeTrue();
        d3.PendingStages.Should().BeEmpty();
    }

    // ---------- threshold ----------

    [Fact]
    public async Task Threshold_SatisfiedWhenApprovedCountReached()
    {
        var app = await InitiateAsync();
        await DefineAsync("thr", "threshold", new()
        {
            new("a", "r1", true, 1),
            new("b", "r2", true, 2),
            new("c", "r3", true, 3),
        }, threshold: 2);

        var d1 = await DecideAsync(app.OnboardingId, "thr", "c", "r3");
        d1.Satisfied.Should().BeFalse();

        var d2 = await DecideAsync(app.OnboardingId, "thr", "a", "r1");
        d2.Satisfied.Should().BeTrue();               // 2 of 3 approved — threshold met
        d2.ChainState.Should().Be("SATISFIED");
        d2.PendingStages.Should().Equal("b");         // informational: stage b undecided
    }

    [Fact]
    public void Threshold_NullCount_FailsClosedToAllRequired()
    {
        var chain = new ApprovalChainDefinitionEntity
        {
            Mode = "threshold", ThresholdCount = null,
            StagesJson = "[{\"stage\":\"a\",\"role\":\"r\",\"required\":true,\"order\":1}," +
                         "{\"stage\":\"b\",\"role\":\"r\",\"required\":true,\"order\":2}]"
        };
        var eval = ApprovalEngine.EvaluateChain(chain, new[]
        {
            new OnboardingApprovalEntity { Stage = "a", Decision = "APPROVED" }
        });
        eval.Satisfied.Should().BeFalse();            // null threshold → all required stages
    }

    // ---------- quorum ----------

    [Theory]
    [InlineData(100, 4, 4)]
    [InlineData(75, 4, 3)]
    [InlineData(50, 3, 2)]
    [InlineData(34, 3, 2)]   // ceil(1.02)
    [InlineData(1, 4, 1)]
    [InlineData(null, 4, 4)] // null pct → 100 (fail closed)
    public void Quorum_CeilingMath(int? pct, int total, int expected)
        => ApprovalEngine.RequiredForQuorum(pct, total).Should().Be(expected);

    [Fact]
    public async Task Quorum_SatisfiedAtCeilingCount()
    {
        var app = await InitiateAsync();
        await DefineAsync("quo", "quorum", new()
        {
            new("compliance", "compliance", true, 1),
            new("risk", "risk", true, 2),
            new("sovereign_office", "sovereign_office", true, 3),
            new("final", "final", true, 4),
        }, quorum: 75);   // ceil(0.75 x 4) = 3 required approvals

        await DecideAsync(app.OnboardingId, "quo", "compliance", "compliance");
        var d2 = await DecideAsync(app.OnboardingId, "quo", "risk", "risk");
        d2.Satisfied.Should().BeFalse();

        var d3 = await DecideAsync(app.OnboardingId, "quo", "final", "final");
        d3.Satisfied.Should().BeTrue();               // 3 of 4 meets 75% quorum
        d3.PendingStages.Should().Equal("sovereign_office");
    }

    // ---------- delegated ----------

    [Fact]
    public async Task Delegated_ExpiredWindow_GrantsNoAuthority()
    {
        var app = await InitiateAsync();
        var now = DateTime.UtcNow;
        await DefineAsync("del-expired", "delegated",
            new() { new("treasury_signoff", "treasury", true, 1) },
            rules: new()
            {
                new("treasury", "deputy_treasury", now.AddDays(-10), now.AddDays(-1), null)
            });

        // The delegate's window has lapsed — the decision is refused, fail closed.
        var act = () => DecideAsync(app.OnboardingId, "del-expired", "treasury_signoff", "deputy_treasury");
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*delegated authority*");

        // The role holder always retains authority.
        var ok = await DecideAsync(app.OnboardingId, "del-expired", "treasury_signoff", "treasury");
        ok.Satisfied.Should().BeTrue();
    }

    [Fact]
    public async Task Delegated_LiveWindow_AllowsDelegate()
    {
        var app = await InitiateAsync();
        var now = DateTime.UtcNow;
        await DefineAsync("del-live", "delegated",
            new() { new("treasury_signoff", "treasury", true, 1) },
            rules: new()
            {
                new("treasury", "deputy_treasury", now.AddDays(-1), now.AddDays(1), 1_000_000m)
            });

        var ok = await DecideAsync(app.OnboardingId, "del-live", "treasury_signoff", "deputy_treasury");
        ok.Satisfied.Should().BeTrue();
    }

    [Fact]
    public void Delegated_DecisionInsideWindow_Counts_AfterWindowLapses()
    {
        var now = DateTime.UtcNow;
        var chain = new ApprovalChainDefinitionEntity
        {
            Mode = "delegated",
            StagesJson = "[{\"stage\":\"pay\",\"role\":\"treasury\",\"required\":true,\"order\":1}]",
            DelegationRulesJson = JsonSerializer.Serialize(new[]
            {
                new ApprovalEngine.DelegationRule("treasury", "deputy", now.AddDays(-10), now.AddDays(-5), null)
            })
        };

        // A decision attested while the window was open still counts after expiry.
        var inside = ApprovalEngine.EvaluateChain(chain, new[]
        {
            new OnboardingApprovalEntity
            {
                Stage = "pay", Decision = "APPROVED",
                Signature = "role:deputy", DecidedAt = now.AddDays(-7)
            }
        });
        inside.Satisfied.Should().BeTrue();

        // A decision attested outside the window does not count.
        var outside = ApprovalEngine.EvaluateChain(chain, new[]
        {
            new OnboardingApprovalEntity
            {
                Stage = "pay", Decision = "APPROVED",
                Signature = "role:deputy", DecidedAt = now.AddDays(-2)
            }
        });
        outside.Satisfied.Should().BeFalse();
    }

    // ---------- rejection / fail-closed ----------

    [Fact]
    public async Task Rejection_OnRequiredStage_FailsChainPermanently()
    {
        var app = await InitiateAsync();
        await DefineAsync("rej", "parallel", new()
        {
            new("a", "r1", true, 1),
            new("b", "r2", true, 2),
        });

        var rejected = await DecideAsync(app.OnboardingId, "rej", "a", "r1", "REJECTED");
        rejected.ChainState.Should().Be("REJECTED");
        rejected.Satisfied.Should().BeFalse();

        // Approving every remaining stage cannot resurrect a rejected chain.
        var after = await DecideAsync(app.OnboardingId, "rej", "b", "r2");
        after.Satisfied.Should().BeFalse();
        after.ChainState.Should().Be("REJECTED");
    }

    [Fact]
    public async Task InactiveChain_RefusesDecisions()
    {
        var app = await InitiateAsync();
        await DefineAsync("off", "parallel",
            new() { new("a", "r", true, 1) }, active: false);

        var act = () => DecideAsync(app.OnboardingId, "off", "a", "r");
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*inactive*");
    }

    [Fact]
    public void MalformedOrEmptyDefinitions_FailClosed()
    {
        var approvals = Array.Empty<OnboardingApprovalEntity>();

        var badJson = new ApprovalChainDefinitionEntity { Mode = "serial", StagesJson = "{not-json" };
        ApprovalEngine.EvaluateChain(badJson, approvals).Satisfied.Should().BeFalse();

        var noStages = new ApprovalChainDefinitionEntity { Mode = "serial", StagesJson = "[]" };
        ApprovalEngine.EvaluateChain(noStages, approvals).Satisfied.Should().BeFalse();

        var unknownMode = new ApprovalChainDefinitionEntity
        {
            Mode = "chaos",
            StagesJson = "[{\"stage\":\"a\",\"role\":\"r\",\"required\":true,\"order\":1}]"
        };
        ApprovalEngine.EvaluateChain(unknownMode, approvals).Satisfied.Should().BeFalse();
    }

    // ---------- seeded defaults ----------

    [Fact]
    public async Task SeedDefaults_InsertsBuiltInChains_Idempotent()
    {
        (await _chains.SeedDefaultsAsync("tester")).Should().Be(3);
        (await _chains.SeedDefaultsAsync("tester")).Should().Be(0);   // idempotent

        var chains = await _chains.ListChainsAsync();
        chains.Select(c => c.ChainKey).Should().Equal("bank", "sovereign", "vendor");
        chains.Select(c => c.Mode).Should().Equal("serial", "quorum", "parallel");
        chains.Should().OnlyContain(c => ApprovalEngine.Stages(c).Count > 0);
        chains.Single(c => c.ChainKey == "sovereign").QuorumPct.Should().Be(75);
    }

    [Fact]
    public async Task ChainStatus_FiltersChainsByOnboardingKind()
    {
        var app = await InitiateAsync("BANK");
        await _chains.SeedDefaultsAsync("tester");

        var statuses = await _chains.ChainStatusAsync(app.OnboardingId, "submission");
        statuses.Select(s => s.ChainKey).Should().Equal("bank");   // sovereign/vendor don't apply to BANK
        statuses[0].Stages.Should().HaveCount(7);
        statuses[0].Stages.Should().OnlyContain(s => s.Status == "PENDING" || s.Status == "BLOCKED");
    }
}
