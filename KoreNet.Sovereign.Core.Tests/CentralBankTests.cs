using FluentAssertions;
using KoreNet.Sovereign.Core.Domain;
using KoreNet.Sovereign.Core.Enums;
using Xunit;

namespace KoreNet.Sovereign.Core.Tests;

public class CentralBankTests
{
    [Fact]
    public void CentralBank_Creation_ShouldHaveDefaultValues()
    {
        var bank = new CentralBank();

        bank.Id.Should().NotBeEmpty();
        bank.Name.Should().Be("Kore Nation Central Bank");
        bank.Code.Should().Be("KNCB");
        bank.IssuedLicenses.Should().BeEmpty();
        bank.SupervisoryActions.Should().BeEmpty();
        bank.ResolutionActions.Should().BeEmpty();
        bank.IsActive.Should().BeTrue();
    }

    [Fact]
    public void License_ShouldStartAsPending()
    {
        var license = new License
        {
            LicenseNumber = "LIC-2026-001",
            Type = LicenseType.FULL_BANKING,
            LicenseeId = "BANK-001",
            LicenseeName = "Test Bank"
        };

        license.Status.Should().Be(LicenseStatus.PENDING);
    }

    [Theory]
    [InlineData(LicenseType.FULL_BANKING)]
    [InlineData(LicenseType.RESTRICTED_BANKING)]
    [InlineData(LicenseType.PAYMENT_INSTITUTION)]
    [InlineData(LicenseType.E_MONEY_INSTITUTION)]
    [InlineData(LicenseType.INVESTMENT_FIRM)]
    [InlineData(LicenseType.INSURANCE_COMPANY)]
    [InlineData(LicenseType.ASSET_MANAGEMENT)]
    [InlineData(LicenseType.CRYPTO_ASSET_PROVIDER)]
    [InlineData(LicenseType.CENTRAL_COUNTERPARTY)]
    [InlineData(LicenseType.TRADE_REPOSITORY)]
    public void License_ShouldSupportAllTypes(LicenseType type)
    {
        var license = new License { Type = type };
        license.Type.Should().Be(type);
    }

    [Fact]
    public void License_Granted_ShouldBeActive()
    {
        var license = new License
        {
            Status = LicenseStatus.ACTIVE,
            EffectiveDateUtc = DateTime.UtcNow,
            ExpiryDateUtc = DateTime.UtcNow.AddYears(5)
        };

        license.Status.Should().Be(LicenseStatus.ACTIVE);
        license.ExpiryDateUtc.Should().BeAfter(license.EffectiveDateUtc!.Value);
    }

    [Fact]
    public void SupervisoryAction_ShouldTrackInspectionDetails()
    {
        var action = new SupervisoryAction
        {
            ActionNumber = "SUP-2026-001",
            ActionType = SupervisoryActionType.ROUTINE_EXAMINATION,
            TargetEntityId = "BANK-001",
            TargetEntityName = "Test Bank"
        };

        action.ActionType.Should().Be(SupervisoryActionType.ROUTINE_EXAMINATION);
        action.IsCompliant.Should().BeFalse();
        action.DetailedFindings.Should().BeEmpty();
    }

    [Theory]
    [InlineData(SupervisoryActionType.ROUTINE_EXAMINATION)]
    [InlineData(SupervisoryActionType.TARGETED_EXAMINATION)]
    [InlineData(SupervisoryActionType.CAPITAL_REVIEW)]
    [InlineData(SupervisoryActionType.LIQUIDITY_REVIEW)]
    [InlineData(SupervisoryActionType.GOVERNANCE_REVIEW)]
    [InlineData(SupervisoryActionType.AML_CFT_INSPECTION)]
    [InlineData(SupervisoryActionType.FORMAL_WARNING)]
    [InlineData(SupervisoryActionType.CORRECTIVE_ACTION)]
    [InlineData(SupervisoryActionType.ENFORCEMENT_ACTION)]
    [InlineData(SupervisoryActionType.RESOLUTION_PROCEEDING)]
    public void SupervisoryAction_ShouldSupportAllTypes(SupervisoryActionType type)
    {
        var action = new SupervisoryAction { ActionType = type };
        action.ActionType.Should().Be(type);
    }

