using System.ComponentModel.DataAnnotations;

namespace BRYAN.Module.Models;

/// <summary>Risk assessment request for B.R.Y.A.N. scoring.</summary>
public sealed record RiskAssessmentRequest
{
    [Required] public string RequestId { get; init; } = string.Empty;
    [Required] public string EntityId { get; init; } = string.Empty;
    [Required] public string EntityType { get; init; } = string.Empty; // PERSON, ENTITY, TRANSACTION, CORRIDOR, NATION
    [Required] public string RiskContext { get; init; } = string.Empty; // PAYMENT, KYC, SETTLEMENT, CREDIT, FRAUD
    public decimal? TransactionAmount { get; init; }
    public string? TransactionCurrency { get; init; }
    public string? CounterpartyId { get; init; }
    public string? Corridor { get; init; }
    public IDictionary<string, string> AdditionalFactors { get; init; } = new Dictionary<string, string>();
}

/// <summary>B.R.Y.A.N. risk score output.</summary>
public sealed record RiskScore
{
    public string RequestId { get; init; } = string.Empty;
    public string EntityId { get; init; } = string.Empty;
    public decimal Score { get; init; } // 0.00–100.00
    public string RiskBand { get; init; } = string.Empty; // LOW, MEDIUM, HIGH, CRITICAL, BLOCKED
    public string[] RiskFactors { get; init; } = Array.Empty<string>();
    public string Recommendation { get; init; } = string.Empty;
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset ScoredAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>Decision engine request — approve, reject, escalate.</summary>
public sealed record DecisionRequest
{
    [Required] public string DecisionId { get; init; } = string.Empty;
    [Required] public string SubjectType { get; init; } = string.Empty;
    [Required] public string SubjectId { get; init; } = string.Empty;
    [Required] public string ActionType { get; init; } = string.Empty; // PAYMENT_RELEASE, ACCOUNT_OPEN, SETTLEMENT_APPROVE, ONBOARD
    public decimal? RiskScore { get; init; }
    public string? RiskBand { get; init; }
    public IDictionary<string, string> Context { get; init; } = new Dictionary<string, string>();
}

/// <summary>B.R.Y.A.N. decision output.</summary>
public sealed record DecisionOutcome
{
    public string DecisionId { get; init; } = string.Empty;
    public string Outcome { get; init; } = string.Empty; // APPROVED, REJECTED, ESCALATED, DEFERRED
    public string Reason { get; init; } = string.Empty;
    public string[] RequiredActions { get; init; } = Array.Empty<string>();
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset DecidedAt { get; init; } = DateTimeOffset.UtcNow;
}

/// <summary>System intelligence query — ask B.R.Y.A.N. for operational recommendations.</summary>
public sealed record IntelligenceQuery
{
    [Required] public string QueryId { get; init; } = string.Empty;
    [Required] public string Domain { get; init; } = string.Empty; // SETTLEMENT, LIQUIDITY, COMPLIANCE, RISK, ROUTING
    [Required] public string Question { get; init; } = string.Empty;
    public IDictionary<string, string> DataContext { get; init; } = new Dictionary<string, string>();
}

/// <summary>B.R.Y.A.N. intelligence response.</summary>
public sealed record IntelligenceResponse
{
    public string QueryId { get; init; } = string.Empty;
    public string Domain { get; init; } = string.Empty;
    public string Analysis { get; init; } = string.Empty;
    public string[] Recommendations { get; init; } = Array.Empty<string>();
    public string Confidence { get; init; } = string.Empty; // HIGH, MEDIUM, LOW
    public string CorrelationId { get; init; } = string.Empty;
    public DateTimeOffset GeneratedAt { get; init; } = DateTimeOffset.UtcNow;
}
