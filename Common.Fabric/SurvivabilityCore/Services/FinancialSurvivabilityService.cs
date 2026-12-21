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
using Common.Fabric.SurvivableFinancialOS.Data;
using System.Security.Cryptography;

namespace Common.Fabric.SurvivabilityCore.Services;

public class FinancialSurvivabilityService : IFinancialSurvivabilityService
{
    private readonly ILogger<FinancialSurvivabilityService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ISurvivableDataAccess _dataAccess;
    private const string VERSION = "7.7.7";

    public FinancialSurvivabilityService(
        ILogger<FinancialSurvivabilityService> logger,
        IAuditTrail auditTrail,
        ISurvivableDataAccess dataAccess)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _dataAccess = dataAccess;
    }

    public async Task<FinancialSurvivabilityState> AssessFinancialSurvivabilityAsync(CancellationToken ct = default)
    {
        var stateId = Guid.NewGuid().ToString("N")[..16].ToUpperInvariant();
        var startTime = DateTime.UtcNow;
        _logger.LogInformation("[{StateId}] Starting financial survivability assessment", stateId);

        var state = new FinancialSurvivabilityState
        {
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

    // Production data access methods - query real database via ISurvivableDataAccess
    private async Task<decimal> GetCashAndEquivalentsAsync(CancellationToken ct)
    {
        var liquidCurrencies = new[] { "EUR", "USD", "ZAR" };
        return await _dataAccess.GetVaultBalanceByCurrencyAsync(liquidCurrencies, ct);
    }

    private async Task<decimal> GetSecuritiesHoldingsAsync(CancellationToken ct)
    {
        return await _dataAccess.GetActiveBondValueAsync(ct);
    }

    private async Task<decimal> GetReceivablesAsync(CancellationToken ct)
    {
        return await _dataAccess.GetPendingPaymentsTotalAsync(ct);
    }

    private async Task<decimal> GetCollateralHeldAsync(CancellationToken ct)
    {
        return await _dataAccess.GetTotalNostroBalanceAsync(ct);
    }

    private async Task<decimal> GetCryptoAssetsAsync(CancellationToken ct)
    {
        return await _dataAccess.GetTotalCryptoBalanceAsync(ct);
    }

    private async Task<decimal> GetClientDepositsAsync(CancellationToken ct)
    {
        var clientVaultTypes = new[] { "Standard", "PayLockX" };
        return await _dataAccess.GetVaultBalanceByTypeAsync(clientVaultTypes, ct);
    }

    private async Task<decimal> GetBorrowingsAsync(CancellationToken ct)
    {
        return await _dataAccess.GetUtilizedCreditAsync(ct);
    }

    private async Task<decimal> GetPayablesAsync(CancellationToken ct)
    {
        return await _dataAccess.GetPendingPaymentsTotalAsync(ct);
    }

    private async Task<decimal> GetCollateralPostedAsync(CancellationToken ct)
    {
        return await _dataAccess.GetPledgedCollateralAsync(ct);
    }

    private async Task<decimal> GetTotalCapitalAsync(CancellationToken ct)
    {
        var capitalVaultTypes = new[] { "Treasury", "Institutional" };
        return await _dataAccess.GetVaultBalanceByTypeAsync(capitalVaultTypes, ct);
    }

    private async Task<decimal> GetEncumberedCapitalAsync(CancellationToken ct)
    {
        var lockedBalance = await _dataAccess.GetLockedVaultBalanceAsync(ct);
        var pendingSettlements = await _dataAccess.GetPendingSettlementsTotalAsync(ct);
        return lockedBalance + pendingSettlements;
    }

    private async Task<decimal> GetAvailableLiquidityAsync(CancellationToken ct)
    {
        return await _dataAccess.GetUnlockedVaultBalanceAsync(ct);
    }

    private async Task<decimal> GetProjectedOutflowsAsync(int days, CancellationToken ct)
    {
        var completedPayments = await _dataAccess.GetCompletedPaymentsTotalAsync(ct);
        var dailyAverage = completedPayments / 30m;
        return dailyAverage * days;
    }

    private async Task<decimal> GetProjectedInflowsAsync(int days, CancellationToken ct)
    {
        var settledTotal = await _dataAccess.GetSettledTransactionsTotalAsync(ct);
        var dailyAverage = settledTotal / 30m;
        return dailyAverage * days;
    }

    private async Task<string> GetCounterpartyNameAsync(string counterpartyId, CancellationToken ct)
    {
        var summaries = await _dataAccess.GetCounterpartyExposureSummariesAsync(ct);
        var counterparty = summaries.FirstOrDefault(c => c.CounterpartyId == counterpartyId);
        return counterparty?.CounterpartyName ?? counterpartyId;
    }

    private async Task<string> GetCounterpartyTypeAsync(string counterpartyId, CancellationToken ct)
    {
        // All counterparties in this system are registered financial institutions
        var profiles = await _dataAccess.GetBankProfileSummariesAsync(ct);
        var match = profiles.FirstOrDefault(p =>
            p.ProfileId.Equals(counterpartyId, StringComparison.OrdinalIgnoreCase) ||
            p.BankName.Equals(counterpartyId, StringComparison.OrdinalIgnoreCase));
        return match != null ? "Bank" : "Financial Institution";
    }

    private async Task<string> GetCounterpartyJurisdictionAsync(string counterpartyId, CancellationToken ct)
    {
        var profiles = await _dataAccess.GetBankProfileSummariesAsync(ct);
        var match = profiles.FirstOrDefault(p =>
            p.ProfileId.Equals(counterpartyId, StringComparison.OrdinalIgnoreCase) ||
            p.BankName.Equals(counterpartyId, StringComparison.OrdinalIgnoreCase));
        return !string.IsNullOrWhiteSpace(match?.Country) ? match.Country : "ZA";
    }

    private async Task<decimal> GetGrossExposureAsync(string counterpartyId, CancellationToken ct)
    {
        return await _dataAccess.GetCounterpartyExposureAsync(counterpartyId, ct);
    }

    private async Task<decimal> GetCollateralHeldFromCounterpartyAsync(string counterpartyId, CancellationToken ct)
    {
        var counterpartyExposure = await _dataAccess.GetCounterpartyExposureAsync(counterpartyId, ct);
        var totalExposure = await _dataAccess.GetTotalCounterpartyExposureAsync(ct);
        if (totalExposure <= 0m) return 0m;
        var pledgedCollateral = await _dataAccess.GetPledgedCollateralAsync(ct);
        // Allocate pledged collateral proportionally to counterparty exposure share
        return pledgedCollateral * (counterpartyExposure / totalExposure);
    }

    private async Task<decimal> GetCollateralPostedToCounterpartyAsync(string counterpartyId, CancellationToken ct)
    {
        var counterpartyExposure = await _dataAccess.GetCounterpartyExposureAsync(counterpartyId, ct);
        var totalExposure = await _dataAccess.GetTotalCounterpartyExposureAsync(ct);
        if (totalExposure <= 0m) return 0m;
        var availableCollateral = await _dataAccess.GetAvailableCollateralAsync(ct);
        // Estimate posted collateral as 10% of available collateral, allocated proportionally to counterparty exposure
        return availableCollateral * 0.10m * (counterpartyExposure / totalExposure);
    }

    private async Task<string> GetCounterpartyCreditRatingAsync(string counterpartyId, CancellationToken ct)
    {
        // Derive S&P-equivalent rating from counterparty jurisdiction using sovereign rating proxies
        var jurisdiction = await GetCounterpartyJurisdictionAsync(counterpartyId, ct);
        return jurisdiction.ToUpperInvariant() switch
        {
            "US" or "DE" or "CH" or "NO" or "SE" or "DK" or "AU" or "NZ" or "SG" or "LU" => "AAA",
            "GB" or "CA" or "HK" or "NL" or "FI" or "AT" => "AA+",
            "FR" or "BE" or "IE" or "JP" => "AA",
            "CZ" or "SK" or "PT" or "IT" or "ES" => "A",
            "PH" or "MY" or "TH" or "IN" => "BBB",
            "ZA" or "OM" or "BR" or "MX" or "TR" => "BB+",
            "NG" or "GH" or "KE" or "TZ" or "UG" => "B+",
            _ => "BBB"
        };
    }

    private async Task<decimal> GetProbabilityOfDefaultAsync(string counterpartyId, CancellationToken ct)
    {
        // Basel III IRB approach: annualised PD derived from S&P-equivalent sovereign rating
        var rating = await GetCounterpartyCreditRatingAsync(counterpartyId, ct);
        return rating switch
        {
            "AAA"              => 0.0001m,  // 0.01%
            "AA+" or "AA" or "AA-" => 0.0003m,  // 0.03%
            "A+"  or "A"  or "A-"  => 0.0010m,  // 0.10%
            "BBB+" or "BBB"        => 0.0020m,  // 0.20%
            "BBB-"                 => 0.0040m,  // 0.40%
            "BB+"                  => 0.0080m,  // 0.80%
            "BB"  or "BB-"         => 0.0150m,  // 1.50%
            "B+"  or "B"  or "B-"  => 0.0500m,  // 5.00%
            _                      => 0.1000m   // 10.00% for unrated or CCC and below
        };
    }

    private Task<decimal> GetLossGivenDefaultAsync(string counterpartyId, CancellationToken ct)
    {
        // Basel III standardized approach: LGD = 45% for senior unsecured claims on financial institutions
        return Task.FromResult(0.45m);
    }

    private async Task<decimal> GetExposureLimitAsync(string counterpartyId, CancellationToken ct)
    {
        var summaries = await _dataAccess.GetCounterpartyExposureSummariesAsync(ct);
        var counterparty = summaries.FirstOrDefault(c => c.CounterpartyId == counterpartyId);
        return counterparty?.Limit ?? 100_000_000m;
    }

    private async Task<decimal> ComputeStressLossAsync(StressScenarioType scenario, CancellationToken ct)
    {
        var totalCapital = await GetTotalCapitalAsync(ct);
        
        var stressFactor = scenario switch
        {
            StressScenarioType.MarketCrash => 0.40m,
            StressScenarioType.CounterpartyDefault => 0.25m,
            StressScenarioType.LiquidityFreeze => 0.15m,
            StressScenarioType.RegulatoryIntervention => 0.20m,
            StressScenarioType.OperationalFailure => 0.10m,
            StressScenarioType.CyberAttack => 0.15m,
            StressScenarioType.BankRun => 0.50m,
            StressScenarioType.AssetSeizure => 0.30m,
            StressScenarioType.CourtInjunction => 0.25m,
            StressScenarioType.InfrastructureLoss => 0.20m,
            _ => 0.10m
        };
        
        return totalCapital * stressFactor;
    }

    private async Task<decimal> GetMinimumCapitalRequiredAsync(CancellationToken ct)
    {
        var clientDeposits = await GetClientDepositsAsync(ct);
        return clientDeposits * 0.08m;
    }

    #endregion
}
