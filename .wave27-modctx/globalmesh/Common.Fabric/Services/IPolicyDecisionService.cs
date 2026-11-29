namespace Common.Fabric.Services;

public enum UnifiedPolicyEffect
{
    Permit,
    Deny
}

public enum UnifiedPolicyOperator
{
    Equals,
    NotEquals,
    In,
    Exists
}

public sealed record UnifiedPolicyCondition
{
    public required string Attribute { get; init; }
    public required UnifiedPolicyOperator Operator { get; init; }
    public IReadOnlyList<string> Values { get; init; } = [];
}

public sealed record UnifiedPolicyObligation
{
    public required string Id { get; init; }
    public required string Type { get; init; }
    public IReadOnlyDictionary<string, string> Parameters { get; init; } = new Dictionary<string, string>();
}

public sealed record UnifiedPolicyRule
{
    public required string RuleId { get; init; }
    public required string PolicyId { get; init; }
    public required int PolicyVersion { get; init; }
    public required int Priority { get; init; }
    public required UnifiedPolicyEffect Effect { get; init; }
    public required IReadOnlyList<UnifiedPolicyCondition> Conditions { get; init; }
    public IReadOnlyList<UnifiedPolicyObligation> Obligations { get; init; } = [];
}

public sealed record UnifiedPolicyRequest
{
    public required string PolicyId { get; init; }
    public required int PolicyVersion { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required string SubjectKoreId { get; init; }
    public required string Action { get; init; }
    public required IReadOnlyDictionary<string, string> Attributes { get; init; }
}

public sealed record UnifiedPolicyRuleLineage
{
    public required string RuleId { get; init; }
    public required UnifiedPolicyEffect Effect { get; init; }
    public required bool Matched { get; init; }
    public required string RuleSha256 { get; init; }
}

public sealed record UnifiedPolicyDecision
{
    public required string EventType { get; init; }
    public required DateTime TimestampUtc { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required string PolicyId { get; init; }
    public required int PolicyVersion { get; init; }
    public required UnifiedPolicyEffect Effect { get; init; }
    public required string Reason { get; init; }
    public required bool IsSimulation { get; init; }
    public required string LineageSha256 { get; init; }
    public required IReadOnlyList<UnifiedPolicyRuleLineage> RuleLineage { get; init; }
    public required IReadOnlyList<UnifiedPolicyObligation> Obligations { get; init; }
}

public interface IPolicyRuleSource
{
    Task<IReadOnlyList<UnifiedPolicyRule>> GetRulesAsync(
        string policyId,
        int policyVersion,
        CancellationToken cancellationToken = default);
}

public interface IPolicyDecisionService
{
    Task<UnifiedPolicyDecision> EvaluateAsync(
        UnifiedPolicyRequest request,
        CancellationToken cancellationToken = default);

    Task<UnifiedPolicyDecision> SimulateAsync(
        UnifiedPolicyRequest request,
        CancellationToken cancellationToken = default);
}