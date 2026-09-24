using FluentAssertions;
using Sentinel.ForceClear.Domain.Models;
using Sentinel.ForceClear.Domain.Rules;
using Xunit;

namespace Sentinel.ForceClear.Tests;

/// <summary>
/// Unit tests for the rule engine and trigger detection rules
/// </summary>
public class RuleEngineTests
{
    private readonly RuleEngine _ruleEngine;
    private readonly TuningPack _defaultTuningPack;

    public RuleEngineTests()
    {
        _ruleEngine = new RuleEngine();
        _defaultTuningPack = new TuningPack
        {
            BankName = "test-bank",
            PackId = "test-pack",
            PostRunGraceMinutes = 60,
            VisibilityMismatchMinutes = 30,
            TrustImpairmentMaxMinutes = 15,
            ComplianceHoldMaxMinutes = 1440
        };
    }

    [Fact]
    public void Evaluate_NoTriggeredRules_WhenFundsPostedAndVisible()
    {
        // Arrange
        var fundEvent = new FundEvent
        {
            EventId = "test-event-1",
            BankName = "test-bank",
            AccountNumber = "1234567890",
            InternalLedgerRecognition = true,
            CustomerVisible = true,
            Posted = true,
            Spendable = true,
            InternalRecognitionTime = DateTime.UtcNow.AddMinutes(-30)
        };

        // Act
        var result = _ruleEngine.Evaluate(fundEvent, _defaultTuningPack);

        // Assert
        result.HasTriggeredRules.Should().BeFalse();
        result.FundStatus.Should().Be(FundStatus.Received);
        result.TriggeredRules.Should().BeEmpty();
    }

    [Fact]
    public void Evaluate_TriggersRule1_WhenInternalReceiptNoPosting()
    {
        // Arrange
        var fundEvent = new FundEvent
        {
            EventId = "test-event-2",
            BankName = "test-bank",
            AccountNumber = "1234567890",
            InternalLedgerRecognition = true,
            CustomerVisible = false,
            Posted = false,
            Spendable = false,
            InternalRecognitionTime = DateTime.UtcNow.AddMinutes(-120) // Beyond grace period
        };

        // Act
        var result = _ruleEngine.Evaluate(fundEvent, _defaultTuningPack);

        // Assert
        result.HasTriggeredRules.Should().BeTrue();
        result.TriggeredRules.Should().Contain("RULE_001");
        result.PrimaryClassification.Should().Be(ClassificationType.UnjustifiedPostingDelay);
        result.RequiredActions.Should().Contain(ClearanceAction.RemovePostingBlock);
        result.RequiredActions.Should().Contain(ClearanceAction.PostToCustomerLedger);
    }

    [Fact]
    public void Evaluate_TriggersRule2_WhenVisibilitySuppression()
    {
        // Arrange
        var fundEvent = new FundEvent
        {
            EventId = "test-event-3",
            BankName = "test-bank",
            AccountNumber = "1234567890",
            InternalLedgerRecognition = true,
            CustomerVisible = false,
            Posted = true,
            Spendable = false,
            InternalRecognitionTime = DateTime.UtcNow.AddMinutes(-60) // Beyond visibility mismatch threshold
        };

        // Act
        var result = _ruleEngine.Evaluate(fundEvent, _defaultTuningPack);

        // Assert
        result.HasTriggeredRules.Should().BeTrue();
        result.TriggeredRules.Should().Contain("RULE_002");
        result.Classifications.Should().Contain(ClassificationType.LedgerSuppression);
        result.RequiredActions.Should().Contain(ClearanceAction.RemoveVisibilitySuppression);
    }

    [Fact]
    public void Evaluate_TriggersRule3_WhenTrustAccountImpairment()
    {
        // Arrange
        var fundEvent = new FundEvent
        {
            EventId = "test-event-4",
            BankName = "test-bank",
            AccountNumber = "1234567890",
            AccountType = AccountType.LawyerTrust,
            InternalLedgerRecognition = true,
            CustomerVisible = false,
            Posted = false,
            Spendable = false,
            RestrictionFlag = true,
            InternalRecognitionTime = DateTime.UtcNow.AddMinutes(-30) // Beyond trust impairment threshold
        };

        // Act
        var result = _ruleEngine.Evaluate(fundEvent, _defaultTuningPack);

        // Assert
        result.HasTriggeredRules.Should().BeTrue();
        result.TriggeredRules.Should().Contain("RULE_003");
        result.PrimaryClassification.Should().Be(ClassificationType.UnlawfulTrustImpairment);
        result.RequiredActions.Should().Contain(ClearanceAction.RemoveSpendabilityFlag);
    }

