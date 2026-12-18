using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.Platform.Contracts;

namespace KoreNet.Platform.Governance;

/// <summary>
/// Policy-driven governance engine implementing, in order: tenant enforcement, lifecycle
/// gating, RBAC permission checks, ABAC attribute constraints, rate limiting, cost limits,
/// explicit approval flags, and risk-based approval. Fail-closed: any unmet hard policy
/// yields <see cref="GovernanceEffect.Deny"/>.
/// </summary>
public sealed class PolicyGovernanceEngine : IGovernanceEngine
{
    private readonly RateLimiter _rateLimiter;
    private readonly IOptionsMonitor<GovernanceOptions> _options;
    private readonly ILogger<PolicyGovernanceEngine> _logger;

    public PolicyGovernanceEngine(
        RateLimiter rateLimiter,
        IOptionsMonitor<GovernanceOptions> options,
        ILogger<PolicyGovernanceEngine> logger)
    {
        _rateLimiter = rateLimiter;
        _options = options;
        _logger = logger;
    }

    /// <inheritdoc />
    public GovernanceDecision Evaluate(GovernanceRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        var opts = _options.CurrentValue;
        var tool = request.Tool;
        var principal = request.Context.Principal;
        var reasons = new List<string>();

        // 1. Tenant enforcement.
        if (tool.Tenants.Count > 0)
        {
            var tenant = request.Context.TenantId ?? principal.TenantId;
            if (tenant is null || !tool.Tenants.Contains(tenant))
                return Deny("tenant-enforcement", $"tool is not assigned to tenant '{tenant ?? "(none)"}'", 100);
        }

        // 2. Lifecycle / feature-flag gating.
        if (!tool.IsServable(request.Context.TenantId ?? principal.TenantId, principal.AgentId))
            return Deny("lifecycle", $"tool is not servable (lifecycle={tool.Lifecycle}, feature={tool.FeatureEnabled})", 100);

        // 3. RBAC — every required permission must be granted.
        foreach (var perm in tool.Metadata.Permissions)
        {
            if (!principal.Permissions.Contains(perm))
                return Deny("rbac", $"missing required permission '{perm}'", 90);
        }

        // 4. ABAC — every attribute constraint must match the principal's attributes.
        foreach (var (attr, required) in tool.Metadata.Attributes)
        {
            if (!principal.Attributes.TryGetValue(attr, out var actual) ||
                !string.Equals(actual, required, StringComparison.OrdinalIgnoreCase))
            {
                return Deny("abac", $"attribute '{attr}' must equal '{required}'", 85);
            }
        }

        // 5. Rate limiting.
        var rateKey = $"{principal.Id}::{tool.Tool}";
        if (!_rateLimiter.TryAcquire(rateKey, opts.RateLimitPerWindow, opts.RateLimitWindow))
            return Deny("rate-limit", "per-principal rate limit exceeded", 60);

        // 6. Cost hard cap.
        var cost = request.EstimatedCost ?? tool.Metadata.Cost;
        if (opts.HardCostCap > 0 && cost > opts.HardCostCap)
            return Deny("cost-cap", $"cost {cost} exceeds hard cap {opts.HardCostCap}", 80);

        // Compute a risk score used both for approval routing and observability.
        var risk = ComputeRisk(tool, cost);

        // 7. Explicit approval requirement.
        if (tool.Metadata.RequiresApproval)
            return RequireApproval("requires-approval-flag", "tool is marked requiresApproval", risk);

        // 8. Cost-based approval.
        if (opts.MaxCostPerCallBeforeApproval > 0 && cost > opts.MaxCostPerCallBeforeApproval)
            return RequireApproval("cost-approval", $"cost {cost} exceeds approval threshold {opts.MaxCostPerCallBeforeApproval}", risk);

        // 9. Risk-based approval.
        if (risk >= opts.ApprovalRiskThreshold)
            return RequireApproval("risk-approval", $"risk score {risk:0.#} at/above threshold {opts.ApprovalRiskThreshold}", risk);

        _logger.LogDebug(
            "governance.allow tool={Tool} risk={Risk} correlationId={CorrelationId}",
            tool.Tool, risk, request.Context.CorrelationId);

        return new GovernanceDecision
        {
            Effect = GovernanceEffect.Allow,
            RiskScore = risk,
            Reasons = reasons.Count == 0 ? new[] { "all policies passed" } : reasons,
        };
    }

    private static double ComputeRisk(ToolDescriptor tool, decimal cost)
    {
        double risk = 0;
        risk += Math.Min(40, tool.Metadata.Permissions.Count * 10);      // privilege surface
        risk += tool.Channel == ReleaseChannel.Preview ? 20 : 0;         // unproven channel
        risk += tool.Metadata.SupportsStreaming ? 5 : 0;                 // long-lived surface
        risk += cost > 0 ? Math.Min(35, (double)cost) : 0;               // economic exposure
        risk += tool.Metadata.RequiresApproval ? 15 : 0;                 // author-declared sensitivity
        return Math.Clamp(risk, 0, 100);
    }

    private GovernanceDecision Deny(string policy, string reason, double risk)
    {
        _logger.LogWarning("governance.deny policy={Policy} reason={Reason}", policy, reason);
        return new GovernanceDecision
        {
            Effect = GovernanceEffect.Deny,
            RiskScore = risk,
            DecidingPolicy = policy,
            Reasons = new[] { reason },
        };
    }

    private static GovernanceDecision RequireApproval(string policy, string reason, double risk) => new()
    {
        Effect = GovernanceEffect.RequireApproval,
        RiskScore = risk,
        DecidingPolicy = policy,
        Reasons = new[] { reason },
    };
}
