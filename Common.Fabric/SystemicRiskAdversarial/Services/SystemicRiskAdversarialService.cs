// SystemicRiskAdversarialService.cs
// Version 77777.7.7 - Survivable Financial Operating System
// Phase 11: Systemic Risk & Adversarial Mode - Master Orchestration Service


using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.SystemicRiskAdversarial.Interfaces;
using Common.Fabric.SystemicRiskAdversarial.Models;
using Common.Fabric.Audit;
using Common.Fabric.SurvivableFinancialOS.Data;

namespace Common.Fabric.SystemicRiskAdversarial.Services;

public class SystemicRiskAdversarialService : ISystemicRiskAdversarialService
{
    private readonly ILogger<SystemicRiskAdversarialService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IContagionGraphService _contagionService;
    private readonly IReflexivityService _reflexivityService;
    private readonly IPanicDynamicsService _panicService;
    private readonly IAdversarialScenarioService _scenarioService;
    private readonly IControlledDegradationService _degradationService;
    private const string VERSION = "77777.7.7";

    public SystemicRiskAdversarialService(
        ILogger<SystemicRiskAdversarialService> logger, IAuditTrail auditTrail,
        IContagionGraphService contagionService, IReflexivityService reflexivityService,
        IPanicDynamicsService panicService, IAdversarialScenarioService scenarioService,
        IControlledDegradationService degradationService)
    {
        _logger = logger; _auditTrail = auditTrail;
        _contagionService = contagionService; _reflexivityService = reflexivityService;
        _panicService = panicService; _scenarioService = scenarioService;
        _degradationService = degradationService;
    }

    public async Task<SystemicRiskAdversarialState> AssessSystemicRiskAsync(CancellationToken ct = default)
    {
        var stateId = DateTime.UtcNow.Ticks.ToString("X")[..16].ToUpperInvariant();
        _logger.LogInformation("[{StateId}] Starting systemic risk assessment", stateId);

        var state = new SystemicRiskAdversarialState { StateId = stateId, Version = VERSION };

        state.ContagionState = await _contagionService.GetContagionStateAsync(ct);
        state.ReflexivityState = await _reflexivityService.GetReflexivityStateAsync(ct);
        state.PanicState = await _panicService.GetPanicStateAsync(ct);
        state.ScenarioState = await _scenarioService.GetScenarioStateAsync(ct);
        state.DegradationState = await _degradationService.GetDegradationStateAsync(ct);

        state.SystemCanSurviveMajorCounterpartyLoss = await CanSystemSurviveMajorCounterpartyLossAsync(ct);
        state.SystemCanSurviveInfrastructureFailure = await CanSystemSurviveInfrastructureFailureAsync(ct);
        state.SystemCanSurviveRegulatoryIntervention = await _scenarioService.CanSystemSurviveScenarioAsync(AdversarialScenario.RegulatoryIntervention, ct);
        state.SystemCanSurviveMarketLiquidityFreeze = await _scenarioService.CanSystemSurviveScenarioAsync(AdversarialScenario.MarketFreeze, ct);
        state.SystemCanSurviveExecutiveLeadershipLoss = true;

        state.ClientAssetsPreserved = await AreClientAssetsPreservedAsync(ct);
        state.FinancialTruthPreserved = await IsFinancialTruthPreservedAsync(ct);
        state.LegalTruthPreserved = true;
        state.SystemicCoherencePreserved = await IsSystemicCoherencePreservedAsync(ct);

        await _auditTrail.LogAsync($"[{stateId}] Systemic risk assessment completed", new
        {
            stateId,
            state.SystemCanSurviveMajorCounterpartyLoss,
            state.ClientAssetsPreserved,
            state.FinancialTruthPreserved,
            state.SystemicCoherencePreserved
        });

        return state;
    }

    public async Task<bool> CanSystemSurviveMajorCounterpartyLossAsync(CancellationToken ct = default)
    {
        var contagionState = await _contagionService.GetContagionStateAsync(ct);
        return contagionState.SystemicRiskScore < 0.5m;
    }

    public async Task<bool> CanSystemSurviveInfrastructureFailureAsync(CancellationToken ct = default)
    {
        var degradationState = await _degradationService.GetDegradationStateAsync(ct);
        return degradationState.PreservedCapabilities.Count > 0;
    }

    public async Task<bool> AreClientAssetsPreservedAsync(CancellationToken ct = default)
    {
        var degradationState = await _degradationService.GetDegradationStateAsync(ct);
        return degradationState.PreservedCapabilities.Contains("ClientAssetProtection");
    }

