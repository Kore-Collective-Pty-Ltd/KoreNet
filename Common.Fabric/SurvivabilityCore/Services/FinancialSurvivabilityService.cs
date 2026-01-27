// FinancialSurvivabilityService.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 1: Financial Survivability - Real-time computation of solvency, liquidity, and stress scenarios
// System must always be able to answer: "Can we survive the next 30/90/180 days if conditions worsen?"

using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.SurvivabilityCore.Interfaces;
using Common.Fabric.SurvivabilityCore.Models;
using Common.Fabric.Audit;

namespace Common.Fabric.SurvivabilityCore.Services;

public class FinancialSurvivabilityService : IFinancialSurvivabilityService
{
    private readonly ILogger<FinancialSurvivabilityService> _logger;
    private readonly IAuditTrail _auditTrail;
    private const string VERSION = "7.7.7";

    public FinancialSurvivabilityService(
        ILogger<FinancialSurvivabilityService> logger,
        IAuditTrail auditTrail)
    {
        _logger = logger;
        _auditTrail = auditTrail;
    }

    public async Task<FinancialSurvivabilityState> AssessFinancialSurvivabilityAsync(CancellationToken ct = default)
    {
        var stateId = Guid.NewGuid().ToString("N")[..16].ToUpperInvariant();
        _logger.LogInformation("[{StateId}] Starting financial survivability assessment", stateId);

        var state = new FinancialSurvivabilityState
        {
            StateId = stateId,
            Version = VERSION
        };

        try
        {
            var assetsLiabilitiesTask = ComputeAssetsVsLiabilitiesAsync(ct);
            var encumbranceTask = ComputeEncumberedVsFreeCapitalAsync(ct);
            
            await Task.WhenAll(assetsLiabilitiesTask, encumbranceTask);

            state.NetAssetValue = await assetsLiabilitiesTask;
            state.EncumbranceRatio = await encumbranceTask;

            var liquidityHorizons = new[] 
            { 
                LiquidityHorizon.Intraday, 
                LiquidityHorizon.OneDay, 
                LiquidityHorizon.SevenDays,
                LiquidityHorizon.ThirtyDays, 
                LiquidityHorizon.NinetyDays, 
                LiquidityHorizon.OneEightyDays 
            };

            foreach (var horizon in liquidityHorizons)
            {
                var runway = await ComputeLiquidityRunwayAsync(horizon, ct);
                state.LiquidityRunways[horizon] = runway;
            }

            var stressScenarios = new[]
            {
                StressScenarioType.MarketCrash,
                StressScenarioType.CounterpartyDefault,
                StressScenarioType.LiquidityFreeze,
                StressScenarioType.BankRun
            };

            foreach (var scenario in stressScenarios)
            {
                var result = await RunStressSolvencyScenarioAsync(scenario, ct);
                state.StressSolvencyResults[scenario] = result;
            }

            state.CanSurvive30Days = await CanSurviveAsync(30, ct);
            state.CanSurvive90Days = await CanSurviveAsync(90, ct);
            state.CanSurvive180Days = await CanSurviveAsync(180, ct);

            state.Status = DetermineOverallStatus(state);

            await _auditTrail.LogAsync($"[{stateId}] Financial survivability assessment completed: Status={state.Status}", 
                new { stateId, state.Status, state.CanSurvive30Days, state.CanSurvive90Days, state.CanSurvive180Days });

            _logger.LogInformation("[{StateId}] Financial survivability assessment completed: Status={Status}", stateId, state.Status);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{StateId}] Financial survivability assessment failed", stateId);
            state.Status = SurvivabilityStatus.Failed;
            state.CriticalIssues.Add($"Assessment failed: {ex.Message}");
        }

