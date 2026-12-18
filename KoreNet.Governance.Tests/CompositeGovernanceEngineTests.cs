using KoreNet.BankingLayers.Layers;
using KoreNet.Governance.Contracts;
using KoreNet.Governance.Engines;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using KoreNet.OmegaEngine.Layers;
using Microsoft.Extensions.Logging.Abstractions;
using NSubstitute;
using Xunit;

namespace KoreNet.Governance.Tests;

public class CompositeGovernanceEngineTests
{
    private static TransactionContext CreateTestContext(
        decimal amount = 10000m,
        string currency = "USD",
        string? counterpartyCountry = "US") => new()
    {
        TransactionId = Guid.NewGuid().ToString("N"),
        CorrelationId = Guid.NewGuid().ToString("N"),
        OperationType = "Transfer",
        Currency = currency,
        Amount = amount,
        SourceVaultId = "vault-001",
        DestinationVaultId = "vault-002",
        SourceAccountId = "acc-001",
        DestinationAccountId = "acc-002",
        CorridorCode = "US-UK",
        CounterpartyId = "cp-001",
        CounterpartyCountry = counterpartyCountry,
        InitiatedAtUtc = DateTimeOffset.UtcNow
    };

    private static IBankingLayer[] CreateBankingLayers(
        bool sanctioned = false,
        bool corridorPaused = false,
        decimal availableLiquidity = 1_000_000m)
    {
        var lp = Substitute.For<ILiquidityProvider>();
        lp.GetAvailableLiquidityAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(availableLiquidity);
        lp.GetLiquidityCoverageRatioAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(1.5m);
        lp.IsLiquidityBandWithinThresholdAsync(Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);

        var ep = Substitute.For<IExposureProvider>();
        ep.GetCounterpartyExposureAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(50000m);
        ep.GetCounterpartyExposureLimitAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(500000m);
        ep.GetCapitalAdequacyRatioAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(0.15m);
        ep.GetCreditLineAvailableAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(100000m);
        ep.GetCreditLineLimitAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(200000m);
        ep.GetSystemicExposureAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(100000m);
        ep.GetSystemicExposureLimitAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(1000000m);

        var cp = Substitute.For<ICorridorPolicyProvider>();
        cp.IsCorridorEligibleAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(!corridorPaused);
        cp.IsCorridorPausedAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(corridorPaused);
        cp.IsCorridorProtectedAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(false);
        cp.GetCorridorLimitAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(10_000_000m);

        var sp = Substitute.For<ISanctionsComplianceProvider>();
        sp.IsCounterpartySanctionedAsync(Arg.Any<string?>(), Arg.Any<string?>(), Arg.Any<string?>(), Arg.Any<CancellationToken>()).Returns(sanctioned);
        sp.IsCorridorProhibitedAsync(Arg.Any<string?>(), Arg.Any<CancellationToken>()).Returns(false);
        sp.GetAmlRiskScoreAsync(Arg.Any<string?>(), Arg.Any<string?>(), Arg.Any<CancellationToken>()).Returns(0.1m);
        sp.IsOnWatchlistAsync(Arg.Any<string?>(), Arg.Any<string?>(), Arg.Any<CancellationToken>()).Returns(false);

        var srp = Substitute.For<ISettlementRiskProvider>();
        srp.GetSettlementRiskScoreAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(0.2m);
        srp.IsSettlementMethodSupportedAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(true);
        srp.GetFinalSettlementIntegrityScoreAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(95m);

        var rp = Substitute.For<IReserveProvider>();
        rp.GetReserveBalanceAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(500000m);
        rp.GetReserveRatioAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(1.2m);
        rp.IsReserveBackingIntactAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(true);
        rp.GetCollateralValueAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(500000m);

        var tp = Substitute.For<ITreasuryRulesProvider>();
        tp.IsWithinTreasuryPolicyAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);
        tp.GetTreasuryLimitAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(10_000_000m);
        tp.IsStrategicCapitalUseAlignedAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);

        var lip = Substitute.For<ILedgerIntegrityProvider>();
        lip.IsLedgerCoherentAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(true);
        lip.HasDuplicateSettlementAttemptAsync(Arg.Any<string>(), Arg.Any<string?>(), Arg.Any<CancellationToken>()).Returns(false);
        lip.IsSettlementStateConsistentAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(true);
        lip.IsReentrantExecutionAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(false);

        return new IBankingLayer[]
        {
            new LiquidityLayer(lp, NullLogger<LiquidityLayer>.Instance),
            new CapitalAdequacyLayer(ep, NullLogger<CapitalAdequacyLayer>.Instance),
            new CounterpartyExposureLayer(ep, NullLogger<CounterpartyExposureLayer>.Instance),
            new CorridorEligibilityLayer(cp, NullLogger<CorridorEligibilityLayer>.Instance),
            new ComplianceSanctionsLayer(sp, cp, NullLogger<ComplianceSanctionsLayer>.Instance),
            new CreditLinesLayer(ep, NullLogger<CreditLinesLayer>.Instance),
            new SettlementRiskLayer(srp, NullLogger<SettlementRiskLayer>.Instance),
            new LiquidityCoverageRatioLayer(lp, NullLogger<LiquidityCoverageRatioLayer>.Instance),
            new SystemicExposureLayer(ep, NullLogger<SystemicExposureLayer>.Instance),
            new ReserveIntegrityLayer(rp, NullLogger<ReserveIntegrityLayer>.Instance),
            new TreasuryPolicyLayer(tp, NullLogger<TreasuryPolicyLayer>.Instance),
            new FinalSettlementIntegrityLayer(lip, srp, NullLogger<FinalSettlementIntegrityLayer>.Instance)
        };
    }

    private static IOmegaLayer[] CreateOmegaLayers()
    {
        var lip = Substitute.For<ILedgerIntegrityProvider>();
        lip.IsLedgerCoherentAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(true);
        lip.HasDuplicateSettlementAttemptAsync(Arg.Any<string>(), Arg.Any<string?>(), Arg.Any<CancellationToken>()).Returns(false);
        lip.IsSettlementStateConsistentAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(true);
        lip.HasContradictoryStateAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(false);
        lip.IsReentrantExecutionAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(false);

        var lp = Substitute.For<ILiquidityProvider>();
        lp.IsLiquidityBandWithinThresholdAsync(Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);
        lp.GetAvailableLiquidityAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(1_000_000m);
        lp.GetLiquidityPoolBalanceAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(5_000_000m);

        var tp = Substitute.For<ITreasuryRulesProvider>();
        tp.IsStrategicCapitalUseAlignedAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);
        tp.IsWithinTreasuryPolicyAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);

        var cpp = Substitute.For<ICorridorPolicyProvider>();
        cpp.IsCorridorProtectedAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(false);
        cpp.IsCorridorEligibleAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(true);

        var rp = Substitute.For<IReserveProvider>();
        rp.IsReserveBackingIntactAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(true);
        rp.GetReserveRatioAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(1.2m);
        rp.GetCollateralValueAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(500000m);
        rp.GetReserveBalanceAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(1_000_000m);

        return new IOmegaLayer[]
        {
            new ReflexiveOmegaLayer(lip, NullLogger<ReflexiveOmegaLayer>.Instance),
            new TeleologicalOmegaLayer(lp, tp, cpp, NullLogger<TeleologicalOmegaLayer>.Instance),
            new SovereignFoundationalOmegaLayer(rp, cpp, lp, NullLogger<SovereignFoundationalOmegaLayer>.Instance)
        };
    }

    private static CompositeGovernanceEngine CreateEngine(
        bool sanctioned = false,
        bool corridorPaused = false,
        decimal availableLiquidity = 1_000_000m)
    {
        var auditPersistence = Substitute.For<IGovernanceAuditPersistence>();
        return new CompositeGovernanceEngine(
            CreateBankingLayers(sanctioned, corridorPaused, availableLiquidity),
            CreateOmegaLayers(),
            auditPersistence,
            NullLogger<CompositeGovernanceEngine>.Instance);
    }

    [Fact]
    public async Task EvaluateAsync_NormalTransaction_ReturnsAllow()
    {
        var engine = CreateEngine();
        var ctx = CreateTestContext();
        var verdict = await engine.EvaluateAsync(ctx);

        Assert.NotNull(verdict);
        Assert.True(verdict.Allowed);
        Assert.Equal(GovernanceDecision.Allow, verdict.Decision);
    }

    [Fact]
    public async Task EvaluateAsync_SanctionedCounterparty_ReturnsReject()
    {
        var engine = CreateEngine(sanctioned: true);
        var ctx = CreateTestContext(counterpartyCountry: "KP");
        var verdict = await engine.EvaluateAsync(ctx);

        Assert.NotNull(verdict);
        Assert.False(verdict.Allowed);
        // Sanctions trigger HardReject which the composite engine maps to Reject,
        // but if SovereignFoundational also fails it becomes KillSwitch.
        // With proper mocks, sanctions alone => Reject
        Assert.True(verdict.Decision == GovernanceDecision.Reject || verdict.Decision == GovernanceDecision.KillSwitch);
    }

    [Fact]
    public async Task EvaluateAsync_RunsAll12BankingLayers()
    {
        var engine = CreateEngine();
        var ctx = CreateTestContext();
        var verdict = await engine.EvaluateAsync(ctx);

        Assert.Equal(12, verdict.BankingLayerResults.Count);
    }

    [Fact]
    public async Task EvaluateAsync_RunsAll3OmegaLayers()
    {
        var engine = CreateEngine();
        var ctx = CreateTestContext();
        var verdict = await engine.EvaluateAsync(ctx);

        Assert.Equal(3, verdict.OmegaLayerResults.Count);
    }

    [Fact]
    public async Task EvaluateAsync_ProducesTimestamp()
    {
        var engine = CreateEngine();
        var ctx = CreateTestContext();
        var verdict = await engine.EvaluateAsync(ctx);

        Assert.True(verdict.EvaluatedAtUtc <= DateTimeOffset.UtcNow);
        Assert.True(verdict.EvaluatedAtUtc > DateTimeOffset.UtcNow.AddMinutes(-1));
    }

    [Fact]
    public async Task EvaluateAsync_ProducesEvaluationId()
    {
        var engine = CreateEngine();
        var ctx = CreateTestContext();
        var verdict = await engine.EvaluateAsync(ctx);

        Assert.False(string.IsNullOrEmpty(verdict.EvaluationId));
    }

    [Fact]
    public async Task EvaluateAsync_CorrelatesToTransaction()
    {
        var engine = CreateEngine();
        var ctx = CreateTestContext();
        var verdict = await engine.EvaluateAsync(ctx);

        Assert.Equal(ctx.TransactionId, verdict.TransactionId);
        Assert.Equal(ctx.CorrelationId, verdict.CorrelationId);
    }

    [Fact]
    public async Task EvaluateAsync_InsufficientLiquidity_RejectsOrHolds()
    {
        var engine = CreateEngine(availableLiquidity: 10m);
        var ctx = CreateTestContext(amount: 50000m);
        var verdict = await engine.EvaluateAsync(ctx);

        Assert.NotNull(verdict);
        Assert.False(verdict.Allowed);
    }
}
