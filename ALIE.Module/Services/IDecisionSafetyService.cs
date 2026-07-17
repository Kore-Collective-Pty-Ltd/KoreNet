using ALIE.Module.Models;

namespace ALIE.Module.Services;

public interface IDecisionSafetyService
{
    Task<SafetyValidationResult> ValidateDecisionAsync(LiquidityDecision decision, CancellationToken ct = default);
    Task<bool> CheckPolicyApprovalAsync(LiquidityDecision decision, CancellationToken ct = default);
    Task<bool> CheckRiskApprovalAsync(LiquidityDecision decision, CancellationToken ct = default);
    Task<bool> CheckConstraintValidationAsync(LiquidityDecision decision, CancellationToken ct = default);
    Task<bool> CheckApprovalRulesAsync(LiquidityDecision decision, CancellationToken ct = default);
}

public sealed class SafetyValidationResult
{
    public bool IsApproved { get; init; }
    public bool PolicyPassed { get; init; }
    public bool RiskPassed { get; init; }
    public bool ConstraintsPassed { get; init; }
    public bool ApprovalRulesPassed { get; init; }
    public List<string> Violations { get; init; } = new();
    public string Signature { get; init; } = string.Empty;
    public DateTime ValidatedAt { get; init; } = DateTime.UtcNow;
}