    [Fact]
    public void ResolutionAction_ShouldTrackFailedInstitution()
    {
        var action = new ResolutionAction
        {
            ActionNumber = "RES-2026-001",
            ActionType = ResolutionActionType.BRIDGE_INSTITUTION,
            TargetEntityId = "BANK-FAILED-001",
            TargetEntityName = "Failed Bank"
        };

        action.ActionType.Should().Be(ResolutionActionType.BRIDGE_INSTITUTION);
        action.Milestones.Should().BeEmpty();
        action.AffectedCreditors.Should().BeEmpty();
    }

    [Theory]
    [InlineData(ResolutionActionType.EARLY_INTERVENTION)]
    [InlineData(ResolutionActionType.RECOVERY_PLAN)]
    [InlineData(ResolutionActionType.RESOLUTION_PLAN)]
    [InlineData(ResolutionActionType.BAIL_IN)]
    [InlineData(ResolutionActionType.SALE_OF_BUSINESS)]
    [InlineData(ResolutionActionType.BRIDGE_INSTITUTION)]
    [InlineData(ResolutionActionType.ASSET_SEPARATION)]
    [InlineData(ResolutionActionType.ORDERLY_WIND_DOWN)]
    [InlineData(ResolutionActionType.GOVERNMENT_STABILIZATION)]
    [InlineData(ResolutionActionType.LIQUIDATION)]
    public void ResolutionAction_ShouldSupportAllTypes(ResolutionActionType type)
    {
        var action = new ResolutionAction { ActionType = type };
        action.ActionType.Should().Be(type);
    }

    [Fact]
    public void MonetaryPolicyDecision_ShouldRecordVoting()
    {
        var decision = new MonetaryPolicyDecision
        {
            DecisionNumber = "MPD-2026-001",
            PolicyType = "INTEREST_RATE",
            Description = "Base rate adjustment",
            VotesInFavor = 5,
            VotesAgainst = 2,
            Abstentions = 1
        };

        decision.VotesInFavor.Should().Be(5);
        decision.VotesAgainst.Should().Be(2);
        decision.Abstentions.Should().Be(1);
    }

    [Fact]
    public void LenderOfLastResortFacility_ShouldTrackCollateral()
    {
        var facility = new LenderOfLastResortFacility
        {
            FacilityNumber = "LOLR-2026-001",
            BorrowerId = "BANK-001",
            BorrowerName = "Test Bank",
            FacilityAmount = 1000000000m,
            CollateralValue = 1200000000m,
            Currency = "EUR"
        };

        facility.FacilityAmount.Should().Be(1000000000m);
        facility.CollateralValue.Should().BeGreaterThan(facility.FacilityAmount);
    }

    [Fact]
    public void CapitalRule_ShouldEnforceBaselRequirements()
    {
        var rule = new CapitalRule
        {
            RuleCode = "BASEL-IV-CET1",
            RuleName = "Common Equity Tier 1 Ratio",
            BaselReference = "BASEL_IV",
            MinimumRatio = 0.045m,
            RatioType = "CET1"
        };

        rule.MinimumRatio.Should().Be(0.045m);
        rule.BaselReference.Should().Be("BASEL_IV");
        rule.IsActive.Should().BeTrue();
    }

    [Fact]
    public void AffectedCreditor_ShouldTrackWaterfallTier()
    {
        var creditor = new AffectedCreditor
        {
            CreditorId = "CRED-001",
            CreditorName = "Test Creditor",
            CreditorType = "DEPOSITOR",
            ClaimAmount = 500000m,
            WaterfallPosition = WaterfallTier.COVERED_DEPOSITS_EXCESS
        };

        creditor.WaterfallPosition.Should().Be(WaterfallTier.COVERED_DEPOSITS_EXCESS);
        creditor.ClaimAmount.Should().Be(500000m);
    }
}
