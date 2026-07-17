using System.Text.Json;
using GSSC.Module.Data;
using GSSC.Module.Entities;
using GSSC.Module.Models;
using Microsoft.EntityFrameworkCore;

namespace GSSC.Module.Services;

public sealed class DecisionEngineService : IDecisionEngineService
{
    private readonly GSSCDbContext _db;
    private readonly ISRIComputationService _sri;
    private readonly IModeTransitionService _mode;
    private readonly IEvidencePacketService _evidence;
    private readonly ISimulationContext _simCtx;
    private readonly ILogger<DecisionEngineService> _logger;

    private static readonly List<InterventionPolicyEntry> PolicyMatrix = new()
    {
        new("moderate_congestion", "ELEVATED", new() { "reroute", "warn", "recommend" }, "Moderate congestion detected - recommend rerouting"),
        new("multi_rail_outage", "HIGH", new() { "throttle", "failover", "pause_go_live" }, "Multiple rail outage - activate failover"),
        new("supply_drift_redemption_spike", "CRITICAL", new() { "freeze_transfers", "force_audit" }, "Supply drift with redemption spike - freeze transfers (policy-gated)"),
        new("identity_compromise", "HIGH", new() { "lock_privileged_ops", "step_up_auth" }, "Identity compromise detected - lock privileged operations"),
        new("identity_compromise_critical", "CRITICAL", new() { "lock_privileged_ops", "step_up_auth", "temporary_downgrade" }, "Critical identity compromise - full lockdown"),
        new("sovereign_conflict", "NORMAL", new() { "deny", "report", "escalate" }, "Sovereign constraint violation - deny and report"),
        new("liquidity_crisis", "HIGH", new() { "recommend_injection", "reroute_flows", "throttle_drains" }, "Liquidity crisis - recommend injection routes"),
        new("liquidity_crisis_critical", "CRITICAL", new() { "recommend_injection", "reroute_flows", "throttle_drains", "trigger_treasury_review" }, "Critical liquidity crisis - trigger treasury review"),
        new("settlement_gridlock", "HIGH", new() { "shift_routes", "enable_fallback", "throttle_non_critical" }, "Settlement gridlock - shift routes and enable fallback"),
        new("asset_integrity_breach", "HIGH", new() { "pause_transfers", "demand_attestation" }, "Asset integrity breach - pause transfers"),
        new("asset_integrity_critical", "CRITICAL", new() { "freeze_operations", "trigger_audit_review" }, "Critical asset integrity - freeze operations"),
        new("onboarding_stress", "HIGH", new() { "pause_go_live", "require_additional_approvals", "reduce_capability_grants" }, "Onboarding stress during high risk - pause go-live"),
        new("cross_border_violation", "NORMAL", new() { "block_via_policy", "alert_sovereign_governance", "generate_evidence" }, "Cross-border violation attempt - block and alert")
    };

    public DecisionEngineService(
        GSSCDbContext db,
        ISRIComputationService sri,
        IModeTransitionService mode,
        IEvidencePacketService evidence,
        ISimulationContext simCtx,
        ILogger<DecisionEngineService> logger)
    {
        _db = db;
        _sri = sri;
        _mode = mode;
        _evidence = evidence;
        _simCtx = simCtx;
        _logger = logger;
    }

    public async Task<List<DecisionRecord>> EvaluateControlLoopsAsync()
    {
        var decisions = new List<DecisionRecord>();
        var currentSRI = await _sri.GetLatestSRIAsync();
        var currentMode = await _mode.GetCurrentModeAsync();
        var sri = currentSRI?.OverallScore ?? 0;
        var modeStr = currentMode.Mode;

        var windowStart = DateTime.UtcNow.AddMinutes(-15);
        var isSimulation = _simCtx.IsSimulation;
        var recentSignals = await _db.SystemicSignals
            .Where(s => s.Timestamp >= windowStart && !s.Deduplicated && s.IsSimulation == isSimulation)
            .ToListAsync();

        decisions.AddRange(await EvaluateLiquidityStabilityAsync(recentSignals, sri, modeStr));
        decisions.AddRange(await EvaluateSettlementCongestionAsync(recentSignals, sri, modeStr));
        decisions.AddRange(await EvaluateAssetIntegrityAsync(recentSignals, sri, modeStr));
        decisions.AddRange(await EvaluateIdentityPrivilegeAsync(recentSignals, sri, modeStr));
        decisions.AddRange(await EvaluateOnboardingRiskAsync(recentSignals, sri, modeStr));
        decisions.AddRange(await EvaluateSovereignConstraintAsync(recentSignals, sri, modeStr));

        return decisions;
    }

