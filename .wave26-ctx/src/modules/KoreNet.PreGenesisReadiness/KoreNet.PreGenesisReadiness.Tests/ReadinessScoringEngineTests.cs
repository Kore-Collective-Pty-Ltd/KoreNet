using FluentAssertions;
using KoreNet.PreGenesisReadiness.Application.Services;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.PreGenesisReadiness.Tests;

/// <summary>
/// Guards the defect where live runs reported <c>ReadyForGenesis</c> with a non-zero blocker
/// count: overall classification consulted a hardcoded critical-domain list that omitted
/// GoLiveControl, the only domain then capable of failing.
/// </summary>
public sealed class ReadinessScoringEngineTests
{
    private static ReadinessScoringEngine Engine() => new(NullLogger<ReadinessScoringEngine>.Instance);

    private static CheckResult Passing(string name) =>
        new(name, "entity", CheckStatus.Passed, "observed", true, "{\"observed\":true}");

    private static CheckResult FailingBlocker(string name) =>
        new(name, "entity", CheckStatus.Failed, "not satisfied", true, "{\"observed\":false}");

    private static DomainValidationResult Domain(
        ReadinessDomain domain, ReadinessClassification classification, params CheckResult[] checks) =>
        new(domain, classification, checks, 0);

    [Fact]
    public void Failing_Blocker_In_A_Non_Critical_Domain_Blocks_Genesis()
    {
        // GoLiveControl is deliberately absent from the engine's CriticalDomains list.
        var results = new[]
        {
            Domain(ReadinessDomain.LedgerIntegrity, ReadinessClassification.ReadyForGenesis, Passing("ok")),
            Domain(ReadinessDomain.GoLiveControl, ReadinessClassification.NotReady, FailingBlocker("sentinel_armed")),
        };

        var (classification, _) = Engine().CalculateOverallScore(results);

        classification.Should().Be(ReadinessClassification.NotReady);
    }

    [Fact]
    public void Unevaluated_Blocker_Blocks_Genesis()
    {
        var skipped = new CheckResult("unimplemented", "entity", CheckStatus.Skipped, "not evaluated", true, "{}");
        var results = new[]
        {
            Domain(ReadinessDomain.GoLiveControl, ReadinessClassification.ReadyWithControlledExceptions, skipped),
        };

        Engine().CalculateOverallScore(results).Classification
            .Should().Be(ReadinessClassification.NotReady);
    }

    [Fact]
    public void All_Blockers_Satisfied_Allows_Genesis()
    {
        var results = new[]
        {
            Domain(ReadinessDomain.LedgerIntegrity, ReadinessClassification.ReadyForGenesis, Passing("a")),
            Domain(ReadinessDomain.GoLiveControl, ReadinessClassification.ReadyForGenesis, Passing("b")),
        };

        Engine().CalculateOverallScore(results).Classification
            .Should().Be(ReadinessClassification.ReadyForGenesis);
    }

    /// <summary>
    /// The exact live shape on 2026-09-20: 930 checks, 925 passing, 5 failing genesis blockers,
    /// previously reported as ReadyForGenesis at 99.46.
    /// </summary>
    [Fact]
    public void The_Live_Shape_Is_Not_Ready()
    {
        var passing = Enumerable.Range(0, 925).Select(i => Passing($"check_{i}")).ToArray();
        var failing = Enumerable.Range(0, 5).Select(i => FailingBlocker($"blocker_{i}")).ToArray();

        var results = new[]
        {
            Domain(ReadinessDomain.LedgerIntegrity, ReadinessClassification.ReadyForGenesis, passing),
            Domain(ReadinessDomain.GoLiveControl, ReadinessClassification.NotReady, failing),
        };

        var (classification, score) = Engine().CalculateOverallScore(results);

        classification.Should().Be(ReadinessClassification.NotReady);
        score.Should().BeApproximately(99.46m, 0.01m, "the score is unchanged; the verdict is not");
    }

    [Fact]
    public void Skipped_Checks_Do_Not_Inflate_The_Score()
    {
        var evaluated = new[] { Passing("a"), FailingBlocker("b") };
        var skipped = Enumerable.Range(0, 98)
            .Select(i => new CheckResult($"s{i}", "e", CheckStatus.Skipped, "not evaluated", false, "{}"))
            .ToArray();

        var results = new[]
        {
            Domain(ReadinessDomain.LedgerIntegrity, ReadinessClassification.NotReady, [.. evaluated, .. skipped]),
        };

        // 1 pass of 2 evaluated, not 1 of 100.
        Engine().CalculateOverallScore(results).Score.Should().Be(50m);
    }
}
