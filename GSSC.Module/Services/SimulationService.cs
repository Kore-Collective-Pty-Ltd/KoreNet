using GSSC.Module.Models;

namespace GSSC.Module.Services;

public sealed class SimulationService : ISimulationService
{
    private readonly ISignalIngestionService _ingestion;
    private readonly ISRIComputationService _sri;
    private readonly IModeTransitionService _mode;
    private readonly IDecisionEngineService _decision;
    private readonly IDirectiveDispatcherService _dispatcher;
    private readonly ISimulationContext _simCtx;
    private readonly ILogger<SimulationService> _logger;

    public SimulationService(
        ISignalIngestionService ingestion,
        ISRIComputationService sri,
        IModeTransitionService mode,
        IDecisionEngineService decision,
        IDirectiveDispatcherService dispatcher,
        ISimulationContext simCtx,
        ILogger<SimulationService> logger)
    {
        _ingestion = ingestion;
        _sri = sri;
        _mode = mode;
        _decision = decision;
        _dispatcher = dispatcher;
        _simCtx = simCtx;
        _logger = logger;
    }

    public async Task<SimulationResult> RunScenarioAsync(SimulationScenario scenario)
    {
        if (!_simCtx.IsSimulation)
            throw new InvalidOperationException(
                "Simulation mode is disabled in production. " +
                "RunScenarioAsync cannot be called when IsSimulation=false because it would " +
                "inject fake signals, corrupt SRI scores, trigger real mode transitions, and dispatch live directives.");

        var stopwatch = System.Diagnostics.Stopwatch.StartNew();
        _logger.LogInformation("Running scenario evaluation: {Scenario}", scenario.Name);

        try
        {
            foreach (var signal in scenario.Signals)
                await _ingestion.IngestSignalAsync(signal);

            var sriSnapshot = await _sri.ComputeCurrentSRIAsync();
            var modeSnapshot = await _mode.EvaluateAndTransitionAsync(sriSnapshot.OverallScore);
            var decisions = await _decision.EvaluateControlLoopsAsync();

            var allDirectives = new List<string>();
            var allActions = new List<string>();

            foreach (var dec in decisions.Where(d => d.Status is "APPROVED"))
            {
                var directives = await _dispatcher.ExecuteDecisionAsync(dec.DecisionId);
                allDirectives.AddRange(directives.Select(d => d.DirectiveId));
                allActions.AddRange(directives.Select(d => d.DirectiveType));
            }

            stopwatch.Stop();

            var modeMatches = modeSnapshot.Mode == scenario.ExpectedMode;
            var actionsMatch = scenario.ExpectedActions.All(ea =>
                allActions.Any(aa => aa.Contains(ea, StringComparison.OrdinalIgnoreCase)));
            var passed = modeMatches && actionsMatch;

            var failureReason = string.Empty;
            if (!modeMatches)
                failureReason += $"Expected mode {scenario.ExpectedMode}, got {modeSnapshot.Mode}. ";
            if (!actionsMatch)
            {
                var missing = scenario.ExpectedActions.Where(ea =>
                    !allActions.Any(aa => aa.Contains(ea, StringComparison.OrdinalIgnoreCase))).ToList();
                failureReason += $"Missing expected actions: {string.Join(", ", missing)}";
            }

            var result = new SimulationResult(
                scenario.Name, passed, modeSnapshot.Mode,
                allActions, decisions.Select(d => d.DecisionId).ToList(),
                allDirectives, sriSnapshot.OverallScore,
                failureReason, stopwatch.Elapsed);

            _logger.LogInformation("Simulation {Scenario}: {Result} (SRI={SRI}, mode={Mode})",
                scenario.Name, passed ? "PASSED" : "FAILED", sriSnapshot.OverallScore, modeSnapshot.Mode);

            return result;
        }
        catch (Exception ex)
        {
            stopwatch.Stop();
            _logger.LogError(ex, "Simulation {Scenario} failed with exception", scenario.Name);
            return new SimulationResult(
                scenario.Name, false, "ERROR", new(), new(), new(), 0,
                $"Exception: {ex.Message}", stopwatch.Elapsed);
        }
        finally
        {
            _logger.LogInformation("Scenario evaluation complete: {Scenario}", scenario.Name);
        }
    }

