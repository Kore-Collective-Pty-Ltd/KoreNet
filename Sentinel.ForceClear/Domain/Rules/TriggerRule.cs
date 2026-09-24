using System;
using Sentinel.ForceClear.Domain.Models;

namespace Sentinel.ForceClear.Domain.Rules;

/// <summary>
/// Base class for trigger detection rules
/// </summary>
public abstract class TriggerRule
{
    public abstract string RuleId { get; }
    public abstract string RuleName { get; }
    public abstract ClassificationType Classification { get; }

    /// <summary>
    /// Evaluate if this rule is triggered for the given event
    /// </summary>
    public abstract bool Evaluate(FundEvent fundEvent, TuningPack tuningPack);

    /// <summary>
    /// Get required clearance actions when this rule is triggered
    /// </summary>
    public abstract ClearanceAction[] GetRequiredActions();
}

/// <summary>
/// Rule 1: Internal receipt without posting beyond postRunGraceMinutes
/// </summary>
public class InternalReceiptNoPostingRule : TriggerRule
{
    public override string RuleId => "RULE_001";
    public override string RuleName => "internal-receipt-no-posting";
    public override ClassificationType Classification => ClassificationType.UnjustifiedPostingDelay;

    public override bool Evaluate(FundEvent fundEvent, TuningPack tuningPack)
    {
        if (!fundEvent.InternalLedgerRecognition)
            return false;

        if (fundEvent.Posted)
            return false;

        if (!fundEvent.InternalRecognitionTime.HasValue)
            return false;

        var elapsed = DateTime.UtcNow - fundEvent.InternalRecognitionTime.Value;
        return elapsed.TotalMinutes > tuningPack.PostRunGraceMinutes;
    }

    public override ClearanceAction[] GetRequiredActions() => new[]
    {
        ClearanceAction.RemovePostingBlock,
        ClearanceAction.PostToCustomerLedger,
        ClearanceAction.SyncOutwardBalanceFeeds
    };
}

/// <summary>
/// Rule 2: Visibility suppression where internal != customer visible beyond visibilityMismatchMinutes
/// </summary>
public class VisibilitySuppressionRule : TriggerRule
{
    public override string RuleId => "RULE_002";
    public override string RuleName => "visibility-suppression";
    public override ClassificationType Classification => ClassificationType.LedgerSuppression;

    public override bool Evaluate(FundEvent fundEvent, TuningPack tuningPack)
    {
        if (!fundEvent.InternalLedgerRecognition)
            return false;

        if (fundEvent.CustomerVisible)
            return false;

        if (!fundEvent.InternalRecognitionTime.HasValue)
            return false;

        var elapsed = DateTime.UtcNow - fundEvent.InternalRecognitionTime.Value;
        return elapsed.TotalMinutes > tuningPack.VisibilityMismatchMinutes;
    }

    public override ClearanceAction[] GetRequiredActions() => new[]
    {
        ClearanceAction.RemoveVisibilitySuppression,
        ClearanceAction.PostToCustomerLedger,
        ClearanceAction.SyncOutwardBalanceFeeds
    };
}

/// <summary>
/// Rule 3: Trust account impairment - accountType LAWYER_TRUST/IOLTA and restrictionFlag true beyond trustImpairmentMaxMinutes
/// </summary>
public class TrustAccountImpairmentRule : TriggerRule
{
    public override string RuleId => "RULE_003";
    public override string RuleName => "trust-account-impairment";
    public override ClassificationType Classification => ClassificationType.UnlawfulTrustImpairment;

    public override bool Evaluate(FundEvent fundEvent, TuningPack tuningPack)
    {
        if (fundEvent.AccountType != AccountType.LawyerTrust && fundEvent.AccountType != AccountType.Iolta)
            return false;

        if (!fundEvent.RestrictionFlag)
            return false;

        if (!fundEvent.InternalRecognitionTime.HasValue)
            return false;

        var elapsed = DateTime.UtcNow - fundEvent.InternalRecognitionTime.Value;
        return elapsed.TotalMinutes > tuningPack.TrustImpairmentMaxMinutes;
    }

    public override ClearanceAction[] GetRequiredActions() => new[]
    {
        ClearanceAction.RemovePostingBlock,
        ClearanceAction.RemoveVisibilitySuppression,
        ClearanceAction.RemoveSpendabilityFlag,
        ClearanceAction.PostToCustomerLedger,
        ClearanceAction.SyncOutwardBalanceFeeds
    };
}

/// <summary>
/// Rule 4: Blanket restriction - restrictionAppliedAcrossUnrelatedAccounts>=2 OR restrictionAppliedAcrossCustodians>=2
/// </summary>
public class BlanketRestrictionRule : TriggerRule
{
    public override string RuleId => "RULE_004";
    public override string RuleName => "blanket-restriction";
    public override ClassificationType Classification => ClassificationType.BlanketAccountFlag;