        return state;
    }

    public async Task<decimal> ComputeAssetsVsLiabilitiesAsync(CancellationToken ct = default)
    {
        await Task.Delay(10, ct);

        var totalAssets = 0m;
        var totalLiabilities = 0m;

        totalAssets += await GetCashAndEquivalentsAsync(ct);
        totalAssets += await GetSecuritiesHoldingsAsync(ct);
        totalAssets += await GetReceivablesAsync(ct);
        totalAssets += await GetCollateralHeldAsync(ct);
        totalAssets += await GetCryptoAssetsAsync(ct);

        totalLiabilities += await GetClientDepositsAsync(ct);
        totalLiabilities += await GetBorrowingsAsync(ct);
        totalLiabilities += await GetPayablesAsync(ct);
        totalLiabilities += await GetCollateralPostedAsync(ct);

        var netAssetValue = totalAssets - totalLiabilities;
        var ratio = totalLiabilities > 0 ? totalAssets / totalLiabilities : decimal.MaxValue;

        _logger.LogDebug("Assets vs Liabilities: Assets={Assets}, Liabilities={Liabilities}, NAV={NAV}, Ratio={Ratio}",
            totalAssets, totalLiabilities, netAssetValue, ratio);

        return netAssetValue;
    }

    public async Task<decimal> ComputeEncumberedVsFreeCapitalAsync(CancellationToken ct = default)
    {
        await Task.Delay(10, ct);

        var totalCapital = await GetTotalCapitalAsync(ct);
        var encumberedCapital = await GetEncumberedCapitalAsync(ct);
        var freeCapital = totalCapital - encumberedCapital;

        var encumbranceRatio = totalCapital > 0 ? encumberedCapital / totalCapital : 0;

        _logger.LogDebug("Encumbrance: Total={Total}, Encumbered={Encumbered}, Free={Free}, Ratio={Ratio}",
            totalCapital, encumberedCapital, freeCapital, encumbranceRatio);

        return encumbranceRatio;
    }

    public async Task<LiquidityRunwayMetric> ComputeLiquidityRunwayAsync(LiquidityHorizon horizon, CancellationToken ct = default)
    {
        await Task.Delay(10, ct);

        var days = GetHorizonDays(horizon);
        var availableLiquidity = await GetAvailableLiquidityAsync(ct);
        var projectedOutflows = await GetProjectedOutflowsAsync(days, ct);
        var projectedInflows = await GetProjectedInflowsAsync(days, ct);

        var netPosition = availableLiquidity + projectedInflows - projectedOutflows;
        var dailyBurn = projectedOutflows > 0 ? projectedOutflows / days : 0;
        var runwayDays = dailyBurn > 0 ? availableLiquidity / dailyBurn : decimal.MaxValue;

        var metric = new LiquidityRunwayMetric
        {
            Horizon = horizon,
            AvailableLiquidity = availableLiquidity,
            ProjectedOutflows = projectedOutflows,
            ProjectedInflows = projectedInflows,
            NetLiquidityPosition = netPosition,
            RunwayDays = runwayDays,
            IsSufficient = netPosition > 0 && runwayDays >= days,
            BufferPercentage = projectedOutflows > 0 ? (netPosition / projectedOutflows) * 100 : 100
        };

        _logger.LogDebug("Liquidity Runway ({Horizon}): Available={Available}, Outflows={Outflows}, Inflows={Inflows}, Runway={Runway} days",
            horizon, availableLiquidity, projectedOutflows, projectedInflows, runwayDays);

        return metric;
    }

    public async Task<CounterpartyExposure> ComputeCounterpartyExposureAsync(string counterpartyId, CancellationToken ct = default)
    {
        await Task.Delay(10, ct);

        var exposure = new CounterpartyExposure
        {
            CounterpartyId = counterpartyId,
            CounterpartyName = await GetCounterpartyNameAsync(counterpartyId, ct),
            CounterpartyType = await GetCounterpartyTypeAsync(counterpartyId, ct),
            Jurisdiction = await GetCounterpartyJurisdictionAsync(counterpartyId, ct),
            GrossExposure = await GetGrossExposureAsync(counterpartyId, ct),
            CollateralHeld = await GetCollateralHeldFromCounterpartyAsync(counterpartyId, ct),
            CollateralPosted = await GetCollateralPostedToCounterpartyAsync(counterpartyId, ct),
            CreditRating = await GetCounterpartyCreditRatingAsync(counterpartyId, ct),
            ProbabilityOfDefault = await GetProbabilityOfDefaultAsync(counterpartyId, ct),
            LossGivenDefault = await GetLossGivenDefaultAsync(counterpartyId, ct),
            ExposureLimit = await GetExposureLimitAsync(counterpartyId, ct)
        };

        exposure.NetExposure = exposure.GrossExposure - exposure.CollateralHeld + exposure.CollateralPosted;
        exposure.ExpectedLoss = exposure.NetExposure * exposure.ProbabilityOfDefault * exposure.LossGivenDefault;
        exposure.UtilizationPercentage = exposure.ExposureLimit > 0 
            ? (exposure.NetExposure / exposure.ExposureLimit) * 100 
            : 0;

        return exposure;
    }

    public async Task<StressSolvencyResult> RunStressSolvencyScenarioAsync(StressScenarioType scenario, CancellationToken ct = default)
    {
        await Task.Delay(10, ct);

        var preStressCapital = await GetTotalCapitalAsync(ct);
        var stressLoss = await ComputeStressLossAsync(scenario, ct);
        var postStressCapital = preStressCapital - stressLoss;
        var minimumRequired = await GetMinimumCapitalRequiredAsync(ct);

        var result = new StressSolvencyResult
        {
            ScenarioType = scenario,
            ScenarioDescription = GetScenarioDescription(scenario),
            PreStressCapital = preStressCapital,
            StressLoss = stressLoss,
            PostStressCapital = postStressCapital,
            MinimumCapitalRequired = minimumRequired,
            CapitalBuffer = postStressCapital - minimumRequired,
            IsSolvent = postStressCapital >= minimumRequired,
            SurvivalProbability = ComputeSurvivalProbability(postStressCapital, minimumRequired),
            MitigationActions = GetMitigationActions(scenario, postStressCapital, minimumRequired)
        };

        _logger.LogDebug("Stress Scenario ({Scenario}): PreStress={PreStress}, Loss={Loss}, PostStress={PostStress}, Solvent={Solvent}",
            scenario, preStressCapital, stressLoss, postStressCapital, result.IsSolvent);

        return result;
    }

    public async Task<bool> CanSurviveAsync(int days, CancellationToken ct = default)
    {
        var horizon = days switch
        {
            <= 1 => LiquidityHorizon.OneDay,
            <= 7 => LiquidityHorizon.SevenDays,
            <= 30 => LiquidityHorizon.ThirtyDays,
            <= 90 => LiquidityHorizon.NinetyDays,
            <= 180 => LiquidityHorizon.OneEightyDays,
            _ => LiquidityHorizon.OneYear
        };

        var liquidityRunway = await ComputeLiquidityRunwayAsync(horizon, ct);
        if (!liquidityRunway.IsSufficient)
            return false;

        var worstCaseScenarios = new[]
        {
            StressScenarioType.MarketCrash,
            StressScenarioType.CounterpartyDefault,
            StressScenarioType.LiquidityFreeze
        };

        foreach (var scenario in worstCaseScenarios)
        {
            var stressResult = await RunStressSolvencyScenarioAsync(scenario, ct);
            if (!stressResult.IsSolvent)
                return false;
        }

        return true;
    }

    #region Private Helper Methods

    private static int GetHorizonDays(LiquidityHorizon horizon) => horizon switch
    {
        LiquidityHorizon.Intraday => 1,
        LiquidityHorizon.OneDay => 1,
        LiquidityHorizon.SevenDays => 7,
        LiquidityHorizon.ThirtyDays => 30,
        LiquidityHorizon.NinetyDays => 90,
        LiquidityHorizon.OneEightyDays => 180,
        LiquidityHorizon.OneYear => 365,
        _ => 30
    };

    private static string GetScenarioDescription(StressScenarioType scenario) => scenario switch
    {
        StressScenarioType.MarketCrash => "Severe market downturn with 40% equity decline and credit spread widening",
        StressScenarioType.CounterpartyDefault => "Default of top 3 counterparties simultaneously",
        StressScenarioType.LiquidityFreeze => "Complete freeze of interbank lending and repo markets",
        StressScenarioType.RegulatoryIntervention => "Regulatory action restricting operations",
        StressScenarioType.OperationalFailure => "Critical system failure affecting core operations",
        StressScenarioType.CyberAttack => "Major cyber incident affecting data integrity",
        StressScenarioType.BankRun => "Mass withdrawal of client funds within 24 hours",
        StressScenarioType.AssetSeizure => "Regulatory seizure of significant assets",
        StressScenarioType.CourtInjunction => "Court order freezing operations",
        StressScenarioType.InfrastructureLoss => "Loss of critical infrastructure provider",
        _ => "Unknown stress scenario"
    };

    private static decimal ComputeSurvivalProbability(decimal postStressCapital, decimal minimumRequired)
    {
        if (minimumRequired <= 0) return 1.0m;
        var ratio = postStressCapital / minimumRequired;
        return Math.Min(1.0m, Math.Max(0m, ratio));
    }

    private static List<string> GetMitigationActions(StressScenarioType scenario, decimal postStressCapital, decimal minimumRequired)
    {
        var actions = new List<string>();
        
        if (postStressCapital < minimumRequired)
        {
            actions.Add("Initiate capital raising procedures");
            actions.Add("Reduce risk-weighted assets");
            actions.Add("Activate contingency funding plan");
        }

        switch (scenario)
        {
            case StressScenarioType.MarketCrash:
                actions.Add("Hedge market exposures");
                actions.Add("Reduce proprietary positions");
                break;
            case StressScenarioType.CounterpartyDefault:
                actions.Add("Increase collateral requirements");
                actions.Add("Diversify counterparty exposure");
                break;
            case StressScenarioType.LiquidityFreeze:
                actions.Add("Activate committed credit facilities");
                actions.Add("Liquidate HQLA buffer");
                break;
            case StressScenarioType.BankRun:
                actions.Add("Implement withdrawal limits");
                actions.Add("Communicate with regulators");
                break;
        }

        return actions;
    }

    private static SurvivabilityStatus DetermineOverallStatus(FinancialSurvivabilityState state)
    {
        if (state.CriticalIssues.Count > 0)
            return SurvivabilityStatus.Critical;

        if (!state.CanSurvive30Days)
            return SurvivabilityStatus.Critical;

        if (!state.CanSurvive90Days)
            return SurvivabilityStatus.Warning;

        if (state.StressSolvencyResults.Values.Any(r => !r.IsSolvent))
            return SurvivabilityStatus.Warning;

        if (state.LiquidityRunways.Values.Any(r => !r.IsSufficient))
            return SurvivabilityStatus.Warning;

        return SurvivabilityStatus.Healthy;
    }

    private async Task<decimal> GetCashAndEquivalentsAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 500_000_000m;
    }

    private async Task<decimal> GetSecuritiesHoldingsAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 2_000_000_000m;
    }

    private async Task<decimal> GetReceivablesAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 300_000_000m;
    }

    private async Task<decimal> GetCollateralHeldAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 800_000_000m;
    }

    private async Task<decimal> GetCryptoAssetsAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 150_000_000m;
    }

    private async Task<decimal> GetClientDepositsAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 2_500_000_000m;
    }

    private async Task<decimal> GetBorrowingsAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 500_000_000m;
    }

    private async Task<decimal> GetPayablesAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 200_000_000m;
    }

    private async Task<decimal> GetCollateralPostedAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 300_000_000m;
    }

    private async Task<decimal> GetTotalCapitalAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 750_000_000m;
    }

    private async Task<decimal> GetEncumberedCapitalAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 200_000_000m;
    }

    private async Task<decimal> GetAvailableLiquidityAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 600_000_000m;
    }

    private async Task<decimal> GetProjectedOutflowsAsync(int days, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return days * 10_000_000m;
    }

    private async Task<decimal> GetProjectedInflowsAsync(int days, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return days * 8_000_000m;
    }

    private async Task<string> GetCounterpartyNameAsync(string counterpartyId, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return $"Counterparty-{counterpartyId}";
    }

    private async Task<string> GetCounterpartyTypeAsync(string counterpartyId, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return "Bank";
    }

    private async Task<string> GetCounterpartyJurisdictionAsync(string counterpartyId, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return "ZA";
    }

    private async Task<decimal> GetGrossExposureAsync(string counterpartyId, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 50_000_000m;
    }

    private async Task<decimal> GetCollateralHeldFromCounterpartyAsync(string counterpartyId, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 10_000_000m;
    }

    private async Task<decimal> GetCollateralPostedToCounterpartyAsync(string counterpartyId, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 5_000_000m;
    }

    private async Task<string> GetCounterpartyCreditRatingAsync(string counterpartyId, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return "A";
    }

    private async Task<decimal> GetProbabilityOfDefaultAsync(string counterpartyId, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 0.01m;
    }

    private async Task<decimal> GetLossGivenDefaultAsync(string counterpartyId, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 0.45m;
    }

    private async Task<decimal> GetExposureLimitAsync(string counterpartyId, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 100_000_000m;
    }

    private async Task<decimal> ComputeStressLossAsync(StressScenarioType scenario, CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return scenario switch
        {
            StressScenarioType.MarketCrash => 200_000_000m,
            StressScenarioType.CounterpartyDefault => 150_000_000m,
            StressScenarioType.LiquidityFreeze => 100_000_000m,
            StressScenarioType.BankRun => 300_000_000m,
            StressScenarioType.RegulatoryIntervention => 50_000_000m,
            StressScenarioType.OperationalFailure => 75_000_000m,
            StressScenarioType.CyberAttack => 100_000_000m,
            StressScenarioType.AssetSeizure => 250_000_000m,
            StressScenarioType.CourtInjunction => 150_000_000m,
            StressScenarioType.InfrastructureLoss => 80_000_000m,
            _ => 100_000_000m
        };
    }

    private async Task<decimal> GetMinimumCapitalRequiredAsync(CancellationToken ct)
    {
        await Task.Delay(1, ct);
        return 300_000_000m;
    }

    #endregion
}
