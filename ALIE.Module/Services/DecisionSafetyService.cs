using System.Security.Cryptography;
using System.Text;
using ALIE.Module.Models;
using Common.Fabric.Audit;

namespace ALIE.Module.Services;

public sealed class DecisionSafetyService : IDecisionSafetyService
{
    private readonly ILogger<DecisionSafetyService> _logger;
    private readonly IAuditTrail _auditTrail;

    private static readonly HashSet<DecisionType> HighRiskDecisions = new()
    {
        DecisionType.RequestLiquidityInjection,
        DecisionType.AdjustCollateral,
        DecisionType.DowngradeAssetTier
    };

    private static readonly HashSet<DecisionType> ProhibitedAutoDecisions = new()
    {
        DecisionType.FreezeAsset,
        DecisionType.InitiateDissolutionReview,
        DecisionType.ActivateEmergencyProtocol
    };

    public DecisionSafetyService(
        ILogger<DecisionSafetyService> logger,
        IAuditTrail auditTrail)
    {
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public async Task<SafetyValidationResult> ValidateDecisionAsync(
        LiquidityDecision decision, CancellationToken ct = default)
    {
        var policyPassed = await CheckPolicyApprovalAsync(decision, ct);
        var riskPassed = await CheckRiskApprovalAsync(decision, ct);
        var constraintsPassed = await CheckConstraintValidationAsync(decision, ct);
        var approvalRulesPassed = await CheckApprovalRulesAsync(decision, ct);

        var violations = new List<string>();
        if (!policyPassed) violations.Add("Policy validation failed");
        if (!riskPassed) violations.Add("Risk assessment exceeded threshold");
        if (!constraintsPassed) violations.Add("Constraint validation failed");
        if (!approvalRulesPassed) violations.Add("Approval rules not satisfied");

        var isApproved = policyPassed && riskPassed && constraintsPassed && approvalRulesPassed;

        var payload = $"{decision.DecisionId}:{isApproved}:{DateTime.UtcNow:O}";
        var hash = SHA256.HashData(Encoding.UTF8.GetBytes(payload));
        var signature = Convert.ToHexStringLower(hash);

        var result = new SafetyValidationResult
        {
            IsApproved = isApproved,
            PolicyPassed = policyPassed,
            RiskPassed = riskPassed,
            ConstraintsPassed = constraintsPassed,
            ApprovalRulesPassed = approvalRulesPassed,
            Violations = violations,
            Signature = signature
        };

        await _auditTrail.LogAsync("ALIE.DecisionSafetyValidation", new
        {
            decisionId = decision.DecisionId,
            decisionType = decision.Type.ToString(),
            isApproved,
            policyPassed,
            riskPassed,
            constraintsPassed,
            approvalRulesPassed,
            violationCount = violations.Count,
            signature
        });

        if (!isApproved)
        {
            _logger.LogWarning("Decision {DecisionId} REJECTED: {Violations}",
                decision.DecisionId, string.Join("; ", violations));
        }
        else
        {
            _logger.LogInformation("Decision {DecisionId} APPROVED by safety system", decision.DecisionId);
        }

        return result;
    }

    public Task<bool> CheckPolicyApprovalAsync(LiquidityDecision decision, CancellationToken ct = default)
    {
        if (ProhibitedAutoDecisions.Contains(decision.Type))
        {
            _logger.LogWarning("Decision type {Type} requires manual authorization", decision.Type);
            return Task.FromResult(false);
        }

        var approved = decision.ConfidenceScore >= 0.6m;
        return Task.FromResult(approved);
    }

    public Task<bool> CheckRiskApprovalAsync(LiquidityDecision decision, CancellationToken ct = default)
    {
        if (HighRiskDecisions.Contains(decision.Type))
        {
            var approved = decision.ConfidenceScore >= 0.8m;
            return Task.FromResult(approved);
        }

        return Task.FromResult(true);
    }

    public Task<bool> CheckConstraintValidationAsync(LiquidityDecision decision, CancellationToken ct = default)
    {
        if (string.IsNullOrEmpty(decision.AssetId))
            return Task.FromResult(false);

        if (string.IsNullOrEmpty(decision.Rationale))
            return Task.FromResult(false);

        return Task.FromResult(true);
    }

    public Task<bool> CheckApprovalRulesAsync(LiquidityDecision decision, CancellationToken ct = default)
    {
        var requiresManualApproval = ProhibitedAutoDecisions.Contains(decision.Type);
        if (requiresManualApproval && string.IsNullOrEmpty(decision.ApprovalChain))
            return Task.FromResult(false);

        return Task.FromResult(true);
    }
}
