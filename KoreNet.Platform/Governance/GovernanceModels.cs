using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.Governance;

/// <summary>The verdict of a governance evaluation.</summary>
public enum GovernanceEffect
{
    /// <summary>Execution may proceed.</summary>
    Allow,
    /// <summary>Execution is blocked.</summary>
    Deny,
    /// <summary>Execution requires an approval before proceeding.</summary>
    RequireApproval,
}

/// <summary>Tunable governance thresholds (bind from configuration; never hardcode limits in tools).</summary>
public sealed class GovernanceOptions
{
    /// <summary>Maximum cost permitted for a single call before approval is required. 0 = no cost gate.</summary>
    public decimal MaxCostPerCallBeforeApproval { get; set; } = 0m;

    /// <summary>Cost above which execution is denied outright. 0 = no hard cap.</summary>
    public decimal HardCostCap { get; set; } = 0m;

    /// <summary>Risk score (0-100) at or above which approval is required.</summary>
    public double ApprovalRiskThreshold { get; set; } = 75d;

    /// <summary>Per-(principal,tool) request limit within <see cref="RateLimitWindow"/>. 0 = unlimited.</summary>
    public int RateLimitPerWindow { get; set; } = 0;

    public TimeSpan RateLimitWindow { get; set; } = TimeSpan.FromMinutes(1);
}

/// <summary>Input to a governance evaluation.</summary>
public sealed class GovernanceRequest
{
    public required ToolDescriptor Tool { get; init; }
    public required CorrelationContext Context { get; init; }

    /// <summary>Estimated cost of this specific call (falls back to the tool's declared cost).</summary>
    public decimal? EstimatedCost { get; init; }
}

/// <summary>The outcome of a governance evaluation, including a risk score and reasons.</summary>
public sealed class GovernanceDecision
{
    public required GovernanceEffect Effect { get; init; }
    public required double RiskScore { get; init; }
    public IReadOnlyList<string> Reasons { get; init; } = Array.Empty<string>();

    /// <summary>The specific policy that produced a Deny / RequireApproval, if any.</summary>
    public string? DecidingPolicy { get; init; }

    public bool IsAllowed => Effect == GovernanceEffect.Allow;
}

/// <summary>
/// Centralized governance engine. All tool execution passes through here. Tools contain no
/// governance logic themselves — orchestrators and the platform decide; tools only perform work.
/// </summary>
public interface IGovernanceEngine
{
    /// <summary>Evaluates whether the request may proceed, requires approval, or is denied.</summary>
    GovernanceDecision Evaluate(GovernanceRequest request);
}