    public override bool Evaluate(FundEvent fundEvent, TuningPack tuningPack)
    {
        return fundEvent.RestrictionAppliedAcrossUnrelatedAccounts >= 2 ||
               fundEvent.RestrictionAppliedAcrossCustodians >= 2;
    }

    public override ClearanceAction[] GetRequiredActions() => new[]
    {
        ClearanceAction.RemovePostingBlock,
        ClearanceAction.RemoveVisibilitySuppression,
        ClearanceAction.RemoveSpendabilityFlag,
        ClearanceAction.PostToCustomerLedger,
        ClearanceAction.SyncOutwardBalanceFeeds
    };
}

/// <summary>
/// Rule 5: Under-review stall - status in FOR_REVIEW/FORENSICS/COMPLIANCE_HOLD/ENHANCED_DD AND legalBasisDocumented=false beyond complianceHoldMaxMinutes
/// </summary>
public class UnderReviewStallRule : TriggerRule
{
    public override string RuleId => "RULE_005";
    public override string RuleName => "under-review-stall";
    public override ClassificationType Classification => ClassificationType.ReviewStallNoBasis;

    private static readonly string[] ReviewStatuses = new[]
    {
        "FOR_REVIEW",
        "FORENSICS",
        "COMPLIANCE_HOLD",
        "ENHANCED_DD"
    };

    public override bool Evaluate(FundEvent fundEvent, TuningPack tuningPack)
    {
        if (!ReviewStatuses.Contains(fundEvent.Status, StringComparer.OrdinalIgnoreCase))
            return false;

        if (fundEvent.LegalBasisDocumented)
            return false;

        if (!fundEvent.InternalRecognitionTime.HasValue)
            return false;

        var elapsed = DateTime.UtcNow - fundEvent.InternalRecognitionTime.Value;
        return elapsed.TotalMinutes > tuningPack.ComplianceHoldMaxMinutes;
    }

    public override ClearanceAction[] GetRequiredActions() => new[]
    {
        ClearanceAction.RemovePostingBlock,
        ClearanceAction.RemoveVisibilitySuppression,
        ClearanceAction.RemoveSpendabilityFlag,
        ClearanceAction.PostToCustomerLedger,
        ClearanceAction.SyncOutwardBalanceFeeds
    };
}

/// <summary>
/// Rule engine that evaluates all trigger rules
/// </summary>
public class RuleEngine
{
    private readonly List<TriggerRule> _rules;

    public RuleEngine()
    {
        _rules = new List<TriggerRule>
        {
            new InternalReceiptNoPostingRule(),
            new VisibilitySuppressionRule(),
            new TrustAccountImpairmentRule(),
            new BlanketRestrictionRule(),
            new UnderReviewStallRule()
        };
    }

    /// <summary>
    /// Evaluate all rules against a fund event
    /// </summary>
    public RuleEvaluationResult Evaluate(FundEvent fundEvent, TuningPack tuningPack)
    {
        var result = new RuleEvaluationResult
        {
            EventId = fundEvent.EventId
        };

        // Presumption: if internalLedgerRecognition==true then fundStatus=RECEIVED
        result.FundStatus = fundEvent.InternalLedgerRecognition ? FundStatus.Received : FundStatus.NotReceived;

        foreach (var rule in _rules)
        {
            if (rule.Evaluate(fundEvent, tuningPack))
            {
                result.TriggeredRules.Add(rule.RuleId);
                result.Classifications.Add(rule.Classification);
                
                foreach (var action in rule.GetRequiredActions())
                {
                    if (!result.RequiredActions.Contains(action))
                    {
                        result.RequiredActions.Add(action);
                    }
                }
            }
        }

        // Determine primary classification (most severe)
        if (result.Classifications.Contains(ClassificationType.UnlawfulTrustImpairment))
            result.PrimaryClassification = ClassificationType.UnlawfulTrustImpairment;
        else if (result.Classifications.Contains(ClassificationType.BlanketAccountFlag))
            result.PrimaryClassification = ClassificationType.BlanketAccountFlag;
        else if (result.Classifications.Contains(ClassificationType.UnjustifiedPostingDelay))
            result.PrimaryClassification = ClassificationType.UnjustifiedPostingDelay;
        else if (result.Classifications.Contains(ClassificationType.LedgerSuppression))
            result.PrimaryClassification = ClassificationType.LedgerSuppression;
        else if (result.Classifications.Contains(ClassificationType.ReviewStallNoBasis))
            result.PrimaryClassification = ClassificationType.ReviewStallNoBasis;
        else
            result.PrimaryClassification = ClassificationType.Unspecified;

        return result;
    }
}

/// <summary>
/// Result of rule evaluation
/// </summary>
public class RuleEvaluationResult
{
    public string EventId { get; set; } = string.Empty;
    public FundStatus FundStatus { get; set; }
    public ClassificationType PrimaryClassification { get; set; }
    public List<ClassificationType> Classifications { get; set; } = new();
    public List<string> TriggeredRules { get; set; } = new();
    public List<ClearanceAction> RequiredActions { get; set; } = new();

    public bool HasTriggeredRules => TriggeredRules.Count > 0;
}