    public async Task<DecisionRecord?> GetDecisionAsync(string decisionId)
    {
        var decision = await _db.SystemicDecisions
            .FirstOrDefaultAsync(d => d.DecisionId == decisionId);
        return decision is null ? null : MapToRecord(decision);
    }

    public async Task<List<DecisionRecord>> GetPendingDecisionsAsync()
    {
        var decisions = await _db.SystemicDecisions
            .Where(d => (d.Status == "PENDING" || d.Status == "POLICY_CHECK") && !d.IsSimulation)
            .OrderByDescending(d => d.CreatedAt)
            .ToListAsync();
        return decisions.Select(MapToRecord).ToList();
    }

    public async Task<DecisionRecord> ApproveDecisionAsync(string decisionId)
    {
        var decision = await _db.SystemicDecisions.FirstAsync(d => d.DecisionId == decisionId);
        decision.Status = "APPROVED";
        decision.PolicyApproved = true;
        await _db.SaveChangesAsync();
        return MapToRecord(decision);
    }

    public async Task<DecisionRecord> RejectDecisionAsync(string decisionId, string reason)
    {
        var decision = await _db.SystemicDecisions.FirstAsync(d => d.DecisionId == decisionId);
        decision.Status = "REJECTED";
        decision.Reasoning = $"{decision.Reasoning} | REJECTED: {reason}";
        await _db.SaveChangesAsync();
        return MapToRecord(decision);
    }

    public Task<List<InterventionPolicyEntry>> GetInterventionPolicyMatrixAsync() =>
        Task.FromResult(PolicyMatrix);

    private async Task<List<DecisionRecord>> EvaluateLiquidityStabilityAsync(List<SystemicSignal> signals, double sri, string mode)
    {
        var decisions = new List<DecisionRecord>();
        var liquiditySignals = signals.Where(s =>
            s.Category == nameof(SignalCategory.LiquidityHealth) ||
            s.Category == nameof(SignalCategory.RedemptionPressure)).ToList();

        if (liquiditySignals.Count == 0) return decisions;

        var avgValue = liquiditySignals.Average(s => s.Value);
        var criticalCount = liquiditySignals.Count(s => s.Severity is "HIGH" or "CRITICAL");

        if (criticalCount >= 3 || avgValue > 70)
        {
            var condition = criticalCount >= 5 ? "liquidity_crisis_critical" : "liquidity_crisis";
            var policy = PolicyMatrix.First(p => p.Condition == condition);
            var decision = await CreateDecisionAsync(
                "LIQUIDITY_INTERVENTION",
                nameof(ControlLoop.LiquidityStability),
                liquiditySignals.Select(s => s.SignalId).ToList(),
                condition,
                policy.AllowedActionTypes,
                $"Detected {criticalCount} critical liquidity signals, avg value={avgValue:F2}",
                mode, sri);
            decisions.Add(decision);
        }

        return decisions;
    }