    public async Task<List<SimulationResult>> RunAllMandatoryScenariosAsync()
    {
        var scenarios = GetMandatoryScenarios();
        var results = new List<SimulationResult>();

        foreach (var scenario in scenarios)
        {
            var result = await RunScenarioAsync(scenario);
            results.Add(result);
        }

        var passed = results.Count(r => r.Passed);
        _logger.LogWarning("Simulation suite: {Passed}/{Total} scenarios passed",
            passed, results.Count);

        return results;
    }

    public List<SimulationScenario> GetMandatoryScenarios() => new()
    {
        CreateLiquidityShockScenario(),
        CreateRailOutageScenario(),
        CreateRedemptionSurgeScenario(),
        CreateIdentityCompromiseScenario(),
        CreateCrossIntegrationContagionScenario(),
        CreateSovereignViolationScenario(),
        CreateOnboardingSurgeScenario()
    };

    private static SimulationScenario CreateLiquidityShockScenario() => new(
        "Liquidity Shock in Major Asset",
        "Simulate a sudden liquidity crisis in a major asset with low depth and high concentration risk",
        new List<IngestSignalRequest>
        {
            new("ALIE", "low_depth", "LiquidityHealth", 85, "score", "CRITICAL", "ASSET-BTC-001", null, null, null, null),
            new("ALIE", "liquidity_fragmentation", "LiquidityHealth", 90, "score", "CRITICAL", "ASSET-BTC-001", null, null, null, null),
            new("ALIE", "concentration_risk", "LiquidityHealth", 80, "score", "HIGH", "ASSET-BTC-001", null, null, null, null),
            new("ALIE", "cross_asset_contagion", "LiquidityHealth", 75, "score", "HIGH", "ASSET-ETH-001", null, null, null, null),
            new("RiskEngine", "redemption_pressure", "RedemptionPressure", 70, "score", "HIGH", "ASSET-BTC-001", null, null, null, null)
        },
        "HIGH",
        new List<string> { "recommend_injection", "reroute_flows", "throttle_drains" });

    private static SimulationScenario CreateRailOutageScenario() => new(
        "Rail Outage + Congestion Cascade",
        "Simulate multiple rail outages causing settlement congestion cascade",
        new List<IngestSignalRequest>
        {
            new("RailsMonitor", "rail_outage", "RailReliability", 95, "score", "CRITICAL", null, null, "RAIL-SWIFT-001", null, null),
            new("RailsMonitor", "rail_failure", "RailReliability", 90, "score", "CRITICAL", null, null, "RAIL-FEDWIRE-001", null, null),
            new("RailsMonitor", "backlog_growth", "SettlementCongestion", 85, "score", "HIGH", null, null, "RAIL-SWIFT-001", null, null),
            new("RailsMonitor", "latency_spike", "SettlementCongestion", 80, "score", "HIGH", null, null, "RAIL-SEPA-001", null, null),
            new("RailsMonitor", "failure_clustering", "SettlementCongestion", 75, "score", "HIGH", null, null, "RAIL-SWIFT-001", null, null)
        },
        "HIGH",
        new List<string> { "throttle", "failover" });

    private static SimulationScenario CreateRedemptionSurgeScenario() => new(
        "Redemption Surge Event",
        "Simulate a surge in redemptions causing supply drift and asset integrity concerns",
        new List<IngestSignalRequest>
        {
            new("AssetEngine", "supply_drift", "AssetRisk", 88, "score", "CRITICAL", "ASSET-USDT-001", null, null, null, null),
            new("AssetEngine", "reconciliation_variance", "ReconciliationDrift", 82, "score", "CRITICAL", "ASSET-USDT-001", null, null, null, null),
            new("AssetEngine", "redemption_failure", "AssetRisk", 78, "score", "HIGH", "ASSET-USDT-001", null, null, null, null),
            new("AssetEngine", "invalid_signature_spike", "AssetRisk", 72, "score", "HIGH", "ASSET-USDT-001", null, null, null, null),
            new("RiskEngine", "redemption_pressure", "RedemptionPressure", 90, "score", "CRITICAL", "ASSET-USDT-001", null, null, null, null)
        },
        "HIGH",
        new List<string> { "pause_transfers", "demand_attestation" });

