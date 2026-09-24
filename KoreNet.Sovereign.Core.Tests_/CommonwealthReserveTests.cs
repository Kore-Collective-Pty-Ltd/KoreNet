using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;

namespace KoreNet.Sovereign.Core.Tests;

public class CommonwealthReserveTests
{
    [Fact]
    public void CommonwealthReserve_Creation_ShouldHaveDefaultValues()
    {
        var reserve = new CommonwealthReserve();

        reserve.Id.Should().NotBeEmpty();
        reserve.Name.Should().Be("Kore Nation Commonwealth Sovereign Reserve");
        reserve.Code.Should().Be("KNCSR");
        reserve.ValuationCurrency.Should().Be("EUR");
        reserve.MinimumReserveRatio.Should().Be(0.20m);
        reserve.IsActive.Should().BeTrue();
        reserve.Assets.Should().BeEmpty();
        reserve.ProofOfReservesHistory.Should().BeEmpty();
    }

    [Theory]
    [InlineData(ReserveAssetType.GOLD)]
    [InlineData(ReserveAssetType.FOREIGN_CURRENCY)]
    [InlineData(ReserveAssetType.GOVERNMENT_SECURITIES)]
    [InlineData(ReserveAssetType.SDR)]
    [InlineData(ReserveAssetType.IMF_RESERVE)]
    [InlineData(ReserveAssetType.CRYPTOCURRENCY)]
    [InlineData(ReserveAssetType.COMMODITY)]
    [InlineData(ReserveAssetType.REAL_ESTATE)]
    [InlineData(ReserveAssetType.INFRASTRUCTURE)]
    [InlineData(ReserveAssetType.STRATEGIC)]
    public void ReserveAsset_ShouldSupportAllTypes(ReserveAssetType type)
    {
        var asset = new ReserveAsset { AssetType = type };
        asset.AssetType.Should().Be(type);
    }

    [Fact]
    public void ReserveAsset_ShouldTrackValuation()
    {
        var asset = new ReserveAsset
        {
            AssetCode = "GOLD-001",
            AssetName = "Gold Bullion",
            AssetType = ReserveAssetType.GOLD,
            Quantity = 1000m,
            Unit = "TROY_OZ",
            UnitValue = 2000m,
            TotalValue = 2000000m,
            ValuationCurrency = "USD"
        };

        asset.TotalValue.Should().Be(asset.Quantity * asset.UnitValue);
        asset.IsActive.Should().BeTrue();
    }

    [Fact]
    public void ProofOfReserves_ShouldBeVerifiable()
    {
        var proof = new ProofOfReserves
        {
            AttestationNumber = "POR-2026-001",
            Status = ProofOfReservesStatus.VERIFIED,
            TotalAssetsValue = 10000000000m,
            TotalLiabilitiesValue = 8000000000m,
            NetReserveValue = 2000000000m,
            AuditorId = "AUDITOR-001",
            AuditorName = "External Auditor"
        };

        proof.Status.Should().Be(ProofOfReservesStatus.VERIFIED);
        proof.NetReserveValue.Should().Be(proof.TotalAssetsValue - proof.TotalLiabilitiesValue);
    }

    [Fact]
    public void ProofOfReserves_ShouldMaintainHashChain()
    {
        var proof1 = new ProofOfReserves
        {
            AttestationNumber = "POR-001",
            AttestationHash = "hash1",
            MerkleRoot = "merkle1"
        };

        var proof2 = new ProofOfReserves
        {
            AttestationNumber = "POR-002",
            AttestationHash = "hash2",
            MerkleRoot = "merkle2"
        };

        proof1.AttestationHash.Should().NotBe(proof2.AttestationHash);
    }

    [Fact]
    public void LiquidityBackstopDrawdown_ShouldTrackUtilization()
    {
        var drawdown = new LiquidityBackstopDrawdown
        {
            DrawdownNumber = "LBD-2026-001",
            RequestorId = "BANK-001",
            RequestorName = "Test Bank",
            RequestedAmount = 100000000m,
            ApprovedAmount = 80000000m,
            DisbursedAmount = 80000000m,
            IsEmergency = true
        };

        drawdown.ApprovedAmount.Should().BeLessThanOrEqualTo(drawdown.RequestedAmount);
        drawdown.IsEmergency.Should().BeTrue();
    }

    [Fact]
    public void LiquidityBackstopDrawdown_ShouldRequireApproval()
    {
        var drawdown = new LiquidityBackstopDrawdown
        {
            DrawdownNumber = "LBD-2026-002",
            RequestedAmount = 500000000m,
            RequiresDaoApproval = true
        };

        drawdown.RequiresDaoApproval.Should().BeTrue();
        drawdown.ApprovedAtUtc.Should().BeNull();
    }

    [Fact]
    public void ReserveRebalancing_ShouldTrackTrades()
    {
        var rebalancing = new ReserveRebalancing
        {
            RebalancingNumber = "REB-2026-001",
            Reason = "Portfolio optimization",
            Strategy = "Reduce gold, increase foreign currency",
            TotalValueBefore = 1000000000m,
            TotalValueAfter = 1000500000m,
            Trades = new List<RebalancingTrade>
            {
                new() { TradeType = "SELL", SellQuantity = 100m },
                new() { TradeType = "BUY", BuyQuantity = 200000m }
            }
        };

        rebalancing.Trades.Should().HaveCount(2);
        rebalancing.TotalValueAfter.Should().BeGreaterThanOrEqualTo(rebalancing.TotalValueBefore);
    }

    [Fact]
    public void AssetValuation_ShouldTrackHistory()
    {
        var valuation = new AssetValuation
        {
            UnitValue = 2050m,
            TotalValue = 2050000m,
            Currency = "USD",
            ValuationSource = "LBMA",
            ValuationMethod = "Market Price"
        };

        valuation.ValuationSource.Should().Be("LBMA");
        valuation.ValuationMethod.Should().Be("Market Price");
    }
}