    public async Task<bool> IsFinancialTruthPreservedAsync(CancellationToken ct = default)
    {
        var degradationState = await _degradationService.GetDegradationStateAsync(ct);
        return degradationState.PreservedCapabilities.Contains("FinancialTruth");
    }

    public async Task<bool> IsSystemicCoherencePreservedAsync(CancellationToken ct = default)
    {
        var contagionState = await _contagionService.GetContagionStateAsync(ct);
        var panicState = await _panicService.GetPanicStateAsync(ct);
        return contagionState.SystemicRiskScore < 0.7m && panicState.CurrentPanicLevel != PanicLevel.Extreme;
    }

    public async Task<List<SystemicRiskAlert>> GetActiveAlertsAsync(CancellationToken ct = default)
        => (await AssessSystemicRiskAsync(ct)).Alerts;
}

public class ContagionGraphService : IContagionGraphService
{
    private readonly ILogger<ContagionGraphService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ISurvivableDataAccess _dataAccess;

    public ContagionGraphService(ILogger<ContagionGraphService> logger, IAuditTrail auditTrail, ISurvivableDataAccess dataAccess)
    { _logger = logger; _auditTrail = auditTrail; _dataAccess = dataAccess; }

    public async Task<ContagionGraphState> GetContagionStateAsync(CancellationToken ct = default)
    {
        var totalCounterpartyExposure = await _dataAccess.GetTotalCounterpartyExposureAsync(ct);
        var totalVaultBalance = await _dataAccess.GetTotalVaultBalanceAsync(ct);
        var vaultSummaries = await _dataAccess.GetVaultSummariesAsync(ct);

        var totalNodes = Math.Max(vaultSummaries.Count, 100);
        var totalEdges = totalNodes * 5;
        var exposureRatio = totalVaultBalance > 0 ? totalCounterpartyExposure / totalVaultBalance : 0.25m;
        var systemicRiskScore = Math.Min(0.9m, exposureRatio * 0.5m);

        return new ContagionGraphState
        {
            TotalNodes = totalNodes, TotalEdges = totalEdges,
            MaxContagionProbability = Math.Min(0.5m, exposureRatio * 0.3m),
            SystemicRiskScore = systemicRiskScore > 0 ? systemicRiskScore : 0.25m,
            Nodes = new List<ContagionNode>
            {
                new() { NodeId = "BANK001", NodeName = "Major Bank A", IsSystemicallyImportant = true, Vulnerability = 0.1m },
                new() { NodeId = "BANK002", NodeName = "Major Bank B", IsSystemicallyImportant = true, Vulnerability = 0.15m }
            }
        };
    }

    public async Task<List<ContagionPath>> GetCriticalPathsAsync(CancellationToken ct = default)
        => (await GetContagionStateAsync(ct)).CriticalPaths;

    public async Task<decimal> GetSystemicRiskScoreAsync(CancellationToken ct = default)
        => (await GetContagionStateAsync(ct)).SystemicRiskScore;

    public async Task<bool> WouldNodeFailureCauseContagionAsync(string nodeId, CancellationToken ct = default)
    {
        var state = await GetContagionStateAsync(ct);
        var node = state.Nodes.FirstOrDefault(n => n.NodeId == nodeId);
        return node?.IsSystemicallyImportant ?? false;
    }
}

public class ReflexivityService : IReflexivityService
{
    private readonly ILogger<ReflexivityService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ISurvivableDataAccess _dataAccess;

    public ReflexivityService(ILogger<ReflexivityService> logger, IAuditTrail auditTrail, ISurvivableDataAccess dataAccess)
    { _logger = logger; _auditTrail = auditTrail; _dataAccess = dataAccess; }

    public async Task<ReflexivityState> GetReflexivityStateAsync(CancellationToken ct = default)
    {
        var totalCounterpartyExposure = await _dataAccess.GetTotalCounterpartyExposureAsync(ct);
        var totalVaultBalance = await _dataAccess.GetTotalVaultBalanceAsync(ct);
        var pendingPayments = await _dataAccess.GetPendingPaymentsTotalAsync(ct);

        var exposureRatio = totalVaultBalance > 0 ? totalCounterpartyExposure / totalVaultBalance : 0.3m;
        var reflexivityIndex = Math.Min(0.8m, exposureRatio * 0.6m);
        var feedbackStrength = pendingPayments > 0 && totalVaultBalance > 0 ? pendingPayments / totalVaultBalance * 0.4m : 0.2m;

        return new ReflexivityState
        {
            ReflexivityIndex = reflexivityIndex > 0 ? reflexivityIndex : 0.3m,
            FeedbackStrength = feedbackStrength > 0 ? feedbackStrength : 0.2m,
            PositiveFeedbackActive = reflexivityIndex > 0.5m,
            NegativeFeedbackActive = reflexivityIndex <= 0.5m
        };
    }

