using KoreNet.Sovereign.Core.Services;
using Xunit;

namespace KoreNet.Sovereign.Core.Tests;

public sealed class ProofOfReservesEvaluatorTests
{
    private static readonly DateTime Cutoff = new(2026, 7, 11, 12, 0, 0, DateTimeKind.Utc);
    private readonly ProofOfReservesEvaluator _evaluator = new();

    [Fact]
    public void Evaluate_UsesOnlyEligibleUnencumberedFreshReserves()
    {
        var request = Request() with
        {
            Reserves = [Reserve("R1", 120m), Reserve("R2", 50m) with { Encumbered = true }],
            Liabilities = [Liability("L1", 100m)]
        };

        var result = _evaluator.Evaluate(request);

        Assert.True(result.Passed);
        Assert.Equal(120m, result.EligibleUnencumberedReserves);
        Assert.Equal(1.2m, result.CoverageRatio);
        Assert.Equal("UNSIGNED_SHADOW_EVALUATION", result.AttestationStatus);
        Assert.Contains(result.Findings, item => item.Code == "ENCUMBERED_RESERVE");
    }

    [Fact]
    public void Evaluate_StaleEvidenceFailsClosed()
    {
        var result = _evaluator.Evaluate(Request() with
        {
            Reserves = [Reserve("R1", 120m) with { AsOfUtc = Cutoff.AddDays(-2) }],
            Liabilities = [Liability("L1", 100m)]
        });

        Assert.False(result.Passed);
        Assert.Contains(result.Findings, item => item.Code == "STALE_RESERVE_EVIDENCE");
    }

    [Fact]
    public void Evaluate_StaleLiabilityRemainsInConservativeDenominator()
    {
        var result = _evaluator.Evaluate(Request() with
        {
            Reserves = [Reserve("R1", 120m)],
            Liabilities = [Liability("L1", 100m) with { AsOfUtc = Cutoff.AddDays(-2) }]
        });

        Assert.False(result.Passed);
        Assert.Equal(100m, result.TotalLiabilities);
        Assert.Equal(1.2m, result.CoverageRatio);
        Assert.Contains(result.Findings, item => item.Code == "STALE_LIABILITY_EVIDENCE");
    }

    [Fact]
    public void Evaluate_IsDeterministicRegardlessOfEvidenceOrder()
    {
        var first = _evaluator.Evaluate(Request() with
        {
            Reserves = [Reserve("R1", 60m), Reserve("R2", 60m)], Liabilities = [Liability("L1", 100m)]
        });
        var second = _evaluator.Evaluate(Request() with
        {
            Reserves = [Reserve("R2", 60m), Reserve("R1", 60m)], Liabilities = [Liability("L1", 100m)]
        });

        Assert.Equal(first.MerkleRoot, second.MerkleRoot);
        Assert.Equal(first.EvaluationSha256, second.EvaluationSha256);
    }

    [Fact]
    public void Evaluate_RejectsDuplicateEvidenceIdsAndCurrencyMismatch()
    {
        Assert.Throws<ArgumentException>(() => _evaluator.Evaluate(Request() with
        {
            Reserves = [Reserve("X", 1m)], Liabilities = [Liability("X", 1m)]
        }));
        Assert.Throws<ArgumentException>(() => _evaluator.Evaluate(Request() with
        {
            Reserves = [Reserve("R1", 1m) with { Currency = "USD" }], Liabilities = [Liability("L1", 1m)]
        }));
    }

    [Fact]
    public void Evaluate_ProofChangesWhenDecisionPolicyChanges()
    {
        var request = Request() with
        {
            Reserves = [Reserve("R1", 120m)], Liabilities = [Liability("L1", 100m)]
        };

        var first = _evaluator.Evaluate(request);
        var second = _evaluator.Evaluate(request with { RequiredCoverageRatio = 1.1m });

        Assert.NotEqual(first.EvaluationSha256, second.EvaluationSha256);
    }

    [Fact]
    public void Evaluate_UnverifiedEvidenceCannotPass()
    {
        var result = _evaluator.Evaluate(Request() with
        {
            EvidenceAuthenticityVerified = false,
            Reserves = [Reserve("R1", 120m)], Liabilities = [Liability("L1", 100m)]
        });

        Assert.False(result.Passed);
        Assert.Contains(result.Findings, item => item.Code == "EVIDENCE_AUTHENTICITY_UNVERIFIED");
    }

    private static ProofOfReservesEvaluationRequest Request() => new()
    {
        CorrelationId = "5cfdb02c-2fec-4e72-ae30-adacfc805450", CausationId = "custodian-snapshot-001",
        ReserveKoreId = "KID-RESERVE-001", CutoffUtc = Cutoff, MaximumEvidenceAge = TimeSpan.FromHours(24),
        RequiredCoverageRatio = 1m, ValuationCurrency = "EUR", EvidenceAuthenticityVerified = true,
        Reserves = [], Liabilities = []
    };
    private static ReserveEvidenceLine Reserve(string id, decimal value) => new()
    {
        EvidenceId = id, AssetCode = "EUR", Value = value, Currency = "EUR", AsOfUtc = Cutoff.AddHours(-1),
        Eligible = true, Encumbered = false, SourceSha256 = new string('a', 64)
    };
    private static LiabilityEvidenceLine Liability(string id, decimal value) => new()
    {
        EvidenceId = id, LiabilityClass = "customer", Value = value, Currency = "EUR",
        AsOfUtc = Cutoff.AddHours(-1), SourceSha256 = new string('b', 64)
    };
}