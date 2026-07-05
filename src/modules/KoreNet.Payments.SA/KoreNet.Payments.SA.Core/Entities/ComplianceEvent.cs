using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.Events;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.Payments.SA.Core.Entities;

public sealed class ComplianceEvent : AppendOnlyEntity
{
    public Guid TransactionId { get; private set; }
    public ComplianceEventType EventType { get; private set; }
    public ComplianceOutcome Outcome { get; private set; }
    public string? RuleId { get; private set; }
    public string? RuleName { get; private set; }
    public string? Details { get; private set; }
    public string? RiskScore { get; private set; }
    public string? ScreeningProvider { get; private set; }
    public string? ScreeningReference { get; private set; }
    public string? JurisdictionCode { get; private set; }
    public string? RegulatorCode { get; private set; }
    public string? ReviewedBy { get; private set; }
    public DateTime? ReviewedAt { get; private set; }
    public string? OverrideReason { get; private set; }
    public bool RequiresEscalation { get; private set; }
    public int? EscalationTier { get; private set; }

    private ComplianceEvent() { }

    public static ComplianceEvent Record(
        Guid tenantId,
        Guid transactionId,
        ComplianceEventType eventType,
        ComplianceOutcome outcome,
        string? ruleId = null,
        string? ruleName = null,
        string? details = null,
        string? riskScore = null,
        string? screeningProvider = null,
        string? screeningReference = null,
        string? jurisdictionCode = null,
        string? regulatorCode = null,
        string actor = "system")
    {
        var complianceEvent = new ComplianceEvent
        {
            TransactionId = transactionId,
            EventType = eventType,
            Outcome = outcome,
            RuleId = ruleId,
            RuleName = ruleName,
            Details = details,
            RiskScore = riskScore,
            ScreeningProvider = screeningProvider,
            ScreeningReference = screeningReference,
            JurisdictionCode = jurisdictionCode,
            RegulatorCode = regulatorCode,
            RequiresEscalation = outcome == ComplianceOutcome.Escalated,
            EscalationTier = outcome == ComplianceOutcome.Escalated ? 3 : null
        };

        complianceEvent.SetTenant(tenantId);
        complianceEvent.SetCreatedBy(actor);
        return complianceEvent;
    }

    public static ComplianceEvent RecordReview(
        Guid tenantId,
        Guid transactionId,
        ComplianceOutcome outcome,
        string reviewedBy,
        string? overrideReason = null,
        string? details = null)
    {
        var complianceEvent = new ComplianceEvent
        {
            TransactionId = transactionId,
            EventType = outcome == ComplianceOutcome.Passed ? ComplianceEventType.Approved : ComplianceEventType.Rejected,
            Outcome = outcome,
            Details = details,
            ReviewedBy = reviewedBy,
            ReviewedAt = DateTime.UtcNow,
            OverrideReason = overrideReason,
            RequiresEscalation = false
        };

        complianceEvent.SetTenant(tenantId);
        complianceEvent.SetCreatedBy(reviewedBy);
        return complianceEvent;
    }
}