    private async Task<List<DecisionRecord>> EvaluateSettlementCongestionAsync(List<SystemicSignal> signals, double sri, string mode)
    {
        var decisions = new List<DecisionRecord>();
        var congestionSignals = signals.Where(s =>
            s.Category == nameof(SignalCategory.SettlementCongestion) ||
            s.Category == nameof(SignalCategory.RailReliability)).ToList();

        if (congestionSignals.Count == 0) return decisions;

        var failureSignals = congestionSignals.Where(s => s.SignalType.Contains("failure") || s.SignalType.Contains("outage")).ToList();
        var highLatencySignals = congestionSignals.Where(s => s.Value > 60).ToList();

        if (failureSignals.Count >= 2)
        {
            var decision = await CreateDecisionAsync(
                "SETTLEMENT_INTERVENTION",
                nameof(ControlLoop.SettlementCongestion),
                congestionSignals.Select(s => s.SignalId).ToList(),
                "multi_rail_outage",
                new() { "throttle", "failover", "pause_go_live" },
                $"Detected {failureSignals.Count} rail failures, {highLatencySignals.Count} high latency signals",
                mode, sri);
            decisions.Add(decision);
        }
        else if (highLatencySignals.Count >= 3)
        {
            var decision = await CreateDecisionAsync(
                "CONGESTION_MITIGATION",
                nameof(ControlLoop.SettlementCongestion),
                congestionSignals.Select(s => s.SignalId).ToList(),
                "moderate_congestion",
                new() { "reroute", "warn", "recommend" },
                $"Congestion detected: {highLatencySignals.Count} high-latency signals",
                mode, sri);
            decisions.Add(decision);
        }

        return decisions;
    }

    private async Task<List<DecisionRecord>> EvaluateAssetIntegrityAsync(List<SystemicSignal> signals, double sri, string mode)
    {
        var decisions = new List<DecisionRecord>();
        var integritySignals = signals.Where(s =>
            s.Category == nameof(SignalCategory.AssetRisk) ||
            s.Category == nameof(SignalCategory.ReconciliationDrift)).ToList();

        if (integritySignals.Count == 0) return decisions;

        var driftSignals = integritySignals.Where(s => s.SignalType.Contains("drift") || s.Value > 50).ToList();
        var criticalCount = integritySignals.Count(s => s.Severity is "HIGH" or "CRITICAL");

        if (criticalCount >= 3)
        {
            var condition = sri > 75 ? "asset_integrity_critical" : "asset_integrity_breach";
            var policy = PolicyMatrix.First(p => p.Condition == condition);
            var decision = await CreateDecisionAsync(
                "ASSET_INTEGRITY_ACTION",
                nameof(ControlLoop.AssetIntegrity),
                integritySignals.Select(s => s.SignalId).ToList(),
                condition,
                policy.AllowedActionTypes,
                $"Asset integrity breach: {criticalCount} critical signals, {driftSignals.Count} drift signals",
                mode, sri);
            decisions.Add(decision);
        }

        return decisions;
    }

    private async Task<List<DecisionRecord>> EvaluateIdentityPrivilegeAsync(List<SystemicSignal> signals, double sri, string mode)
    {
        var decisions = new List<DecisionRecord>();
        var identitySignals = signals.Where(s =>
            s.Category == nameof(SignalCategory.IdentityAnomaly)).ToList();

        if (identitySignals.Count == 0) return decisions;

        var criticalCount = identitySignals.Count(s => s.Severity is "HIGH" or "CRITICAL");

        if (criticalCount >= 2)
        {
            var condition = sri > 75 ? "identity_compromise_critical" : "identity_compromise";
            var policy = PolicyMatrix.First(p => p.Condition == condition);
            var decision = await CreateDecisionAsync(
                "IDENTITY_LOCKDOWN",
                nameof(ControlLoop.IdentityPrivilege),
                identitySignals.Select(s => s.SignalId).ToList(),
                condition,
                policy.AllowedActionTypes,
                $"Identity compromise: {criticalCount} critical identity anomaly signals",
                mode, sri);
            decisions.Add(decision);
        }

        return decisions;
    }

    private async Task<List<DecisionRecord>> EvaluateOnboardingRiskAsync(List<SystemicSignal> signals, double sri, string mode)
    {
        var decisions = new List<DecisionRecord>();
        var onboardingSignals = signals.Where(s =>
            s.Category == nameof(SignalCategory.OnboardingPressure)).ToList();

        if (onboardingSignals.Count == 0) return decisions;

        if (sri > 55 && onboardingSignals.Count >= 2)
        {
            var decision = await CreateDecisionAsync(
                "ONBOARDING_GATE",
                nameof(ControlLoop.OnboardingRisk),
                onboardingSignals.Select(s => s.SignalId).ToList(),
                "onboarding_stress",
                new() { "pause_go_live", "require_additional_approvals", "reduce_capability_grants" },
                $"High systemic risk (SRI={sri:F2}) with {onboardingSignals.Count} onboarding pressure signals",
                mode, sri);
            decisions.Add(decision);
        }

        return decisions;
    }

