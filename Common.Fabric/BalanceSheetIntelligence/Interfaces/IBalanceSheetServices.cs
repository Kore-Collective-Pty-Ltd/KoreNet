// IBalanceSheetServices.cs
// Version 777777.7.7 - Survivable Financial Operating System
// Phase 3: Balance Sheet Intelligence Interfaces
// Real-time solvency surface, liquidity graph, encumbrance map, capital buffers, stress scenario engine

using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.BalanceSheetIntelligence.Models;

namespace Common.Fabric.BalanceSheetIntelligence.Interfaces;

public interface ISolvencySurfaceService
{
    Task<SolvencySurface> ComputeSolvencySurfaceAsync(CancellationToken ct = default);
    Task<SolvencyStatus> GetCurrentSolvencyStatusAsync(CancellationToken ct = default);
    Task<decimal> GetNetAssetsAsync(CancellationToken ct = default);
    Task<decimal> GetCapitalAdequacyRatioAsync(CancellationToken ct = default);
    Task<List<SolvencyRisk>> IdentifySolvencyRisksAsync(CancellationToken ct = default);
}

public interface ILiquidityGraphService
{
    Task<LiquidityGraph> ComputeLiquidityGraphAsync(CancellationToken ct = default);
    Task<LiquidityStatus> GetCurrentLiquidityStatusAsync(CancellationToken ct = default);
    Task<decimal> GetLCRAsync(CancellationToken ct = default);
    Task<decimal> GetNSFRAsync(CancellationToken ct = default);
    Task<List<LiquidityBucket>> GetLiquidityTimelineAsync(CancellationToken ct = default);
    Task<List<LiquidityStressPoint>> IdentifyLiquidityStressPointsAsync(CancellationToken ct = default);
}

public interface IEncumbranceMapService
{
    Task<EncumbranceMap> ComputeEncumbranceMapAsync(CancellationToken ct = default);
    Task<decimal> GetEncumbranceRatioAsync(CancellationToken ct = default);
    Task<decimal> GetUnencumberedAssetsAsync(CancellationToken ct = default);
    Task<List<EncumbrancePosition>> GetEncumbrancesByTypeAsync(EncumbranceType type, CancellationToken ct = default);
    Task<List<EncumbranceRisk>> IdentifyEncumbranceRisksAsync(CancellationToken ct = default);
}

public interface ICapitalBufferService
{
    Task<CapitalBufferState> ComputeCapitalBufferStateAsync(CancellationToken ct = default);
    Task<bool> MeetsMinimumCapitalRequirementsAsync(CancellationToken ct = default);
    Task<bool> MeetsBufferRequirementsAsync(CancellationToken ct = default);
    Task<decimal> GetAvailableBufferAsync(CancellationToken ct = default);
    Task<List<CapitalBreachRisk>> IdentifyCapitalBreachRisksAsync(CancellationToken ct = default);
}

public interface IStressScenarioEngine
{
    Task<StressScenarioResult> RunStressScenarioAsync(StressScenarioType scenario, CancellationToken ct = default);
    Task<Dictionary<StressScenarioType, StressScenarioResult>> RunAllScenariosAsync(CancellationToken ct = default);
    Task<bool> SystemRemainsSolventUnderStressAsync(StressScenarioType scenario, CancellationToken ct = default);
    Task<bool> CanEnterControlledWindDownAsync(CancellationToken ct = default);
    Task<StressScenarioDefinition> GetScenarioDefinitionAsync(StressScenarioType scenario, CancellationToken ct = default);
}

public interface IBalanceSheetIntelligenceService
{
    Task<BalanceSheetIntelligenceState> AssessBalanceSheetAsync(CancellationToken ct = default);
    Task<decimal> GetOverallHealthScoreAsync(CancellationToken ct = default);
    Task<bool> IsSystemSolventAsync(CancellationToken ct = default);
    Task<List<BalanceSheetAlert>> GetActiveAlertsAsync(CancellationToken ct = default);
    Task<List<string>> GetRecommendedActionsAsync(CancellationToken ct = default);
}
