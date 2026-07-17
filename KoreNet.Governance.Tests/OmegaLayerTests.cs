using KoreNet.Governance.Enums;
using KoreNet.Governance.Models;
using KoreNet.Governance.Providers;
using KoreNet.OmegaEngine.Layers;
using Microsoft.Extensions.Logging.Abstractions;
using NSubstitute;
using Xunit;

namespace KoreNet.Governance.Tests;

public class OmegaLayerTests
{
    private static TransactionContext CreateTestContext(
        decimal amount = 10000m,
        string currency = "USD",
        string? currentState = null) => new()
    {
        TransactionId = Guid.NewGuid().ToString("N"),
        CorrelationId = Guid.NewGuid().ToString("N"),
        IdempotencyKey = Guid.NewGuid().ToString("N"),
        OperationType = "Transfer",
        Currency = currency,
        Amount = amount,
        SourceVaultId = "vault-001",
        DestinationVaultId = "vault-002",
        SourceAccountId = "acc-001",
        DestinationAccountId = "acc-002",
        CorridorCode = "US-UK",
        CounterpartyId = "cp-001",
        CurrentState = currentState,
        InitiatedAtUtc = DateTimeOffset.UtcNow
    };

    private static ILedgerIntegrityProvider CreateLedgerProvider(
        bool coherent = true, bool duplicate = false, bool consistent = true,
        bool contradictory = false, bool reentrant = false)
    {
        var p = Substitute.For<ILedgerIntegrityProvider>();
        p.IsLedgerCoherentAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(coherent);
        p.HasDuplicateSettlementAttemptAsync(Arg.Any<string>(), Arg.Any<string?>(), Arg.Any<CancellationToken>()).Returns(duplicate);
        p.IsSettlementStateConsistentAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(consistent);
        p.HasContradictoryStateAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(contradictory);
        p.IsReentrantExecutionAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(reentrant);
        return p;
    }

    [Fact]
    public async Task ReflexiveLayer_DetectsNormal_Transaction()
    {
        var layer = new ReflexiveOmegaLayer(CreateLedgerProvider(), NullLogger<ReflexiveOmegaLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("Reflexive", result.LayerName);
        Assert.Equal(1, result.Order);
        Assert.Equal(LayerEvaluationStatus.Pass, result.Status);
    }

    [Fact]
    public async Task ReflexiveLayer_DetectsDuplicateSettlement()
    {
        var layer = new ReflexiveOmegaLayer(CreateLedgerProvider(duplicate: true), NullLogger<ReflexiveOmegaLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("Reflexive", result.LayerName);
        Assert.Equal(LayerEvaluationStatus.HardReject, result.Status);
        Assert.True(result.IsBlocking);
    }

    [Fact]
    public async Task TeleologicalLayer_Evaluates_Successfully()
    {
        var lp = Substitute.For<ILiquidityProvider>();
        lp.IsLiquidityBandWithinThresholdAsync(Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);
        var tp = Substitute.For<ITreasuryRulesProvider>();
        tp.IsStrategicCapitalUseAlignedAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);
        var cp = Substitute.For<ICorridorPolicyProvider>();
        cp.IsCorridorProtectedAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(false);

        var layer = new TeleologicalOmegaLayer(lp, tp, cp, NullLogger<TeleologicalOmegaLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("Teleological", result.LayerName);
        Assert.Equal(2, result.Order);
    }

    [Fact]
    public async Task SovereignFoundationalLayer_Evaluates_Successfully()
    {
        var rp = Substitute.For<IReserveProvider>();
        rp.IsReserveBackingIntactAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(true);
        rp.GetReserveRatioAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(1.2m);
        rp.GetCollateralValueAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(500000m);
        var cp = Substitute.For<ICorridorPolicyProvider>();
        cp.IsCorridorProtectedAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(false);

        var lp2 = Substitute.For<ILiquidityProvider>();
        lp2.IsLiquidityBandWithinThresholdAsync(Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);
        var layer = new SovereignFoundationalOmegaLayer(rp, cp, lp2, NullLogger<SovereignFoundationalOmegaLayer>.Instance);
        var ctx = CreateTestContext();
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("SovereignFoundational", result.LayerName);
        Assert.Equal(3, result.Order);
    }

    [Fact]
    public async Task SovereignFoundationalLayer_DetectsReserveBreach()
    {
        var rp = Substitute.For<IReserveProvider>();
        rp.IsReserveBackingIntactAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(false);
        rp.GetReserveRatioAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(0.5m);
        rp.GetCollateralValueAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(100m);
        var cp = Substitute.For<ICorridorPolicyProvider>();
        cp.IsCorridorProtectedAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(false);

        var lp2 = Substitute.For<ILiquidityProvider>();
        lp2.IsLiquidityBandWithinThresholdAsync(Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);
        var layer = new SovereignFoundationalOmegaLayer(rp, cp, lp2, NullLogger<SovereignFoundationalOmegaLayer>.Instance);
        var ctx = CreateTestContext(amount: 500_000_000m);
        var result = await layer.EvaluateAsync(ctx);

        Assert.Equal("SovereignFoundational", result.LayerName);
        Assert.Equal(LayerEvaluationStatus.HardReject, result.Status);
        Assert.True(result.IsBlocking);
    }

    [Fact]
    public async Task AllOmegaLayers_HaveCorrectOrdering()
    {
        var lip = CreateLedgerProvider();
        var lp = Substitute.For<ILiquidityProvider>();
        lp.IsLiquidityBandWithinThresholdAsync(Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);
        var tp = Substitute.For<ITreasuryRulesProvider>();
        tp.IsStrategicCapitalUseAlignedAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<decimal>(), Arg.Any<CancellationToken>()).Returns(true);
        var cp = Substitute.For<ICorridorPolicyProvider>();
        cp.IsCorridorProtectedAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(false);
        var rp = Substitute.For<IReserveProvider>();
        rp.IsReserveBackingIntactAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(true);
        rp.GetReserveRatioAsync(Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(1.2m);
        rp.GetCollateralValueAsync(Arg.Any<string>(), Arg.Any<string>(), Arg.Any<CancellationToken>()).Returns(500000m);

        var layers = new Governance.Contracts.IOmegaLayer[]
        {
            new ReflexiveOmegaLayer(lip, NullLogger<ReflexiveOmegaLayer>.Instance),
            new TeleologicalOmegaLayer(lp, tp, cp, NullLogger<TeleologicalOmegaLayer>.Instance),
            new SovereignFoundationalOmegaLayer(rp, cp, lp, NullLogger<SovereignFoundationalOmegaLayer>.Instance)
        };

        Assert.Equal(3, layers.Length);
        for (int i = 0; i < layers.Length; i++)
        {
            Assert.Equal(i + 1, layers[i].Order);
        }
    }
}
