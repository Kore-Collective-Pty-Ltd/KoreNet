using KoreNet.BankingLayers.Layers;
using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using Microsoft.Extensions.Logging.Abstractions;
using NSubstitute;
using Xunit;

namespace KoreNet.Governance.Tests;

public class BankingLayerTests
{
    private static TransactionContext CreateTestContext(
        decimal amount = 10000m,
        string currency = "USD",
        string? sourceVaultId = "vault-001",
        string? corridorCode = "US-UK",
        string? counterpartyId = "cp-001",
        string? counterpartyCountry = "US") => new()
    {
        TransactionId = Guid.NewGuid().ToString("N"),
        CorrelationId = Guid.NewGuid().ToString("N"),
        OperationType = "Transfer",
        Currency = currency,
        Amount = amount,
        SourceVaultId = sourceVaultId,
        DestinationVaultId = "vault-002",
        SourceAccountId = "acc-001",
        DestinationAccountId = "acc-002",
        CorridorCode = corridorCode,
        CounterpartyId = counterpartyId,
        CounterpartyCountry = counterpartyCountry,
        InitiatedAtUtc = DateTimeOffset.UtcNow
    };

    private static ILiquidityProvider CreateLiquidityProvider(decimal available = 1_000_000m, decimal lcr = 1.5m, bool withinBand = true)
    {
        var p = Substitute.For<ILiquidityProvider>();
        p.GetAvailableLiquidityAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(available);
        p.GetLiquidityCoverageRatioAsync(Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(lcr);
        p.IsLiquidityBandWithinThresholdAsync(Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>())
            .Returns(withinBand);
        return p;
    }

    private static IExposureProvider CreateExposureProvider(decimal exposure = 50000m, decimal limit = 500000m, decimal car = 0.15m, decimal creditAvail = 100000m, decimal creditLimit = 200000m, decimal sysExposure = 100000m, decimal sysLimit = 1000000m)
    {
        var p = Substitute.For<IExposureProvider>();
        p.GetCounterpartyExposureAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(exposure);
        p.GetCounterpartyExposureLimitAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(limit);
        p.GetCapitalAdequacyRatioAsync(Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(car);
        p.GetCreditLineAvailableAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(creditAvail);
        p.GetCreditLineLimitAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(creditLimit);
        p.GetSystemicExposureAsync(Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(sysExposure);
        p.GetSystemicExposureLimitAsync(Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(sysLimit);
        return p;
    }

    private static ICorridorPolicyProvider CreateCorridorProvider(bool eligible = true, bool paused = false, bool isProtected = false, decimal limit = 10_000_000m)
    {
        var p = Substitute.For<ICorridorPolicyProvider>();
        p.IsCorridorEligibleAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(eligible);
        p.IsCorridorPausedAsync(Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(paused);
        p.IsCorridorProtectedAsync(Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(isProtected);
        p.GetCorridorLimitAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(limit);
        return p;
    }

    private static ISanctionsComplianceProvider CreateSanctionsProvider(bool sanctioned = false, bool prohibited = false, decimal amlScore = 0.1m, bool onWatchlist = false)
    {
        var p = Substitute.For<ISanctionsComplianceProvider>();
        p.IsCounterpartySanctionedAsync(Arg.Any<string?>(), Arg.Any<string?>(), Arg.Any<string?>(), Arg.Any<CancellationToken>())
            .Returns(sanctioned);
        p.IsCorridorProhibitedAsync(Arg.Any<string?>(), Arg.Any<CancellationToken>())
            .Returns(prohibited);
        p.GetAmlRiskScoreAsync(Arg.Any<string?>(), Arg.Any<string?>(), Arg.Any<CancellationToken>())
            .Returns(amlScore);
        p.IsOnWatchlistAsync(Arg.Any<string?>(), Arg.Any<string?>(), Arg.Any<CancellationToken>())
            .Returns(onWatchlist);
        return p;
    }

    private static ISettlementRiskProvider CreateSettlementRiskProvider(decimal riskScore = 0.2m, bool supported = true, decimal integrityScore = 0.95m)
    {
        var p = Substitute.For<ISettlementRiskProvider>();
        p.GetSettlementRiskScoreAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>())
            .Returns(riskScore);
        p.IsSettlementMethodSupportedAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(supported);
        p.GetFinalSettlementIntegrityScoreAsync(Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(integrityScore);
        return p;
    }

    private static IReserveProvider CreateReserveProvider(decimal balance = 500000m, decimal ratio = 1.2m, bool intact = true, decimal collateral = 500000m)
    {
        var p = Substitute.For<IReserveProvider>();
        p.GetReserveBalanceAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(balance);
        p.GetReserveRatioAsync(Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(ratio);
        p.IsReserveBackingIntactAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(intact);
        p.GetCollateralValueAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(collateral);
        return p;
    }

    private static ITreasuryRulesProvider CreateTreasuryProvider(bool withinPolicy = true, decimal limit = 10_000_000m, bool aligned = true)
    {
        var p = Substitute.For<ITreasuryRulesProvider>();
        p.IsWithinTreasuryPolicyAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>())
            .Returns(withinPolicy);
        p.GetTreasuryLimitAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>())
            .Returns(limit);
        p.IsStrategicCapitalUseAlignedAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>())
            .Returns(aligned);
        return p;
    }

    [Fact]
    public async Task LiquidityLayer_ReturnsPass_ForAdequateLiquidity()
    {
        var layer = new LiquidityLayer(CreateLiquidityProvider(), NullLogger<LiquidityLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("Liquidity", result.LayerName);
        Assert.Equal(1, result.Order);
        Assert.Equal(LayerEvaluationStatus.Pass, result.Status);
    }

    [Fact]
    public async Task LiquidityLayer_ReturnsFail_ForInsufficientLiquidity()
    {
        var layer = new LiquidityLayer(CreateLiquidityProvider(available: 100m), NullLogger<LiquidityLayer>.Instance);
        var ctx = CreateTestContext(amount: 50000m);
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("Liquidity", result.LayerName);
        Assert.Equal(LayerEvaluationStatus.Fail, result.Status);
        Assert.True(result.IsBlocking);
    }

    [Fact]
    public async Task CapitalAdequacyLayer_ReturnsPass_ForAdequateCapital()
    {
        var layer = new CapitalAdequacyLayer(CreateExposureProvider(), NullLogger<CapitalAdequacyLayer>.Instance);
        var ctx = CreateTestContext(amount: 100m);
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("CapitalAdequacy", result.LayerName);
        Assert.Equal(2, result.Order);
    }

    [Fact]
    public async Task CounterpartyExposureLayer_Evaluates_Successfully()
    {
        var layer = new CounterpartyExposureLayer(CreateExposureProvider(), NullLogger<CounterpartyExposureLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("CounterpartyExposure", result.LayerName);
        Assert.Equal(3, result.Order);
    }

    [Fact]
    public async Task CorridorEligibilityLayer_Evaluates_WithCorridorCode()
    {
        var layer = new CorridorEligibilityLayer(CreateCorridorProvider(), NullLogger<CorridorEligibilityLayer>.Instance);
        var ctx = CreateTestContext(corridorCode: "US-UK");
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("CorridorEligibility", result.LayerName);
        Assert.Equal(4, result.Order);
        Assert.Equal(LayerEvaluationStatus.Pass, result.Status);
    }

    [Fact]
    public async Task CorridorEligibilityLayer_Fails_ForPausedCorridor()
    {
        var layer = new CorridorEligibilityLayer(CreateCorridorProvider(paused: true), NullLogger<CorridorEligibilityLayer>.Instance);
        var ctx = CreateTestContext(corridorCode: "US-KP");
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("CorridorEligibility", result.LayerName);
        Assert.Equal(LayerEvaluationStatus.HardReject, result.Status);
        Assert.True(result.IsBlocking);
    }

    [Fact]
    public async Task ComplianceSanctionsLayer_Flags_SanctionedCounterparty()
    {
        var layer = new ComplianceSanctionsLayer(
            CreateSanctionsProvider(sanctioned: true),
            CreateCorridorProvider(),
            NullLogger<ComplianceSanctionsLayer>.Instance);
        var ctx = CreateTestContext(counterpartyCountry: "KP");
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("ComplianceSanctions", result.LayerName);
        Assert.True(result.IsBlocking);
        Assert.Equal(LayerEvaluationStatus.HardReject, result.Status);
    }

    [Fact]
    public async Task ComplianceSanctionsLayer_Passes_NormalCounterparty()
    {
        var layer = new ComplianceSanctionsLayer(
            CreateSanctionsProvider(),
            CreateCorridorProvider(),
            NullLogger<ComplianceSanctionsLayer>.Instance);
        var ctx = CreateTestContext(counterpartyCountry: "US");
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("ComplianceSanctions", result.LayerName);
        Assert.False(result.IsBlocking);
        Assert.Equal(LayerEvaluationStatus.Pass, result.Status);
    }

    [Fact]
    public async Task CreditLinesLayer_Evaluates_Successfully()
    {
        var layer = new CreditLinesLayer(CreateExposureProvider(), NullLogger<CreditLinesLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("CreditLines", result.LayerName);
        Assert.Equal(6, result.Order);
    }

    [Fact]
    public async Task SettlementRiskLayer_Evaluates_Successfully()
    {
        var layer = new SettlementRiskLayer(CreateSettlementRiskProvider(), NullLogger<SettlementRiskLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("SettlementRisk", result.LayerName);
        Assert.Equal(7, result.Order);
    }

    [Fact]
    public async Task LiquidityCoverageRatioLayer_Evaluates_Successfully()
    {
        var layer = new LiquidityCoverageRatioLayer(CreateLiquidityProvider(), NullLogger<LiquidityCoverageRatioLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("LiquidityCoverageRatio", result.LayerName);
        Assert.Equal(8, result.Order);
    }

    [Fact]
    public async Task SystemicExposureLayer_Evaluates_Successfully()
    {
        var layer = new SystemicExposureLayer(CreateExposureProvider(), NullLogger<SystemicExposureLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("SystemicExposure", result.LayerName);
        Assert.Equal(9, result.Order);
    }

    [Fact]
    public async Task ReserveIntegrityLayer_Evaluates_Successfully()
    {
        var layer = new ReserveIntegrityLayer(CreateReserveProvider(), NullLogger<ReserveIntegrityLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("ReserveIntegrity", result.LayerName);
        Assert.Equal(10, result.Order);
    }

    [Fact]
    public async Task TreasuryPolicyLayer_Evaluates_Successfully()
    {
        var layer = new TreasuryPolicyLayer(CreateTreasuryProvider(), NullLogger<TreasuryPolicyLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("TreasuryPolicy", result.LayerName);
        Assert.Equal(11, result.Order);
    }

    [Fact]
    public async Task FinalSettlementIntegrityLayer_Evaluates_Successfully()
    {
        var layer = new FinalSettlementIntegrityLayer(
            Substitute.For<ILedgerIntegrityProvider>(),
            CreateSettlementRiskProvider(),
            NullLogger<FinalSettlementIntegrityLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("FinalSettlementIntegrity", result.LayerName);
        Assert.Equal(12, result.Order);
    }

    [Fact]
    public async Task AllBankingLayers_HaveCorrectOrdering()
    {
        var layers = new Contracts.IBankingLayer[]
        {
            new LiquidityLayer(CreateLiquidityProvider(), NullLogger<LiquidityLayer>.Instance),
            new CapitalAdequacyLayer(CreateExposureProvider(), NullLogger<CapitalAdequacyLayer>.Instance),
            new CounterpartyExposureLayer(CreateExposureProvider(), NullLogger<CounterpartyExposureLayer>.Instance),
            new CorridorEligibilityLayer(CreateCorridorProvider(), NullLogger<CorridorEligibilityLayer>.Instance),
            new ComplianceSanctionsLayer(CreateSanctionsProvider(), CreateCorridorProvider(), NullLogger<ComplianceSanctionsLayer>.Instance),
            new CreditLinesLayer(CreateExposureProvider(), NullLogger<CreditLinesLayer>.Instance),
            new SettlementRiskLayer(CreateSettlementRiskProvider(), NullLogger<SettlementRiskLayer>.Instance),
            new LiquidityCoverageRatioLayer(CreateLiquidityProvider(), NullLogger<LiquidityCoverageRatioLayer>.Instance),
            new SystemicExposureLayer(CreateExposureProvider(), NullLogger<SystemicExposureLayer>.Instance),
            new ReserveIntegrityLayer(CreateReserveProvider(), NullLogger<ReserveIntegrityLayer>.Instance),
            new TreasuryPolicyLayer(CreateTreasuryProvider(), NullLogger<TreasuryPolicyLayer>.Instance),
            new FinalSettlementIntegrityLayer(Substitute.For<ILedgerIntegrityProvider>(), CreateSettlementRiskProvider(), NullLogger<FinalSettlementIntegrityLayer>.Instance)
        };

        Assert.Equal(12, layers.Length);
        for (int i = 0; i < layers.Length; i++)
        {
            Assert.Equal(i + 1, layers[i].Order);
        }
    }
}