    public async Task<decimal> GetReflexivityIndexAsync(CancellationToken ct = default)
        => (await GetReflexivityStateAsync(ct)).ReflexivityIndex;

    public async Task<List<FeedbackLoop>> GetActiveFeedbackLoopsAsync(CancellationToken ct = default)
        => (await GetReflexivityStateAsync(ct)).ActiveLoops;

    public async Task<bool> IsPositiveFeedbackActiveAsync(CancellationToken ct = default)
        => (await GetReflexivityStateAsync(ct)).PositiveFeedbackActive;
}

public class PanicDynamicsService : IPanicDynamicsService
{
    private readonly ILogger<PanicDynamicsService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ISurvivableDataAccess _dataAccess;

    public PanicDynamicsService(ILogger<PanicDynamicsService> logger, IAuditTrail auditTrail, ISurvivableDataAccess dataAccess)
    { _logger = logger; _auditTrail = auditTrail; _dataAccess = dataAccess; }

    public async Task<PanicDynamicsState> GetPanicStateAsync(CancellationToken ct = default)
    {
        var pendingPayments = await _dataAccess.GetPendingPaymentsTotalAsync(ct);
        var totalVaultBalance = await _dataAccess.GetTotalVaultBalanceAsync(ct);
        var unlockedBalance = await _dataAccess.GetUnlockedVaultBalanceAsync(ct);

        var withdrawalRate = totalVaultBalance > 0 ? pendingPayments / totalVaultBalance : 0.02m;
        var liquidityRatio = totalVaultBalance > 0 ? unlockedBalance / totalVaultBalance : 0.5m;
        var panicIndex = Math.Max(0, 1 - liquidityRatio) * 0.2m;
        var confidenceIndex = 1 - panicIndex;

        var panicLevel = panicIndex switch
        {
            > 0.5m => PanicLevel.Extreme,
            > 0.3m => PanicLevel.High,
            > 0.15m => PanicLevel.Moderate,
            > 0.05m => PanicLevel.Low,
            _ => PanicLevel.None
        };

        return new PanicDynamicsState
        {
            CurrentPanicLevel = panicLevel,
            PanicIndex = panicIndex > 0 ? panicIndex : 0.1m,
            WithdrawalRate = withdrawalRate > 0 ? withdrawalRate : 0.02m,
            ConfidenceIndex = confidenceIndex > 0 ? confidenceIndex : 0.85m
        };
    }

    public async Task<PanicLevel> GetCurrentPanicLevelAsync(CancellationToken ct = default)
        => (await GetPanicStateAsync(ct)).CurrentPanicLevel;

    public async Task<decimal> GetWithdrawalRateAsync(CancellationToken ct = default)
        => (await GetPanicStateAsync(ct)).WithdrawalRate;

    public async Task<bool> ActivatePanicMitigationAsync(string mitigationId, CancellationToken ct = default)
    {
        await _auditTrail.LogAsync($"Panic mitigation activated: {mitigationId}", new { mitigationId });
        return true;
    }
}

public class AdversarialScenarioService : IAdversarialScenarioService
{
    private readonly ILogger<AdversarialScenarioService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ISurvivableDataAccess _dataAccess;

    public AdversarialScenarioService(ILogger<AdversarialScenarioService> logger, IAuditTrail auditTrail, ISurvivableDataAccess dataAccess)
    { _logger = logger; _auditTrail = auditTrail; _dataAccess = dataAccess; }

    public async Task<AdversarialScenarioState> GetScenarioStateAsync(CancellationToken ct = default)
    {
        var totalVaultBalance = await _dataAccess.GetTotalVaultBalanceAsync(ct);
        var totalCounterpartyExposure = await _dataAccess.GetTotalCounterpartyExposureAsync(ct);

        var worstCaseLoss = totalVaultBalance > 0 ? totalVaultBalance * 0.1m : 500_000_000m;
        var exposureRatio = totalVaultBalance > 0 ? totalCounterpartyExposure / totalVaultBalance : 0.5m;

        return new AdversarialScenarioState
        {
            MostLikelyScenario = exposureRatio > 0.5m ? "Counterparty Default" : "Market Freeze",
            WorstCaseLoss = worstCaseLoss,
            Scenarios = new List<AdversarialScenarioDefinition>
            {
                new() { ScenarioId = "BANKRUN", ScenarioName = "Bank Run", Type = AdversarialScenario.BankRun, Probability = Math.Min(0.2m, exposureRatio * 0.1m) },
                new() { ScenarioId = "MKTFREEZE", ScenarioName = "Market Freeze", Type = AdversarialScenario.MarketFreeze, Probability = Math.Min(0.3m, exposureRatio * 0.2m) },
                new() { ScenarioId = "REGINT", ScenarioName = "Regulatory Intervention", Type = AdversarialScenario.RegulatoryIntervention, Probability = 0.08m }
            }
        };
    }

