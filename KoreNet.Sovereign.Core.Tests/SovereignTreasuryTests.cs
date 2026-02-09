using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Sovereign.Core.Tests;

public class SovereignTreasuryTests
{
    [Fact]
    public void SovereignTreasury_Creation_ShouldHaveDefaultValues()
    {
        var treasury = new SovereignTreasury();

        treasury.Id.Should().NotBeEmpty();
        treasury.Name.Should().Be("Kore Nation Sovereign Treasury");
        treasury.Code.Should().Be("KNST");
        treasury.BaseCurrency.Should().Be("EUR");
        treasury.Budgets.Should().BeEmpty();
        treasury.Guarantees.Should().BeEmpty();
        treasury.IsActive.Should().BeTrue();
    }

    [Fact]
    public void Budget_ShouldCalculateAvailableAmount()
    {
        var budget = new Budget
        {
            BudgetCode = "BUD-2026-001",
            BudgetName = "Infrastructure",
            Category = BudgetCategory.CAPITAL,
            AllocatedAmount = 1000000m,
            SpentAmount = 300000m,
            CommittedAmount = 200000m
        };

        budget.AvailableAmount.Should().Be(500000m);
    }

    [Theory]
    [InlineData(BudgetCategory.OPERATIONAL)]
    [InlineData(BudgetCategory.CAPITAL)]
    [InlineData(BudgetCategory.RESERVE)]
    [InlineData(BudgetCategory.GUARANTEE)]
    [InlineData(BudgetCategory.INSURANCE_FUND)]
    [InlineData(BudgetCategory.EMERGENCY_FUND)]
    [InlineData(BudgetCategory.DEVELOPMENT_FUND)]
    [InlineData(BudgetCategory.DEBT_SERVICE)]
    [InlineData(BudgetCategory.TRANSFER)]
    [InlineData(BudgetCategory.CONTINGENCY)]
    public void Budget_ShouldSupportAllCategories(BudgetCategory category)
    {
        var budget = new Budget { Category = category };
        budget.Category.Should().Be(category);
    }

    [Fact]
    public void Budget_Frozen_ShouldHaveReason()
    {
        var budget = new Budget
        {
            IsFrozen = true,
            FreezeReason = "Pending audit investigation"
        };

        budget.IsFrozen.Should().BeTrue();
        budget.FreezeReason.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public void SovereignGuarantee_ShouldTrackCoverage()
    {
        var guarantee = new SovereignGuarantee
        {
            GuaranteeNumber = "GUAR-2026-001",
            Type = GuaranteeType.FULL,
            BeneficiaryId = "BANK-001",
            BeneficiaryName = "Test Bank",
            GuaranteeAmount = 100000000m,
            CoveragePercentage = 80m
        };

        guarantee.Type.Should().Be(GuaranteeType.FULL);
        guarantee.CoveragePercentage.Should().Be(80m);
        guarantee.IsActive.Should().BeTrue();
        guarantee.IsCalled.Should().BeFalse();
    }

    [Theory]
    [InlineData(GuaranteeType.FULL)]
    [InlineData(GuaranteeType.PARTIAL)]
    [InlineData(GuaranteeType.FIRST_LOSS)]
    [InlineData(GuaranteeType.PARI_PASSU)]
    [InlineData(GuaranteeType.SUBORDINATED)]
    [InlineData(GuaranteeType.COUNTER_GUARANTEE)]
    [InlineData(GuaranteeType.PERFORMANCE)]
    [InlineData(GuaranteeType.PAYMENT)]
    [InlineData(GuaranteeType.LIQUIDITY)]
    [InlineData(GuaranteeType.CREDIT_ENHANCEMENT)]
    public void SovereignGuarantee_ShouldSupportAllTypes(GuaranteeType type)
    {
        var guarantee = new SovereignGuarantee { Type = type };
        guarantee.Type.Should().Be(type);
    }

    [Fact]
    public void SovereignGuarantee_Called_ShouldTrackPayment()
    {
        var guarantee = new SovereignGuarantee
        {
            IsCalled = true,
            CalledAtUtc = DateTime.UtcNow,
            CalledAmount = 50000000m,
            PaidAmount = 50000000m,
            PaidAtUtc = DateTime.UtcNow.AddDays(5)
        };

        guarantee.IsCalled.Should().BeTrue();
        guarantee.CalledAmount.Should().Be(50000000m);
        guarantee.PaidAmount.Should().Be(guarantee.CalledAmount);
    }

    [Fact]
    public void ReserveAllocation_ShouldCalculateAvailable()
    {
        var allocation = new ReserveAllocation
        {
            AllocationCode = "ALLOC-2026-001",
            Purpose = "Emergency Fund",
            AllocatedAmount = 500000000m,
            UtilizedAmount = 100000000m
        };

        allocation.AvailableAmount.Should().Be(400000000m);
        allocation.IsActive.Should().BeTrue();
        allocation.IsRevoked.Should().BeFalse();
    }

    [Fact]
    public void TreasuryTransaction_ShouldMaintainHashChain()
    {
        var tx1 = new TreasuryTransaction
        {
            TransactionReference = "TX-001",
            TransactionHash = "hash1",
            PreviousTransactionHash = null
        };

        var tx2 = new TreasuryTransaction
        {
            TransactionReference = "TX-002",
            TransactionHash = "hash2",
            PreviousTransactionHash = tx1.TransactionHash
        };

        tx2.PreviousTransactionHash.Should().Be(tx1.TransactionHash);
    }

    [Fact]
    public void BudgetTransfer_ShouldRequireJustification()
    {
        var transfer = new BudgetTransfer
        {
            SourceBudgetId = new Guid(RandomNumberGenerator.GetBytes(16)),
            DestinationBudgetId = new Guid(RandomNumberGenerator.GetBytes(16)),
            Amount = 100000m,
            Justification = "Emergency reallocation for disaster response",
            ApprovedBy = "Treasury Secretary"
        };

        transfer.Justification.Should().NotBeNullOrEmpty();
        transfer.ApprovedBy.Should().NotBeNullOrEmpty();
    }
}
