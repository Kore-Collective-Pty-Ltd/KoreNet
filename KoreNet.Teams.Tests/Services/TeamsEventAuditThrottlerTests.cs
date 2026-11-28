using KoreNet.Config.Options;
using KoreNet.Teams.Services;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public sealed class TeamsEventAuditThrottlerTests
{
    private static readonly DateTimeOffset T0 = new(2026, 11, 16, 12, 0, 0, TimeSpan.Zero);

    [Fact]
    public void AutomatedEventCoalescesSameCaseWithinWindowAndReportsSuppressedCount()
    {
        var throttler = Create();
        var correlationId = Guid.NewGuid();
        var caseId = Guid.NewGuid();

        var first = throttler.Evaluate("KOREOPS.AUTOREMEDIATION.ALERT", correlationId, caseId, T0);
        var second = throttler.Evaluate("KOREOPS.AUTOREMEDIATION.ALERT", correlationId, caseId, T0.AddMinutes(1));
        var third = throttler.Evaluate("KOREOPS.AUTOREMEDIATION.ALERT", correlationId, caseId, T0.AddMinutes(2));
        var rollover = throttler.Evaluate("KOREOPS.AUTOREMEDIATION.ALERT", correlationId, caseId, T0.AddMinutes(15));

        Assert.True(first.ShouldWrite);
        Assert.Equal(0, first.SuppressedSinceLastWrite);
        Assert.False(second.ShouldWrite);
        Assert.False(third.ShouldWrite);
        Assert.True(rollover.ShouldWrite);
        Assert.Equal(2, rollover.SuppressedSinceLastWrite);
        Assert.Equal("case", rollover.Scope);
    }

    [Fact]
    public void DifferentCasesCanWriteWithinWindowWhenTypeCeilingIsRaised()
    {
        var throttler = Create(options => options.MaxWritesPerEventTypePerWindow = 3);
        var correlationId = Guid.NewGuid();

        var decisions = Enumerable.Range(0, 4)
            .Select(_ => throttler.Evaluate(
                "KOREOPS.AUTOREMEDIATION.ALERT",
                correlationId,
                Guid.NewGuid(),
                T0.AddSeconds(1)))
            .ToArray();

        Assert.Equal(3, decisions.Count(decision => decision.ShouldWrite));
        Assert.Single(decisions, decision => !decision.ShouldWrite);
        Assert.Equal("SuppressedByEventTypeWindow", decisions.Last().Reason);
    }

    [Fact]
    public void DefaultEventTypeCeilingBoundsFreshCorrelationFloods()
    {
        var throttler = Create();

        var first = throttler.Evaluate("KOREOPS.AUTOREMEDIATION.ALERT", Guid.NewGuid(), Guid.NewGuid(), T0);
        var second = throttler.Evaluate("KOREOPS.AUTOREMEDIATION.ALERT", Guid.NewGuid(), Guid.NewGuid(), T0.AddSeconds(1));

        Assert.True(first.ShouldWrite);
        Assert.False(second.ShouldWrite);
        Assert.Equal("SuppressedByEventTypeWindow", second.Reason);
    }

    [Fact]
    public void HumanMeaningfulApprovalEventsAreNeverThrottled()
    {
        var throttler = Create();
        var correlationId = Guid.NewGuid();
        var caseId = Guid.NewGuid();

        var first = throttler.Evaluate("PAYMENT.APPROVAL.REQUESTED", correlationId, caseId, T0);
        var second = throttler.Evaluate("PAYMENT.APPROVAL.REQUESTED", correlationId, caseId, T0.AddSeconds(1));

        var bankApprovalFirst = throttler.Evaluate("BANK_APPROVAL_REQUIRED", correlationId, caseId, T0);
        var bankApprovalSecond = throttler.Evaluate("BANK_APPROVAL_REQUIRED", correlationId, caseId, T0.AddSeconds(1));

        Assert.True(first.ShouldWrite);
        Assert.True(second.ShouldWrite);
        Assert.True(bankApprovalFirst.ShouldWrite);
        Assert.True(bankApprovalSecond.ShouldWrite);
        Assert.False(first.IsAutomatedEvent);
        Assert.Equal("HumanMeaningfulEvent", first.Reason);
    }

    [Fact]
    public void NonAutomatedPaymentEventsPassThroughWithoutThrottling()
    {
        var throttler = Create();
        var correlationId = Guid.NewGuid();
        var caseId = Guid.NewGuid();

        var first = throttler.Evaluate("PAYMENT.LIMBO_DETECTED", correlationId, caseId, T0);
        var second = throttler.Evaluate("PAYMENT.LIMBO_DETECTED", correlationId, caseId, T0.AddSeconds(1));

        Assert.True(first.ShouldWrite);
        Assert.True(second.ShouldWrite);
        Assert.Equal("EventTypeNotAutomated", first.Reason);
    }

    [Fact]
    public void DisabledThrottlePassesAllEventsThrough()
    {
        var throttler = Create(options => options.Enabled = false);
        var correlationId = Guid.NewGuid();
        var caseId = Guid.NewGuid();

        var first = throttler.Evaluate("KOREOPS.AUTOREMEDIATION.ALERT", correlationId, caseId, T0);
        var second = throttler.Evaluate("KOREOPS.AUTOREMEDIATION.ALERT", correlationId, caseId, T0.AddSeconds(1));

        Assert.True(first.ShouldWrite);
        Assert.True(second.ShouldWrite);
        Assert.Equal("ThrottleDisabled", first.Reason);
    }

    [Fact]
    public void ConfiguredRegexCanClassifyAdditionalAutomatedStreams()
    {
        var throttler = Create(options =>
        {
            options.AutomatedEventTypeRegexPatterns = new[] { "^OPS\\.NOISE" };
        });

        var first = throttler.Evaluate("OPS.NOISE.ALERT", Guid.NewGuid(), Guid.NewGuid(), T0);
        var second = throttler.Evaluate("OPS.NOISE.ALERT", Guid.NewGuid(), Guid.NewGuid(), T0.AddSeconds(1));

        Assert.True(first.ShouldWrite);
        Assert.False(second.ShouldWrite);
    }

    [Fact]
    public async Task ConcurrentEvaluationsForOneAutomatedTypeProduceAtMostOneDefaultWrite()
    {
        var throttler = Create();

        var decisions = await Task.WhenAll(Enumerable.Range(0, 100).Select(_ => Task.Run(() =>
            throttler.Evaluate("KOREOPS.AUTOREMEDIATION.ALERT", Guid.NewGuid(), Guid.NewGuid(), T0))));

        Assert.Single(decisions, decision => decision.ShouldWrite);
        Assert.Equal(99, decisions.Count(decision => !decision.ShouldWrite));
    }

    private static TeamsEventAuditThrottler Create(Action<TeamsEventThrottlingOptions>? configure = null)
    {
        var options = new TeamsEventThrottlingOptions();
        configure?.Invoke(options);
        return new TeamsEventAuditThrottler(options);
    }
}