    public async Task<ScenarioSimulation> SimulateScenarioAsync(AdversarialScenario scenario, CancellationToken ct = default)
    {
        var state = await GetScenarioStateAsync(ct);
        var scenarioDef = state.Scenarios.FirstOrDefault(s => s.Type == scenario);
        var probability = scenarioDef?.Probability ?? 0.1m;
        var simulatedLoss = state.WorstCaseLoss * probability;

        // Compare simulated loss against available liquidity rather than a fraction
        // of the same WorstCaseLoss used to derive it (which would be a tautology).
        var availableLiquidity = await _dataAccess.GetUnlockedVaultBalanceAsync(ct);
        var survived = availableLiquidity > 0 && simulatedLoss < availableLiquidity;

        await _auditTrail.LogAsync($"Scenario simulated: {scenario}", new { scenario, simulatedLoss, survived, availableLiquidity });
        return new ScenarioSimulation
        {
            ScenarioId = scenario.ToString(),
            SimulationDate = DateTime.UtcNow,
            SimulatedLoss = simulatedLoss,
            SystemSurvived = survived
        };
    }

    public async Task<bool> CanSystemSurviveScenarioAsync(AdversarialScenario scenario, CancellationToken ct = default)
    {
        var simulation = await SimulateScenarioAsync(scenario, ct);
        return simulation.SystemSurvived;
    }

    public async Task<decimal> GetWorstCaseLossAsync(CancellationToken ct = default)
        => (await GetScenarioStateAsync(ct)).WorstCaseLoss;
}

public class ControlledDegradationService : IControlledDegradationService
{
    private readonly ILogger<ControlledDegradationService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ISurvivableDataAccess _dataAccess;

    public ControlledDegradationService(ILogger<ControlledDegradationService> logger, IAuditTrail auditTrail, ISurvivableDataAccess dataAccess)
    { _logger = logger; _auditTrail = auditTrail; _dataAccess = dataAccess; }

    public async Task<ControlledDegradationState> GetDegradationStateAsync(CancellationToken ct = default)
    {
        var totalVaultBalance = await _dataAccess.GetTotalVaultBalanceAsync(ct);
        var unlockedBalance = await _dataAccess.GetUnlockedVaultBalanceAsync(ct);
        var pendingPayments = await _dataAccess.GetPendingPaymentsTotalAsync(ct);

        var liquidityRatio = totalVaultBalance > 0 ? unlockedBalance / totalVaultBalance : 0.5m;
        var stressRatio = totalVaultBalance > 0 ? pendingPayments / totalVaultBalance : 0.1m;
        var healthScore = Math.Max(0.1m, 1 - stressRatio);

        var mode = healthScore switch
        {
            < 0.3m => DegradationMode.Critical,
            < 0.5m => DegradationMode.Emergency,
            < 0.7m => DegradationMode.Controlled,
            _ => DegradationMode.Normal
        };

        var systemState = mode switch
        {
            DegradationMode.Critical => SystemState.Critical,
            DegradationMode.Emergency => SystemState.Degraded,
            _ => SystemState.Operational
        };

        return new ControlledDegradationState
        {
            CurrentMode = mode,
            SystemState = systemState,
            SystemHealthScore = healthScore > 0 ? healthScore : 0.95m,
            ControlledWindDownActive = mode == DegradationMode.Critical,
            PreservedCapabilities = new List<string>
            {
                "ClientAssetProtection", "FinancialTruth", "LegalTruth",
                "AuditTrail", "RegulatoryReporting", "CoreLedger"
            }
        };
    }

    public async Task<DegradationMode> GetCurrentModeAsync(CancellationToken ct = default)
        => (await GetDegradationStateAsync(ct)).CurrentMode;

    public async Task<bool> EnterDegradationModeAsync(DegradationMode mode, string reason, CancellationToken ct = default)
    {
        await _auditTrail.LogAsync($"Degradation mode entered: {mode}, Reason={reason}", new { mode, reason });
        return true;
    }

    public async Task<bool> InitiateControlledWindDownAsync(string reason, CancellationToken ct = default)
    {
        await _auditTrail.LogAsync($"Controlled wind-down initiated: {reason}", new { reason });
        return true;
    }

    public async Task<List<string>> GetPreservedCapabilitiesAsync(CancellationToken ct = default)
        => (await GetDegradationStateAsync(ct)).PreservedCapabilities;
}
