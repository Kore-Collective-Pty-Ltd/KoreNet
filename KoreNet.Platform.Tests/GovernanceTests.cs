using Microsoft.Extensions.DependencyInjection;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Governance;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class GovernanceTests
{
    private static IGovernanceEngine Engine(Action<GovernanceOptions>? options = null)
        => TestHost.Build(options).GetRequiredService<IGovernanceEngine>();

    private static GovernanceRequest Req(ToolDescriptor tool, CorrelationContext ctx, decimal? cost = null)
        => new() { Tool = tool, Context = ctx, EstimatedCost = cost };

    [Fact]
    public void Allows_when_no_policy_is_triggered()
    {
        var decision = Engine().Evaluate(Req(TestHost.Tool("t.x"), TestHost.Context()));
        Assert.Equal(GovernanceEffect.Allow, decision.Effect);
        Assert.True(decision.IsAllowed);
    }

    [Fact]
    public void Denies_when_a_required_permission_is_missing()
    {
        var tool = TestHost.Tool("t.x", permissions: new[] { "finance.read" });
        var decision = Engine().Evaluate(Req(tool, TestHost.Context()));

        Assert.Equal(GovernanceEffect.Deny, decision.Effect);
        Assert.Equal("rbac", decision.DecidingPolicy);
    }

    [Fact]
    public void Allows_when_the_required_permission_is_granted()
    {
        var tool = TestHost.Tool("t.x", permissions: new[] { "finance.read" });
        var decision = Engine().Evaluate(Req(tool, TestHost.Context("finance.read")));

        Assert.Equal(GovernanceEffect.Allow, decision.Effect);
    }

    [Fact]
    public void Denies_when_tool_is_not_assigned_to_caller_tenant()
    {
        var tool = TestHost.Tool("t.x", tenants: new HashSet<string>(StringComparer.OrdinalIgnoreCase) { "acme" });
        var ctx = new CorrelationContext { Principal = new PlatformPrincipal { Id = "u", TenantId = "other" }, TenantId = "other" };

        var decision = Engine().Evaluate(Req(tool, ctx));

        Assert.Equal(GovernanceEffect.Deny, decision.Effect);
        Assert.Equal("tenant-enforcement", decision.DecidingPolicy);
    }

    [Fact]
    public void Denies_on_abac_attribute_mismatch()
    {
        var tool = TestHost.Tool("t.x");
        var withAttr = new ToolDescriptor
        {
            Metadata = new ToolMetadata
            {
                Tool = "t.x", Name = "t.x", Version = "1.0.0",
                Endpoint = new Uri("https://tools.local/api/tools/t.x/execute"),
                Attributes = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["clearance"] = "secret" },
            },
        };

        var noAttr = Engine().Evaluate(Req(withAttr, TestHost.Context()));
        Assert.Equal(GovernanceEffect.Deny, noAttr.Effect);
        Assert.Equal("abac", noAttr.DecidingPolicy);

        var ctx = new CorrelationContext
        {
            Principal = new PlatformPrincipal
            {
                Id = "u",
                Attributes = new Dictionary<string, string>(StringComparer.OrdinalIgnoreCase) { ["clearance"] = "secret" },
            },
        };
        Assert.Equal(GovernanceEffect.Allow, Engine().Evaluate(Req(withAttr, ctx)).Effect);
    }

    [Fact]
    public void Denies_when_cost_exceeds_hard_cap()
    {
        var engine = Engine(o => o.HardCostCap = 10m);
        var tool = TestHost.Tool("t.x", cost: 25m);

        var decision = engine.Evaluate(Req(tool, TestHost.Context()));

        Assert.Equal(GovernanceEffect.Deny, decision.Effect);
        Assert.Equal("cost-cap", decision.DecidingPolicy);
    }

    [Fact]
    public void Requires_approval_when_tool_is_flagged()
    {
        var tool = TestHost.Tool("t.x", requiresApproval: true);
        var decision = Engine().Evaluate(Req(tool, TestHost.Context()));

        Assert.Equal(GovernanceEffect.RequireApproval, decision.Effect);
        Assert.Equal("requires-approval-flag", decision.DecidingPolicy);
    }

    [Fact]
    public void Requires_approval_when_cost_exceeds_the_approval_threshold()
    {
        var engine = Engine(o => o.MaxCostPerCallBeforeApproval = 5m);
        var tool = TestHost.Tool("t.x", cost: 8m);

        var decision = engine.Evaluate(Req(tool, TestHost.Context()));

        Assert.Equal(GovernanceEffect.RequireApproval, decision.Effect);
        Assert.Equal("cost-approval", decision.DecidingPolicy);
    }

    [Fact]
    public void Requires_approval_when_risk_meets_threshold()
    {
        var engine = Engine(o => o.ApprovalRiskThreshold = 10d);
        var tool = TestHost.Tool("t.x", permissions: new[] { "p1" }); // risk = 10

        var decision = engine.Evaluate(Req(tool, TestHost.Context("p1")));

        Assert.Equal(GovernanceEffect.RequireApproval, decision.Effect);
        Assert.Equal("risk-approval", decision.DecidingPolicy);
        Assert.True(decision.RiskScore >= 10d);
    }

    [Fact]
    public void Enforces_per_principal_rate_limit()
    {
        var engine = Engine(o => { o.RateLimitPerWindow = 1; o.RateLimitWindow = TimeSpan.FromMinutes(5); });
        var tool = TestHost.Tool("t.x");
        var ctx = TestHost.Context();

        Assert.Equal(GovernanceEffect.Allow, engine.Evaluate(Req(tool, ctx)).Effect);
        var second = engine.Evaluate(Req(tool, ctx));

        Assert.Equal(GovernanceEffect.Deny, second.Effect);
        Assert.Equal("rate-limit", second.DecidingPolicy);
    }
}
