// ISystemicRiskServices.cs
// Version 77777.7.7 - Survivable Financial Operating System
// Phase 11: Systemic Risk & Adversarial Mode Interfaces

using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.SystemicRiskAdversarial.Models;

namespace Common.Fabric.SystemicRiskAdversarial.Interfaces;

public interface IContagionGraphService
{
    Task<ContagionGraphState> GetContagionStateAsync(CancellationToken ct = default);
    Task<List<ContagionPath>> GetCriticalPathsAsync(CancellationToken ct = default);
    Task<decimal> GetSystemicRiskScoreAsync(CancellationToken ct = default);
    Task<bool> WouldNodeFailureCauseContagionAsync(string nodeId, CancellationToken ct = default);
}

public interface IReflexivityService
{
    Task<ReflexivityState> GetReflexivityStateAsync(CancellationToken ct = default);
    Task<decimal> GetReflexivityIndexAsync(CancellationToken ct = default);
    Task<List<FeedbackLoop>> GetActiveFeedbackLoopsAsync(CancellationToken ct = default);
    Task<bool> IsPositiveFeedbackActiveAsync(CancellationToken ct = default);
}

public interface IPanicDynamicsService
{
    Task<PanicDynamicsState> GetPanicStateAsync(CancellationToken ct = default);
    Task<PanicLevel> GetCurrentPanicLevelAsync(CancellationToken ct = default);
    Task<decimal> GetWithdrawalRateAsync(CancellationToken ct = default);
    Task<bool> ActivatePanicMitigationAsync(string mitigationId, CancellationToken ct = default);
}

public interface IAdversarialScenarioService
{
    Task<AdversarialScenarioState> GetScenarioStateAsync(CancellationToken ct = default);
    Task<ScenarioSimulation> SimulateScenarioAsync(AdversarialScenario scenario, CancellationToken ct = default);
    Task<bool> CanSystemSurviveScenarioAsync(AdversarialScenario scenario, CancellationToken ct = default);
    Task<decimal> GetWorstCaseLossAsync(CancellationToken ct = default);
}

public interface IControlledDegradationService
{
    Task<ControlledDegradationState> GetDegradationStateAsync(CancellationToken ct = default);
    Task<DegradationMode> GetCurrentModeAsync(CancellationToken ct = default);
    Task<bool> EnterDegradationModeAsync(DegradationMode mode, string reason, CancellationToken ct = default);
    Task<bool> InitiateControlledWindDownAsync(string reason, CancellationToken ct = default);
    Task<List<string>> GetPreservedCapabilitiesAsync(CancellationToken ct = default);
}

public interface ISystemicRiskAdversarialService
{
    Task<SystemicRiskAdversarialState> AssessSystemicRiskAsync(CancellationToken ct = default);
    Task<bool> CanSystemSurviveMajorCounterpartyLossAsync(CancellationToken ct = default);
    Task<bool> CanSystemSurviveInfrastructureFailureAsync(CancellationToken ct = default);
    Task<bool> AreClientAssetsPreservedAsync(CancellationToken ct = default);
    Task<bool> IsFinancialTruthPreservedAsync(CancellationToken ct = default);
    Task<bool> IsSystemicCoherencePreservedAsync(CancellationToken ct = default);
    Task<List<SystemicRiskAlert>> GetActiveAlertsAsync(CancellationToken ct = default);
}
