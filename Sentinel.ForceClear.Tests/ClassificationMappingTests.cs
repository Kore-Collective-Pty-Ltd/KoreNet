using FluentAssertions;
using Sentinel.ForceClear.Domain.Models;
using Sentinel.ForceClear.Domain.Rules;
using Xunit;

namespace Sentinel.ForceClear.Tests;

/// <summary>
/// Unit tests for classification mapping
/// </summary>
public class ClassificationMappingTests
{
    [Fact]
    public void InternalReceiptNoPostingRule_MapsToUnjustifiedPostingDelay()
    {
        // Arrange
        var rule = new InternalReceiptNoPostingRule();

        // Assert
        rule.Classification.Should().Be(ClassificationType.UnjustifiedPostingDelay);
        rule.RuleId.Should().Be("RULE_001");
        rule.RuleName.Should().Be("internal-receipt-no-posting");
    }

    [Fact]
    public void VisibilitySuppressionRule_MapsToLedgerSuppression()
    {
        // Arrange
        var rule = new VisibilitySuppressionRule();

        // Assert
        rule.Classification.Should().Be(ClassificationType.LedgerSuppression);
        rule.RuleId.Should().Be("RULE_002");
        rule.RuleName.Should().Be("visibility-suppression");
    }

    [Fact]
    public void TrustAccountImpairmentRule_MapsToUnlawfulTrustImpairment()
    {
        // Arrange
        var rule = new TrustAccountImpairmentRule();

        // Assert
        rule.Classification.Should().Be(ClassificationType.UnlawfulTrustImpairment);
        rule.RuleId.Should().Be("RULE_003");
        rule.RuleName.Should().Be("trust-account-impairment");
    }

    [Fact]
    public void BlanketRestrictionRule_MapsToBlanketAccountFlag()
    {
        // Arrange
        var rule = new BlanketRestrictionRule();

        // Assert
        rule.Classification.Should().Be(ClassificationType.BlanketAccountFlag);
        rule.RuleId.Should().Be("RULE_004");
        rule.RuleName.Should().Be("blanket-restriction");
    }

    [Fact]
    public void UnderReviewStallRule_MapsToReviewStallNoBasis()
    {
        // Arrange
        var rule = new UnderReviewStallRule();

        // Assert
        rule.Classification.Should().Be(ClassificationType.ReviewStallNoBasis);
        rule.RuleId.Should().Be("RULE_005");
        rule.RuleName.Should().Be("under-review-stall");
    }

    [Fact]
    public void AllRulesHaveUniqueIds()
    {
        // Arrange
        var rules = new TriggerRule[]
        {
            new InternalReceiptNoPostingRule(),
            new VisibilitySuppressionRule(),
            new TrustAccountImpairmentRule(),
            new BlanketRestrictionRule(),
            new UnderReviewStallRule()
        };

        // Act
        var ruleIds = rules.Select(r => r.RuleId).ToList();

        // Assert
        ruleIds.Should().OnlyHaveUniqueItems();
    }

    [Fact]
    public void AllRulesHaveRequiredActions()
    {
        // Arrange
        var rules = new TriggerRule[]
        {
            new InternalReceiptNoPostingRule(),
            new VisibilitySuppressionRule(),
            new TrustAccountImpairmentRule(),
            new BlanketRestrictionRule(),
            new UnderReviewStallRule()
        };

        // Act & Assert
        foreach (var rule in rules)
        {
            var actions = rule.GetRequiredActions();
            actions.Should().NotBeEmpty();
            actions.Should().Contain(ClearanceAction.PostToCustomerLedger);
            actions.Should().Contain(ClearanceAction.SyncOutwardBalanceFeeds);
        }
    }

    [Fact]
    public void TrustAccountImpairmentRule_HasAllClearanceActions()
    {
        // Arrange
        var rule = new TrustAccountImpairmentRule();

        // Act
        var actions = rule.GetRequiredActions();

        // Assert - Trust account impairment requires all clearance actions
        actions.Should().Contain(ClearanceAction.RemovePostingBlock);
        actions.Should().Contain(ClearanceAction.RemoveVisibilitySuppression);
        actions.Should().Contain(ClearanceAction.RemoveSpendabilityFlag);
        actions.Should().Contain(ClearanceAction.PostToCustomerLedger);
        actions.Should().Contain(ClearanceAction.SyncOutwardBalanceFeeds);
    }
}