    private async Task<List<DecisionRecord>> EvaluateSovereignConstraintAsync(List<SystemicSignal> signals, double sri, string mode)
    {
        var decisions = new List<DecisionRecord>();
        var sovereignSignals = signals.Where(s =>
            s.Category == nameof(SignalCategory.SovereignConstraint)).ToList();

        if (sovereignSignals.Count == 0) return decisions;

        foreach (var signal in sovereignSignals.Where(s => s.Severity is "HIGH" or "CRITICAL"))
        {
            var condition = signal.SignalType.Contains("cross_border") ? "cross_border_violation" : "sovereign_conflict";
            var policy = PolicyMatrix.FirstOrDefault(p => p.Condition == condition) ?? PolicyMatrix.First(p => p.Condition == "sovereign_conflict");
            var decision = await CreateDecisionAsync(
                "SOVEREIGN_ENFORCEMENT",
                nameof(ControlLoop.SovereignConstraint),
                new() { signal.SignalId },
                condition,
                policy.AllowedActionTypes,
                $"Sovereign constraint violation: {signal.SignalType} in jurisdiction {signal.Jurisdiction}",
                mode, sri);
            decisions.Add(decision);
        }

        return decisions;
    }

    private async Task<DecisionRecord> CreateDecisionAsync(
        string decisionType, string controlLoop, List<string> triggerSignalIds,
        string condition, List<string> recommendedActions, string reasoning,
        string currentMode, double sri)
    {
        var prefix = _simCtx.IsSimulation ? "SIM-DEC" : "GSSC-DEC";
        var decisionId = $"{prefix}-{Guid.NewGuid():N}"[..30];

        var isSovereignAction = controlLoop == nameof(ControlLoop.SovereignConstraint);
        var requiresPolicy = recommendedActions.Any(a =>
            a.Contains("freeze") || a.Contains("lock") || a.Contains("pause"));

        var decision = new SystemicDecision
        {
            DecisionId = decisionId,
            DecisionType = decisionType,
            ControlLoop = controlLoop,
            TriggerSignalIds = JsonSerializer.Serialize(triggerSignalIds),
            Condition = condition,
            RecommendedActions = JsonSerializer.Serialize(recommendedActions),
            Reasoning = reasoning,
            CurrentMode = currentMode,
            SriAtDecision = sri,
            PolicyApproved = !requiresPolicy,
            SovereignValidated = !isSovereignAction,
            RollbackFeasible = !recommendedActions.Contains("freeze_operations"),
            Status = requiresPolicy ? "POLICY_CHECK" : "APPROVED",
            Signature = ComputeSignature(decisionId),
            IsSimulation = _simCtx.IsSimulation,
            CreatedAt = DateTime.UtcNow
        };

        _db.SystemicDecisions.Add(decision);
        await _db.SaveChangesAsync();

        _logger.LogWarning("GSSC Decision: {DecisionId} type={Type} loop={Loop} condition={Condition} status={Status}",
            decisionId, decisionType, controlLoop, condition, decision.Status);

        return MapToRecord(decision);
    }

    private static DecisionRecord MapToRecord(SystemicDecision d) => new(
        d.DecisionId, d.DecisionType, d.ControlLoop, d.Condition,
        JsonSerializer.Deserialize<List<string>>(d.RecommendedActions) ?? new(),
        d.Reasoning, d.CurrentMode, d.SriAtDecision,
        d.PolicyApproved, d.SovereignValidated, d.RollbackFeasible,
        d.Status, d.CreatedAt);

    private static string ComputeSignature(string decisionId)
    {
        var data = $"{decisionId}:{DateTime.UtcNow:O}";
        var bytes = System.Security.Cryptography.SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(data));
        return Convert.ToHexStringLower(bytes);
    }
}
