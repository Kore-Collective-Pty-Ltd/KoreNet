// IMarketIntelligenceServices.cs
// Version 77777.7.7 - Survivable Financial Operating System
// Phase 7: Market Intelligence & Foresight Interfaces

using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.MarketIntelligence.Models;

namespace Common.Fabric.MarketIntelligence.Interfaces;

public interface IExposureAnalysisService
{
    Task<ExposureAnalysisState> GetExposureStateAsync(CancellationToken ct = default);
    Task<decimal> GetTotalExposureAsync(CancellationToken ct = default);
    Task<Dictionary<string, decimal>> GetExposureByCounterpartyAsync(CancellationToken ct = default);
    Task<List<ExposureConcentration>> GetConcentrationBreachesAsync(CancellationToken ct = default);
}

public interface IPredictiveStressService
{
    Task<PredictiveStressState> GetStressStateAsync(CancellationToken ct = default);
    Task<List<StressScenario>> GetActiveScenarioAsync(CancellationToken ct = default);
    Task<decimal> GetStressProbabilityAsync(int daysAhead, CancellationToken ct = default);
    Task<StressPrediction> PredictNextStressEventAsync(CancellationToken ct = default);
}

public interface ICapitalCliffService
{
    Task<CapitalCliffState> GetCliffStateAsync(CancellationToken ct = default);
    Task<List<CapitalCliff>> IdentifyCliffsAsync(CancellationToken ct = default);
    Task<CapitalCliff?> GetNearestCliffAsync(CancellationToken ct = default);
    Task<bool> IsApproachingCliffAsync(CancellationToken ct = default);
}

public interface IEarlyWarningService
{
    Task<EarlyWarningState> GetWarningStateAsync(CancellationToken ct = default);
    Task<List<EarlyWarning>> GetActiveWarningsAsync(CancellationToken ct = default);
    Task<List<EarlyWarning>> GetCriticalWarningsAsync(CancellationToken ct = default);
    Task<bool> IsSystemUnderStressAsync(CancellationToken ct = default);
}

public interface IMarketIntelligenceService
{
    Task<MarketIntelligenceState> AssessMarketIntelligenceAsync(CancellationToken ct = default);
    Task<(string WhatBreaks, DateTime? When)> WhatBreaksFirstAsync(CancellationToken ct = default);
    Task<List<string>> GetCriticalActionsAsync(CancellationToken ct = default);
}
