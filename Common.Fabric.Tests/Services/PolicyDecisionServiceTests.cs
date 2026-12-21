using Common.Fabric.Audit;
using Common.Fabric.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.DependencyInjection;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.Services;

public sealed class PolicyDecisionServiceTests
{
    [Fact]
    public async Task Evaluate_DenyOverridesPermitWithDeterministicLineage()
    {
        var rules = new[]
        {
            Rule("permit-zar", UnifiedPolicyEffect.Permit, 20, "currency", UnifiedPolicyOperator.Equals, "ZAR"),
            Rule("deny-sanctioned", UnifiedPolicyEffect.Deny, 10, "sanctions", UnifiedPolicyOperator.Equals, "hit")
        };
        var service = CreateService(rules, out var audit);
        var request = Request(new Dictionary<string, string> { ["currency"] = "ZAR", ["sanctions"] = "hit" });

        var first = await service.EvaluateAsync(request);
        var second = await service.EvaluateAsync(request);

        Assert.Equal(UnifiedPolicyEffect.Deny, first.Effect);
        Assert.Equal("DENY_OVERRIDE:deny-sanctioned", first.Reason);
        Assert.Equal(first.LineageSha256, second.LineageSha256);
        Assert.Empty(first.Obligations);
        audit.Verify(trail => trail.LogAsync("policy_decision_evaluated", It.IsAny<object>()), Times.Exactly(2));
    }

    [Fact]
    public async Task Evaluate_PermitCollectsDeduplicatedObligations()
    {
        var obligation = new UnifiedPolicyObligation { Id = "human-approval", Type = "approval_required" };
        var rules = new[]
        {
            Rule("permit-one", UnifiedPolicyEffect.Permit, 10, "currency", UnifiedPolicyOperator.Equals, "ZAR", obligation),
            Rule("permit-two", UnifiedPolicyEffect.Permit, 20, "region", UnifiedPolicyOperator.In, "ZA", "BW", obligation)
        };
        var service = CreateService(rules, out _);

        var decision = await service.EvaluateAsync(Request(new Dictionary<string, string>
        {
            ["currency"] = "ZAR", ["region"] = "ZA"
        }));

        Assert.Equal(UnifiedPolicyEffect.Permit, decision.Effect);
        Assert.Single(decision.Obligations);
        Assert.Equal("human-approval", decision.Obligations[0].Id);
    }

