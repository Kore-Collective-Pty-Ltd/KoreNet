using FluentAssertions;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

/// <summary>
/// The central invariant: a check cannot report Passed unless it recorded evidence.
/// </summary>
public sealed class CheckResultEvidenceInvariantTests
{
    [Fact]
    public void Passed_Without_Evidence_Is_Downgraded_To_Skipped()
    {
        var result = new CheckResult(
            "ledger_state_consistent_treasury", "Ledger/treasury",
            CheckStatus.Passed, "Ledger state consistent", IsGenesisBlocker: true);

        result.Status.Should().Be(CheckStatus.Skipped);
        result.IsEvidenced.Should().BeFalse();
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    public void Blank_Evidence_Does_Not_Count(string? evidence)
    {
        var result = new CheckResult(
            "check", "entity", CheckStatus.Passed, "detail", false, evidence);

        result.Status.Should().Be(CheckStatus.Skipped);
    }

    [Fact]
    public void Passed_With_Evidence_Is_Preserved()
    {
        var result = new CheckResult(
            "sentinel_armed", "GoLive/Sentinel",
            CheckStatus.Passed, "Sentinel armed and autonomous", true,
            "{\"IsArmed\":true,\"IsAutonomous\":true}");

        result.Status.Should().Be(CheckStatus.Passed);
        result.IsEvidenced.Should().BeTrue();
    }

    [Theory]
    [InlineData(CheckStatus.Failed)]
    [InlineData(CheckStatus.Error)]
    [InlineData(CheckStatus.Warning)]
    [InlineData(CheckStatus.Skipped)]
    public void Non_Pass_Statuses_Are_Never_Altered(CheckStatus status)
    {
        var result = new CheckResult("check", "entity", status, "detail", true);

        result.Status.Should().Be(status);
    }

    /// <summary>
    /// The shape of the original defect: a validator emitting hardcoded passes now yields
    /// no passes at all, so the domain cannot be classified ready.
    /// </summary>
    [Fact]
    public void A_Validator_Of_Hardcoded_Passes_Produces_No_Passes()
    {
        var checks = Enumerable.Range(0, 14)
            .Select(i => new CheckResult($"check_{i}", "Ledger/treasury",
                CheckStatus.Passed, "asserted without evidence", IsGenesisBlocker: true))
            .ToList();

        checks.Should().NotContain(c => c.Status == CheckStatus.Passed);

        var (classification, score) = Application.Validators.ReadinessClassifier.Classify(checks);
        classification.Should().Be(ReadinessClassification.NotReady);
        score.Should().Be(0);
    }
}
