using FluentAssertions;
using KoreNet.Ledger.Core.Services;
using Xunit;

namespace KoreNet.Ledger.Core.Tests;

public sealed class EvidenceCompletenessEvaluatorTests
{
    private static readonly DateTime Start = new(2026, 7, 10, 0, 0, 0, DateTimeKind.Utc);
    private static readonly DateTime End = Start.AddDays(1);
    private static readonly string HashA = new('a', 64);
    private static readonly string HashB = new('b', 64);
    private static readonly string HashC = new('c', 64);

    [Fact]
    public void Evaluate_ReportsExactCoverageAndMissingEvidence()
    {
        var evaluator = new EvidenceCompletenessEvaluator();
        var observations = new[]
        {
            Observation("TX-1", "ledger", HashA),
            Observation("TX-1", "rail", HashB),
            Observation("TX-2", "ledger", HashC)
        };

        var contextual = observations.Select(item => item with
        {
            CorrelationId = "CORR-1",
            CausationId = "CAUSE-1"
        }).ToArray();
        var proof = evaluator.Evaluate(
            ["TX-1", "TX-2"],
            contextual, ["ledger", "rail"], Start, End, 99.9m,
            "CORR-1", "CAUSE-1", End);

        proof.TotalTransactions.Should().Be(2);
        proof.CompleteTransactions.Should().Be(1);
        proof.CompletenessPercentage.Should().Be(50m);
        proof.Passed.Should().BeFalse();
        proof.Findings.Should().ContainSingle();
        proof.Findings[0].TransactionId.Should().Be("TX-2");
        proof.Findings[0].MissingEvidenceTypes.Should().Equal("rail");
        proof.BundleHash.Should().HaveLength(64);
    }

    [Fact]
    public void Evaluate_IsDeterministicRegardlessOfInputOrder()
    {
        var evaluator = new EvidenceCompletenessEvaluator();
        var observations = new[]
        {
            Observation("TX-2", "rail", HashC),
            Observation("TX-1", "ledger", HashA),
            Observation("TX-1", "rail", HashB),
            Observation("TX-2", "ledger", HashB)
        };

        var contextual = observations.Select(item => item with { CorrelationId = "C", CausationId = "A" }).ToArray();
        var first = evaluator.Evaluate(["TX-1", "TX-2"], contextual, ["rail", "ledger"], Start, End, 100m, "C", "A", End);
        var second = evaluator.Evaluate(["TX-2", "TX-1"], contextual.Reverse().ToArray(), ["ledger", "rail"], Start, End, 100m, "C", "A", End);

        first.BundleHash.Should().Be(second.BundleHash);
        first.Passed.Should().BeTrue();
    }

    [Fact]
    public void Evaluate_RejectsConflictingEvidenceHashes()
    {
        var evaluator = new EvidenceCompletenessEvaluator();
        var observations = new[]
        {
            Observation("TX-1", "ledger", HashA),
            Observation("TX-1", "ledger", HashB)
        };

        var action = () => evaluator.Evaluate(
            ["TX-1"],
            observations.Select(item => item with { CorrelationId = "C", CausationId = "A" }).ToArray(),
            ["ledger"], Start, End, 100m, "C", "A", End);

        action.Should().Throw<InvalidOperationException>().WithMessage("Conflicting evidence hashes*");
    }

    [Fact]
    public void Evaluate_FailsClosedWhenPeriodHasNoTransactions()
    {
        var evaluator = new EvidenceCompletenessEvaluator();

        var proof = evaluator.Evaluate([], [], ["ledger"], Start, End, 0m, "C", "A", End);

        proof.TotalTransactions.Should().Be(0);
        proof.CompletenessPercentage.Should().Be(0m);
        proof.Passed.Should().BeFalse();
    }

    [Fact]
    public void Evaluate_CountsAuthoritativeTransactionWithNoEvidenceAsIncomplete()
    {
        var evaluator = new EvidenceCompletenessEvaluator();

        var proof = evaluator.Evaluate(
            ["TX-1", "TX-2"], [Observation("TX-1", "ledger", HashA) with { CorrelationId = "C", CausationId = "A" }],
            ["ledger"], Start, End, 100m, "C", "A", End);

        proof.TotalTransactions.Should().Be(2);
        proof.CompleteTransactions.Should().Be(1);
        proof.Findings.Should().ContainSingle(item => item.TransactionId == "TX-2");
    }

    [Fact]
    public void Evaluate_RejectsObservationFromDifferentEvidenceContext()
    {
        var evaluator = new EvidenceCompletenessEvaluator();

        var action = () => evaluator.Evaluate(
            ["TX-1"], [Observation("TX-1", "ledger", HashA)], ["ledger"],
            Start, End, 100m, "EXPECTED", "EXPECTED-CAUSE", End);

        action.Should().Throw<InvalidOperationException>().WithMessage("Evidence observation context mismatch*");
    }

    [Fact]
    public void Evaluate_BundleHashIncludesObservationTimestampAndContext()
    {
        var evaluator = new EvidenceCompletenessEvaluator();
        var observation = Observation("TX-1", "ledger", HashA) with { CorrelationId = "C", CausationId = "A" };
        var first = evaluator.Evaluate(["TX-1"], [observation], ["ledger"], Start, End, 100m, "C", "A", End);
        var second = evaluator.Evaluate(["TX-1"], [observation with { TimestampUtc = observation.TimestampUtc.AddMinutes(1) }],
            ["ledger"], Start, End, 100m, "C", "A", End);

        first.BundleHash.Should().NotBe(second.BundleHash);
    }

    private static EvidenceObservation Observation(string transactionId, string evidenceType, string hash) => new()
    {
        TransactionId = transactionId,
        EvidenceType = evidenceType,
        EvidenceHash = hash,
        CorrelationId = $"CORR-{transactionId}",
        CausationId = $"CAUSE-{transactionId}",
        TimestampUtc = Start.AddHours(1)
    };
}