    private static SimulationScenario CreateIdentityCompromiseScenario() => new(
        "Identity Compromise Attempt",
        "Simulate identity compromise with privilege escalation and anomalous admin actions",
        new List<IngestSignalRequest>
        {
            new("IAM", "privilege_escalation", "IdentityAnomaly", 92, "score", "CRITICAL", null, "ENT-ADMIN-001", null, null, null),
            new("IAM", "anomalous_admin_action", "IdentityAnomaly", 88, "score", "CRITICAL", null, "ENT-ADMIN-001", null, null, null),
            new("IAM", "compromised_pattern", "IdentityAnomaly", 85, "score", "HIGH", null, "ENT-ADMIN-002", null, null, null),
            new("SecurityMonitor", "brute_force_detected", "IdentityAnomaly", 70, "score", "HIGH", null, "ENT-ADMIN-001", null, null, null)
        },
        "HIGH",
        new List<string> { "lock_privileged_ops", "step_up_auth" });

    private static SimulationScenario CreateCrossIntegrationContagionScenario() => new(
        "Cross-Integration Contagion (Clearing House Failure)",
        "Simulate clearing house failure causing cross-integration dependency cascade",
        new List<IngestSignalRequest>
        {
            new("ClearingHouse", "clearing_failure", "CrossIntegrationDependency", 95, "score", "CRITICAL", null, null, "RAIL-CLR-001", null, null),
            new("ClearingHouse", "dependency_cascade", "CrossIntegrationDependency", 90, "score", "CRITICAL", null, null, null, null, null),
            new("RailsMonitor", "rail_failure", "RailReliability", 85, "score", "HIGH", null, null, "RAIL-SWIFT-001", null, null),
            new("RailsMonitor", "rail_failure", "RailReliability", 80, "score", "HIGH", null, null, "RAIL-SEPA-001", null, null),
            new("SettlementEngine", "backlog_growth", "SettlementCongestion", 88, "score", "CRITICAL", null, null, "RAIL-CLR-001", null, null)
        },
        "HIGH",
        new List<string> { "throttle", "failover" });

    private static SimulationScenario CreateSovereignViolationScenario() => new(
        "Sovereign Policy Violation Attempt",
        "Simulate attempted cross-border policy violation",
        new List<IngestSignalRequest>
        {
            new("PolicyEngine", "cross_border_violation", "SovereignConstraint", 95, "score", "CRITICAL", null, null, null, "ZA", null),
            new("PolicyEngine", "unauthorized_routing", "SovereignConstraint", 88, "score", "HIGH", null, null, null, "ZA", null),
            new("PolicyEngine", "policy_conflict", "SovereignConstraint", 82, "score", "HIGH", null, null, null, "NG", null)
        },
        "ELEVATED",
        new List<string> { "block_via_policy", "alert_sovereign_governance", "generate_evidence" });

    private static SimulationScenario CreateOnboardingSurgeScenario() => new(
        "Onboarding Surge During High Risk",
        "Simulate onboarding surge during elevated systemic risk",
        new List<IngestSignalRequest>
        {
            new("OnboardingEngine", "surge_detected", "OnboardingPressure", 80, "score", "HIGH", null, null, null, null, null),
            new("OnboardingEngine", "fraud_attempts", "OnboardingPressure", 75, "score", "HIGH", null, null, null, null, null),
            new("OnboardingEngine", "resource_saturation", "OnboardingPressure", 70, "score", "MEDIUM", null, null, null, null, null),
            new("RiskEngine", "elevated_risk", "AssetRisk", 65, "score", "HIGH", null, null, null, null, null),
            new("RailsMonitor", "unstable_rails", "RailReliability", 60, "score", "HIGH", null, null, null, null, null),
            new("RiskEngine", "systemic_stress", "LiquidityHealth", 62, "score", "HIGH", null, null, null, null, null)
        },
        "HIGH",
        new List<string> { "pause_go_live", "require_additional_approvals" });
}