    [Fact]
    public async Task Evaluate_UnknownPolicyFailsClosedAndIsAudited()
    {
        var service = CreateService([], out var audit);

        var decision = await service.EvaluateAsync(Request(new Dictionary<string, string>()));

        Assert.Equal(UnifiedPolicyEffect.Deny, decision.Effect);
        Assert.Equal("POLICY_NOT_FOUND", decision.Reason);
        audit.Verify(trail => trail.LogAsync("policy_decision_evaluated", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task Evaluate_SourceFailureFailsClosedWithDistinctReason()
    {
        var source = new Mock<IPolicyRuleSource>();
        source.Setup(item => item.GetRulesAsync("payment-release", 1, It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("catalogue unavailable"));
        var audit = new Mock<IAuditTrail>();
        audit.Setup(item => item.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        var service = new PolicyDecisionService(source.Object, audit.Object, NullLogger<PolicyDecisionService>.Instance);

        var decision = await service.EvaluateAsync(Request(new Dictionary<string, string>()));

        Assert.Equal(UnifiedPolicyEffect.Deny, decision.Effect);
        Assert.Equal("POLICY_SOURCE_UNAVAILABLE", decision.Reason);
        audit.Verify(trail => trail.LogAsync("policy_decision_evaluated", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task Simulate_ProducesDecisionAndAuditsSimulationFlag()
    {
        var service = CreateService(
            [Rule("permit", UnifiedPolicyEffect.Permit, 1, "channel", UnifiedPolicyOperator.Exists)],
            out var audit);

        var decision = await service.SimulateAsync(Request(new Dictionary<string, string> { ["channel"] = "api" }));

        Assert.True(decision.IsSimulation);
        Assert.Equal(UnifiedPolicyEffect.Permit, decision.Effect);
        audit.Verify(trail => trail.LogAsync("policy_decision_evaluated", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task Evaluate_AuditFailureDoesNotReturnUnauditedDecision()
    {
        var source = new Mock<IPolicyRuleSource>();
        source.Setup(item => item.GetRulesAsync("payment-release", 1, It.IsAny<CancellationToken>()))
            .ReturnsAsync([Rule("permit", UnifiedPolicyEffect.Permit, 1, "channel", UnifiedPolicyOperator.Exists)]);
        var audit = new Mock<IAuditTrail>();
        audit.Setup(item => item.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
            .ThrowsAsync(new InvalidOperationException("audit unavailable"));
        var service = new PolicyDecisionService(source.Object, audit.Object, NullLogger<PolicyDecisionService>.Instance);

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            service.EvaluateAsync(Request(new Dictionary<string, string> { ["channel"] = "api" })));
    }

    [Fact]
    public async Task InMemorySource_ReturnsOnlyRequestedImmutableVersion()
    {
        var versionOne = Rule("v1", UnifiedPolicyEffect.Deny, 1, "channel", UnifiedPolicyOperator.Exists);
        var versionTwo = versionOne with { RuleId = "v2", PolicyVersion = 2 };
        var source = new InMemoryPolicyRuleSource([versionTwo, versionOne]);

        var result = await source.GetRulesAsync("payment-release", 1);

        Assert.Single(result);
        Assert.Equal("v1", result[0].RuleId);
    }

    [Fact]
    public void DependencyInjection_RejectsDuplicateRuleIdentityAtStartup()
    {
        var rule = Rule("duplicate", UnifiedPolicyEffect.Deny, 1, "channel", UnifiedPolicyOperator.Exists);
        var services = new ServiceCollection();

        Assert.Throws<InvalidOperationException>(() =>
            services.AddUnifiedPolicyDecisionService([rule, rule]));
    }

    [Fact]
    public async Task Evaluate_LineageIsIndependentOfObligationDictionaryInsertionOrder()
    {
        var firstObligation = new UnifiedPolicyObligation
        {
            Id = "review",
            Type = "manual_review",
            Parameters = new Dictionary<string, string> { ["zeta"] = "2", ["alpha"] = "1" }
        };
        var secondObligation = firstObligation with
        {
            Parameters = new Dictionary<string, string> { ["alpha"] = "1", ["zeta"] = "2" }
        };
        var first = CreateService(
            [Rule("permit", UnifiedPolicyEffect.Permit, 1, "channel", UnifiedPolicyOperator.Exists, firstObligation)],
            out _);
        var second = CreateService(
            [Rule("permit", UnifiedPolicyEffect.Permit, 1, "channel", UnifiedPolicyOperator.Exists, secondObligation)],
            out _);
        var request = Request(new Dictionary<string, string> { ["channel"] = "api" });

        var firstDecision = await first.EvaluateAsync(request);
        var secondDecision = await second.EvaluateAsync(request);

        Assert.Equal(firstDecision.LineageSha256, secondDecision.LineageSha256);
        Assert.Equal(firstDecision.RuleLineage[0].RuleSha256, secondDecision.RuleLineage[0].RuleSha256);
    }

    private static PolicyDecisionService CreateService(
        IReadOnlyList<UnifiedPolicyRule> rules,
        out Mock<IAuditTrail> audit)
    {
        var source = new Mock<IPolicyRuleSource>();
        source.Setup(item => item.GetRulesAsync("payment-release", 1, It.IsAny<CancellationToken>()))
            .ReturnsAsync(rules);
        audit = new Mock<IAuditTrail>();
        audit.Setup(item => item.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        return new PolicyDecisionService(source.Object, audit.Object, NullLogger<PolicyDecisionService>.Instance);
    }

    private static UnifiedPolicyRequest Request(IReadOnlyDictionary<string, string> attributes) => new()
    {
        PolicyId = "payment-release",
        PolicyVersion = 1,
        CorrelationId = "5cfdb02c-2fec-4e72-ae30-adacfc805450",
        CausationId = "request-001",
        SubjectKoreId = "KID-0123456789ABCD",
        Action = "payment.release.evaluate",
        Attributes = attributes
    };

    private static UnifiedPolicyRule Rule(
        string id,
        UnifiedPolicyEffect effect,
        int priority,
        string attribute,
        UnifiedPolicyOperator policyOperator,
        params object[] valuesAndObligations)
    {
        var values = valuesAndObligations.OfType<string>().ToArray();
        var obligations = valuesAndObligations.OfType<UnifiedPolicyObligation>().ToArray();
        return new UnifiedPolicyRule
        {
            RuleId = id,
            PolicyId = "payment-release",
            PolicyVersion = 1,
            Priority = priority,
            Effect = effect,
            Conditions = [new UnifiedPolicyCondition { Attribute = attribute, Operator = policyOperator, Values = values }],
            Obligations = obligations
        };
    }
}