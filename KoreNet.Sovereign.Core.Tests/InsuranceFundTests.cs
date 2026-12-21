using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;

namespace KoreNet.Sovereign.Core.Tests;

public class InsuranceFundTests
{
    [Fact]
    public void SystemicInsuranceFund_Creation_ShouldHaveDefaultValues()
    {
        var fund = new SystemicInsuranceFund();

        fund.Id.Should().NotBeEmpty();
        fund.Name.Should().Be("Kore Nation Systemic Insurance Fund");
        fund.Code.Should().Be("KNSIF");
        fund.BaseCurrency.Should().Be("EUR");
        fund.TargetFundRatio.Should().Be(0.02m);
        fund.MinimumFundRatio.Should().Be(0.01m);
        fund.IsActive.Should().BeTrue();
    }

    [Theory]
    [InlineData(InsuranceCoverageType.DEPOSIT)]
    [InlineData(InsuranceCoverageType.INVESTMENT)]
    [InlineData(InsuranceCoverageType.SETTLEMENT)]
    [InlineData(InsuranceCoverageType.COUNTERPARTY_DEFAULT)]
    [InlineData(InsuranceCoverageType.OPERATIONAL_RISK)]
    [InlineData(InsuranceCoverageType.CYBER_RISK)]
    [InlineData(InsuranceCoverageType.SYSTEMIC_RISK)]
    [InlineData(InsuranceCoverageType.LIQUIDITY_SUPPORT)]
    [InlineData(InsuranceCoverageType.RESOLUTION_FUNDING)]
    [InlineData(InsuranceCoverageType.CATASTROPHIC)]
    public void InsuranceCoverage_ShouldSupportAllTypes(InsuranceCoverageType type)
    {
        var coverage = new InsuranceCoverage { Type = type };
        coverage.Type.Should().Be(type);
    }

    [Fact]
    public void InsuranceCoverage_ShouldEnforceLimits()
    {
        var coverage = new InsuranceCoverage
        {
            CoverageCode = "COV-001",
            CoverageName = "Deposit Insurance",
            Type = InsuranceCoverageType.DEPOSIT,
            MaximumCoveragePerEntity = 100000m,
            MaximumCoveragePerEvent = 1000000000m,
            AggregateLimit = 10000000000m
        };

        coverage.MaximumCoveragePerEntity.Should().Be(100000m);
        coverage.MaximumCoveragePerEvent.Should().Be(1000000000m);
        coverage.AggregateLimit.Should().Be(10000000000m);
    }

    [Fact]
    public void InsuranceClaim_ShouldStartAsFiled()
    {
        var claim = new InsuranceClaim
        {
            ClaimNumber = "CLM-2026-001",
            ClaimantId = "BANK-001",
            ClaimantName = "Test Bank",
            ClaimedAmount = 500000m,
            CoverageType = InsuranceCoverageType.DEPOSIT
        };

        claim.ClaimStatus.Should().Be("FILED");
        claim.ApprovedAmount.Should().BeNull();
        claim.PaidAmount.Should().BeNull();
    }

    [Fact]
    public void InsuranceClaim_Approved_ShouldHaveAmount()
    {
        var claim = new InsuranceClaim
        {
            ClaimNumber = "CLM-2026-002",
            ClaimedAmount = 500000m,
            ApprovedAmount = 450000m,
            ClaimStatus = "APPROVED",
            ApprovedAtUtc = DateTime.UtcNow
        };

        claim.ApprovedAmount.Should().Be(450000m);
        claim.ApprovedAmount.Should().BeLessThanOrEqualTo(claim.ClaimedAmount);
    }

    [Theory]
    [InlineData(WaterfallTier.EQUITY)]
    [InlineData(WaterfallTier.SUBORDINATED_DEBT)]
    [InlineData(WaterfallTier.SENIOR_UNSECURED)]
    [InlineData(WaterfallTier.COVERED_DEPOSITS_EXCESS)]
    [InlineData(WaterfallTier.INSURANCE_FUND)]
    [InlineData(WaterfallTier.RESOLUTION_FUND)]
    [InlineData(WaterfallTier.GOVERNMENT_BACKSTOP)]
    [InlineData(WaterfallTier.SOVEREIGN_GUARANTEE)]
    public void WaterfallTier_ShouldSupportAllTiers(WaterfallTier tier)
    {
        var config = new WaterfallTierConfig { Tier = tier };
        config.Tier.Should().Be(tier);
    }

    [Fact]
    public void DefaultWaterfall_ShouldHaveOrderedTiers()
    {
        var waterfall = new DefaultWaterfall
        {
            WaterfallCode = "WF-001",
            WaterfallName = "Standard Resolution Waterfall",
            Tiers = new List<WaterfallTierConfig>
            {
                new() { Tier = WaterfallTier.EQUITY, TierOrder = 0 },
                new() { Tier = WaterfallTier.SUBORDINATED_DEBT, TierOrder = 1 },
                new() { Tier = WaterfallTier.SENIOR_UNSECURED, TierOrder = 2 },
                new() { Tier = WaterfallTier.COVERED_DEPOSITS_EXCESS, TierOrder = 3 },
                new() { Tier = WaterfallTier.INSURANCE_FUND, TierOrder = 4 },
                new() { Tier = WaterfallTier.RESOLUTION_FUND, TierOrder = 5 }
            }
        };

        waterfall.Tiers.Should().HaveCount(6);
        waterfall.Tiers.Should().BeInAscendingOrder(t => t.TierOrder);
    }

    [Fact]
    public void WaterfallExecution_ShouldTrackLossAbsorption()
    {
        var execution = new WaterfallExecution
        {
            ExecutionNumber = "WFE-2026-001",
            TriggerEvent = "Bank Failure",
            TotalLoss = 1000000000m,
            TotalAbsorbed = 950000000m,
            Shortfall = 50000000m
        };

        execution.TotalLoss.Should().Be(1000000000m);
        execution.TotalAbsorbed.Should().Be(950000000m);
        execution.Shortfall.Should().Be(50000000m);
    }

    [Fact]
    public void InsuranceContribution_ShouldTrackPayment()
    {
        var contribution = new InsuranceContribution
        {
            ContributionNumber = "CONT-2026-001",
            ContributorId = "BANK-001",
            ContributorName = "Test Bank",
            Amount = 1000000m,
            RiskBasedPremium = 800000m,
            FlatPremium = 200000m,
            IsPaid = true,
            PaidAtUtc = DateTime.UtcNow
        };

        contribution.Amount.Should().Be(contribution.RiskBasedPremium + contribution.FlatPremium);
        contribution.IsPaid.Should().BeTrue();
    }

    [Fact]
    public void PayoutAutomationRule_ShouldDefineThresholds()
    {
        var rule = new PayoutAutomationRule
        {
            RuleCode = "PAR-001",
            RuleName = "Auto-approve small claims",
            CoverageType = InsuranceCoverageType.DEPOSIT,
            AutoApprovalThreshold = 100000m,
            MaxProcessingDays = 7,
            RequiresDualApproval = false
        };

        rule.AutoApprovalThreshold.Should().Be(100000m);
        rule.MaxProcessingDays.Should().Be(7);
        rule.RequiresDualApproval.Should().BeFalse();
    }
}