    [Fact]
    public void Evaluate_TriggersRule4_WhenBlanketRestriction()
    {
        // Arrange
        var fundEvent = new FundEvent
        {
            EventId = "test-event-5",
            BankName = "test-bank",
            AccountNumber = "1234567890",
            InternalLedgerRecognition = true,
            RestrictionAppliedAcrossUnrelatedAccounts = 3,
            RestrictionAppliedAcrossCustodians = 0,
            InternalRecognitionTime = DateTime.UtcNow.AddMinutes(-10)
        };

        // Act
        var result = _ruleEngine.Evaluate(fundEvent, _defaultTuningPack);

        // Assert
        result.HasTriggeredRules.Should().BeTrue();
        result.TriggeredRules.Should().Contain("RULE_004");
        result.Classifications.Should().Contain(ClassificationType.BlanketAccountFlag);
    }

    [Fact]
    public void Evaluate_TriggersRule5_WhenUnderReviewStall()
    {
        // Arrange
        var fundEvent = new FundEvent
        {
            EventId = "test-event-6",
            BankName = "test-bank",
            AccountNumber = "1234567890",
            InternalLedgerRecognition = true,
            Status = "COMPLIANCE_HOLD",
            LegalBasisDocumented = false,
            InternalRecognitionTime = DateTime.UtcNow.AddDays(-2) // Beyond compliance hold threshold
        };

        // Act
        var result = _ruleEngine.Evaluate(fundEvent, _defaultTuningPack);

        // Assert
        result.HasTriggeredRules.Should().BeTrue();
        result.TriggeredRules.Should().Contain("RULE_005");
        result.Classifications.Should().Contain(ClassificationType.ReviewStallNoBasis);
    }

    [Fact]
    public void Evaluate_DoesNotTriggerRule5_WhenLegalBasisDocumented()
    {
        // Arrange
        var fundEvent = new FundEvent
        {
            EventId = "test-event-7",
            BankName = "test-bank",
            AccountNumber = "1234567890",
            InternalLedgerRecognition = true,
            Status = "COMPLIANCE_HOLD",
            LegalBasisDocumented = true, // Legal basis is documented
            InternalRecognitionTime = DateTime.UtcNow.AddDays(-2)
        };

        // Act
        var result = _ruleEngine.Evaluate(fundEvent, _defaultTuningPack);

        // Assert
        result.TriggeredRules.Should().NotContain("RULE_005");
    }

    [Fact]
    public void Evaluate_FundStatusReceived_WhenInternalLedgerRecognitionTrue()
    {
        // Arrange
        var fundEvent = new FundEvent
        {
            EventId = "test-event-8",
            BankName = "test-bank",
            AccountNumber = "1234567890",
            InternalLedgerRecognition = true,
            CustomerVisible = true,
            Posted = true,
            Spendable = true,
            InternalRecognitionTime = DateTime.UtcNow
        };

        // Act
        var result = _ruleEngine.Evaluate(fundEvent, _defaultTuningPack);

        // Assert
        result.FundStatus.Should().Be(FundStatus.Received);
    }

    [Fact]
    public void Evaluate_FundStatusNotReceived_WhenInternalLedgerRecognitionFalse()
    {
        // Arrange
        var fundEvent = new FundEvent
        {
            EventId = "test-event-9",
            BankName = "test-bank",
            AccountNumber = "1234567890",
            InternalLedgerRecognition = false
        };

        // Act
        var result = _ruleEngine.Evaluate(fundEvent, _defaultTuningPack);

        // Assert
        result.FundStatus.Should().Be(FundStatus.NotReceived);
    }

    [Fact]
    public void Evaluate_MultipleRulesTriggered_ReturnsAllTriggeredRules()
    {
        // Arrange
        var fundEvent = new FundEvent
        {
            EventId = "test-event-10",
            BankName = "test-bank",
            AccountNumber = "1234567890",
            InternalLedgerRecognition = true,
            CustomerVisible = false,
            Posted = false,
            Spendable = false,
            RestrictionAppliedAcrossUnrelatedAccounts = 3,
            InternalRecognitionTime = DateTime.UtcNow.AddMinutes(-120)
        };

        // Act
        var result = _ruleEngine.Evaluate(fundEvent, _defaultTuningPack);

        // Assert
        result.HasTriggeredRules.Should().BeTrue();
        result.TriggeredRules.Count.Should().BeGreaterThan(1);
        result.TriggeredRules.Should().Contain("RULE_001"); // Internal receipt no posting
        result.TriggeredRules.Should().Contain("RULE_002"); // Visibility suppression
        result.TriggeredRules.Should().Contain("RULE_004"); // Blanket restriction
    }
}
