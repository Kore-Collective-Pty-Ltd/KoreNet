// LegalSurvivabilityService.cs
// Version 7.7.7 - Survivable Financial Operating System
// Phase 1: Legal Survivability - Client vs house segregation, trust/custody structures,
// bankruptcy remoteness, jurisdictional ownership rules
// System must compute: "If we enter insolvency now, what survives, and who owns what?"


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

public class LegalSurvivabilityService : ILegalSurvivabilityService
{
    private readonly ILogger<LegalSurvivabilityService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly ISurvivableDataAccess _dataAccess;
    private const string VERSION = "7.7.7";

    private static readonly List<JurisdictionalOwnership> SupportedJurisdictions = new()
    {
        new JurisdictionalOwnership { Jurisdiction = "South Africa", JurisdictionCode = "ZA", RegulatoryBody = "SARB/FSCA", ApplicableLaws = new List<string> { "Banks Act", "Financial Markets Act", "FICA" }, DefaultPriority = InsolvencyPriority.Secured },
        new JurisdictionalOwnership { Jurisdiction = "United States", JurisdictionCode = "US", RegulatoryBody = "OCC/SEC/CFTC", ApplicableLaws = new List<string> { "Dodd-Frank", "Securities Act", "UCC" }, DefaultPriority = InsolvencyPriority.Secured },
        new JurisdictionalOwnership { Jurisdiction = "United Kingdom", JurisdictionCode = "GB", RegulatoryBody = "FCA/PRA", ApplicableLaws = new List<string> { "FSMA 2000", "Banking Act 2009", "CASS Rules" }, DefaultPriority = InsolvencyPriority.Secured },
        new JurisdictionalOwnership { Jurisdiction = "European Union", JurisdictionCode = "EU", RegulatoryBody = "ECB/EBA", ApplicableLaws = new List<string> { "MiFID II", "PSD2", "BRRD" }, DefaultPriority = InsolvencyPriority.Secured },
        new JurisdictionalOwnership { Jurisdiction = "United Arab Emirates", JurisdictionCode = "AE", RegulatoryBody = "CBUAE/DFSA", ApplicableLaws = new List<string> { "Federal Law No. 14", "DIFC Laws" }, DefaultPriority = InsolvencyPriority.Secured },
        new JurisdictionalOwnership { Jurisdiction = "Singapore", JurisdictionCode = "SG", RegulatoryBody = "MAS", ApplicableLaws = new List<string> { "Banking Act", "SFA", "PS Act" }, DefaultPriority = InsolvencyPriority.Secured },
        new JurisdictionalOwnership { Jurisdiction = "Hong Kong", JurisdictionCode = "HK", RegulatoryBody = "HKMA/SFC", ApplicableLaws = new List<string> { "Banking Ordinance", "SFO" }, DefaultPriority = InsolvencyPriority.Secured },
        new JurisdictionalOwnership { Jurisdiction = "China", JurisdictionCode = "CN", RegulatoryBody = "PBOC/CBIRC", ApplicableLaws = new List<string> { "Commercial Bank Law", "Securities Law" }, DefaultPriority = InsolvencyPriority.Secured },
        new JurisdictionalOwnership { Jurisdiction = "Australia", JurisdictionCode = "AU", RegulatoryBody = "APRA/ASIC", ApplicableLaws = new List<string> { "Banking Act 1959", "Corporations Act" }, DefaultPriority = InsolvencyPriority.Secured },
        new JurisdictionalOwnership { Jurisdiction = "Uganda", JurisdictionCode = "UG", RegulatoryBody = "BOU", ApplicableLaws = new List<string> { "Financial Institutions Act", "Bank of Uganda Act" }, DefaultPriority = InsolvencyPriority.Secured }
    };

    public LegalSurvivabilityService(
        ILogger<LegalSurvivabilityService> logger,
        IAuditTrail auditTrail,
        ISurvivableDataAccess dataAccess)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _dataAccess = dataAccess;
    }

    public async Task<LegalSurvivabilityState> AssessLegalSurvivabilityAsync(CancellationToken ct = default)
    {
        var stateId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpperInvariant();
        var startTime = DateTime.UtcNow;
        _logger.LogInformation("[{StateId}] Starting legal survivability assessment", stateId);

        var state = new LegalSurvivabilityState
        {
            Version = VERSION
        };

        try
        {
            state.SegregationStatus = await GetSegregationStatusAsync(ct);
            state.BankruptcyRemoteness = await GetBankruptcyRemotenessStatusAsync(ct);
            state.InsolvencyAnalysis = await ComputeInsolvencyAnalysisAsync(ct);

            state.LegalStructures = await GetAllLegalStructuresAsync(ct);

            foreach (var jurisdiction in SupportedJurisdictions)
            {
                var ownership = await GetJurisdictionalOwnershipAsync(jurisdiction.JurisdictionCode, ct);
                state.JurisdictionalOwnerships.Add(ownership);
            }

            state.LegalResilienceScore = ComputeLegalResilienceScore(state);
            state.Status = DetermineOverallStatus(state);

            await _auditTrail.LogAsync($"[{stateId}] Legal survivability assessment completed: Status={state.Status}, Score={state.LegalResilienceScore:F2}",
                new { stateId, state.Status, state.LegalResilienceScore, state.SegregationStatus.IsProperlySegregated });

            _logger.LogInformation("[{StateId}] Legal survivability assessment completed: Status={Status}, Score={Score:F2}",
                stateId, state.Status, state.LegalResilienceScore);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[{StateId}] Legal survivability assessment failed", stateId);
            state.Status = SurvivabilityStatus.Failed;
        }

        return state;
    }

    public async Task<SegregationStatus> GetSegregationStatusAsync(CancellationToken ct = default)
    {
        await Task.Delay(10, ct);

        var totalClientAssets = await GetTotalClientAssetsAsync(ct);
        var totalHouseAssets = await GetTotalHouseAssetsAsync(ct);
        var segregatedClientAssets = await GetSegregatedClientAssetsAsync(ct);

        var deficit = totalClientAssets - segregatedClientAssets;
        var isProperlySegregated = deficit <= 0;

        var violations = new List<SegregationViolation>();
        if (!isProperlySegregated)
        {
            violations.Add(new SegregationViolation
            {
                ViolationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant(),
                Description = "Client asset segregation deficit detected",
                Amount = deficit,
                DetectedAt = DateTime.UtcNow,
                IsResolved = false,
                Resolution = string.Empty
            });
        }

        return new SegregationStatus
        {
            TotalClientAssets = totalClientAssets,
            TotalHouseAssets = totalHouseAssets,
            IsProperlySegregated = isProperlySegregated,
            SegregationDeficit = Math.Max(0, deficit),
            LastReconciliation = DateTime.UtcNow,
            Violations = violations
        };
    }

    public async Task<BankruptcyRemotenessStatus> GetBankruptcyRemotenessStatusAsync(CancellationToken ct = default)
    {
        await Task.Delay(10, ct);

        var totalAssets = await GetTotalAssetsAsync(ct);
        var remoteAssets = await GetBankruptcyRemoteAssetsAsync(ct);
        var nonRemoteAssets = totalAssets - remoteAssets;

        var risks = new List<BankruptcyRisk>();

        if (nonRemoteAssets > totalAssets * 0.2m)
        {
            risks.Add(new BankruptcyRisk
            {
                RiskId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpperInvariant(),
                Description = "Significant non-remote assets exposed to bankruptcy estate",
                AffectedStructure = "House Assets",
                ExposureAmount = nonRemoteAssets,
                MitigationStrategy = "Transfer to bankruptcy-remote SPV structures"
            });
        }

        return new BankruptcyRemotenessStatus
        {
            IsRemote = remoteAssets >= totalAssets * 0.8m,
            RemoteAssets = remoteAssets,
            NonRemoteAssets = nonRemoteAssets,
            RemotenessRatio = totalAssets > 0 ? remoteAssets / totalAssets : 1,
            IdentifiedRisks = risks
        };
    }

    public async Task<InsolvencyAnalysis> ComputeInsolvencyAnalysisAsync(CancellationToken ct = default)
    {
        await Task.Delay(10, ct);

        var totalEstateValue = await GetTotalEstateValueAsync(ct);

        var waterfallTiers = new List<InsolvencyWaterfallTier>
        {
            new InsolvencyWaterfallTier
            {
                Priority = InsolvencyPriority.SuperPriority,
                TierName = "Super Priority Claims (DIP Financing, Admin Expenses)",
                TotalClaims = totalEstateValue * 0.02m,
                AvailableFunds = totalEstateValue * 0.02m,
                RecoveryRate = 1.0m,
                Claimants = new List<string> { "DIP Lenders", "Professional Fees" }
            },
            new InsolvencyWaterfallTier
            {
                Priority = InsolvencyPriority.Secured,
                TierName = "Secured Creditors",
                TotalClaims = totalEstateValue * 0.30m,
                AvailableFunds = totalEstateValue * 0.30m,
                RecoveryRate = 1.0m,
                Claimants = new List<string> { "Secured Lenders", "Collateralized Counterparties" }
            },
            new InsolvencyWaterfallTier
            {
                Priority = InsolvencyPriority.Administrative,
                TierName = "Administrative Claims",
                TotalClaims = totalEstateValue * 0.05m,
                AvailableFunds = totalEstateValue * 0.05m,
                RecoveryRate = 1.0m,
                Claimants = new List<string> { "Employee Wages", "Tax Authorities" }
            },
            new InsolvencyWaterfallTier
            {
                Priority = InsolvencyPriority.Unsecured,
                TierName = "General Unsecured Creditors",
                TotalClaims = totalEstateValue * 0.40m,
                AvailableFunds = totalEstateValue * 0.25m,
                RecoveryRate = 0.625m,
                Claimants = new List<string> { "Trade Creditors", "Unsecured Bondholders" }
            },
            new InsolvencyWaterfallTier
            {
                Priority = InsolvencyPriority.Subordinated,
                TierName = "Subordinated Debt",
                TotalClaims = totalEstateValue * 0.15m,
                AvailableFunds = totalEstateValue * 0.05m,
                RecoveryRate = 0.333m,
                Claimants = new List<string> { "Subordinated Noteholders" }
            },
            new InsolvencyWaterfallTier
            {
                Priority = InsolvencyPriority.Equity,
                TierName = "Equity Holders",
                TotalClaims = totalEstateValue * 0.20m,
                AvailableFunds = 0,
                RecoveryRate = 0,
                Claimants = new List<string> { "Common Shareholders", "Preferred Shareholders" }
            }
        };

        var clientRecoveryRates = new Dictionary<string, decimal>
        {
            ["Segregated Client Assets"] = 1.0m,
            ["Trust Account Holders"] = 1.0m,
            ["Custody Account Holders"] = 1.0m,
            ["Unsegregated Client Claims"] = 0.625m
        };

        return new InsolvencyAnalysis
        {
            AnalysisTimestamp = DateTime.UtcNow,
            TotalEstateValue = totalEstateValue,
            WaterfallTiers = waterfallTiers,
            ClientRecoveryRates = clientRecoveryRates,
            AverageClientRecoveryRate = clientRecoveryRates.Values.Average(),
            HouseRecoveryRate = 0.333m,
            ProtectedAssets = new List<string>
            {
                "Segregated Client Funds",
                "Trust Account Assets",
                "Custody Holdings",
                "CASS Protected Assets"
            }
        };
    }

    public async Task<JurisdictionalOwnership> GetJurisdictionalOwnershipAsync(string jurisdiction, CancellationToken ct = default)
    {
        await Task.Delay(5, ct);

        var baseJurisdiction = SupportedJurisdictions.FirstOrDefault(j => j.JurisdictionCode == jurisdiction)
            ?? new JurisdictionalOwnership { Jurisdiction = jurisdiction, JurisdictionCode = jurisdiction };

        var totalAssets = await GetJurisdictionalAssetsAsync(jurisdiction, ct);
        var clientAssets = await GetJurisdictionalClientAssetsAsync(jurisdiction, ct);
        var houseAssets = totalAssets - clientAssets;

        return new JurisdictionalOwnership
        {
            Jurisdiction = baseJurisdiction.Jurisdiction,
            JurisdictionCode = baseJurisdiction.JurisdictionCode,
            TotalAssets = totalAssets,
            ClientAssets = clientAssets,
            HouseAssets = houseAssets,
            RegulatoryBody = baseJurisdiction.RegulatoryBody,
            ApplicableLaws = baseJurisdiction.ApplicableLaws,
            DefaultPriority = baseJurisdiction.DefaultPriority
        };
    }

    public async Task<LegalStructure> GetLegalStructureAsync(string structureId, CancellationToken ct = default)
    {
        await Task.Delay(5, ct);

        return new LegalStructure
        {
            StructureId = structureId,
            StructureName = $"Structure-{structureId}",
            StructureType = LegalStructureType.TrustAccount,
            Jurisdiction = "ZA",
            GoverningLaw = "South African Trust Law",
            TotalValue = 100_000_000m,
            OwnershipType = OwnershipType.Beneficial,
            IsBankruptcyRemote = true,
            BeneficialOwners = new List<string> { "Client Pool" },
            LegalOwners = new List<string> { "KoreNet Trust Company" }
        };
    }

    #region Private Helper Methods

    private async Task<List<LegalStructure>> GetAllLegalStructuresAsync(CancellationToken ct)
    {
        await Task.Delay(10, ct);

        return new List<LegalStructure>
        {
            new LegalStructure
            {
                StructureId = "CLIENT-SEG-ZA",
                StructureName = "South Africa Client Segregated Account",
                StructureType = LegalStructureType.ClientSegregated,
                Jurisdiction = "ZA",
                GoverningLaw = "Financial Markets Act",
                TotalValue = 500_000_000m,
                OwnershipType = OwnershipType.Beneficial,
                IsBankruptcyRemote = true,
                BeneficialOwners = new List<string> { "ZA Client Pool" },
                LegalOwners = new List<string> { "KoreNet ZA" }
            },
            new LegalStructure
            {
                StructureId = "TRUST-US",
                StructureName = "US Client Trust Account",
                StructureType = LegalStructureType.TrustAccount,
                Jurisdiction = "US",
                GoverningLaw = "Delaware Trust Law",
                TotalValue = 800_000_000m,
                OwnershipType = OwnershipType.Fiduciary,
                IsBankruptcyRemote = true,
                BeneficialOwners = new List<string> { "US Client Pool" },
                LegalOwners = new List<string> { "KoreNet Trust Company Delaware" }
            },
            new LegalStructure
            {
                StructureId = "CUSTODY-GB",
                StructureName = "UK Custody Account",
                StructureType = LegalStructureType.CustodyAccount,
                Jurisdiction = "GB",
                GoverningLaw = "CASS Rules",
                TotalValue = 600_000_000m,
                OwnershipType = OwnershipType.Custodial,
                IsBankruptcyRemote = true,
                BeneficialOwners = new List<string> { "UK Client Pool" },
                LegalOwners = new List<string> { "KoreNet UK Ltd" }
            },
            new LegalStructure
            {
                StructureId = "HOUSE-GLOBAL",
                StructureName = "House Operating Account",
                StructureType = LegalStructureType.HouseAccount,
                Jurisdiction = "ZA",
                GoverningLaw = "Companies Act",
                TotalValue = 200_000_000m,
                OwnershipType = OwnershipType.Legal,
                IsBankruptcyRemote = false,
                BeneficialOwners = new List<string> { "KoreNet Holdings" },
                LegalOwners = new List<string> { "KoreNet Holdings" }
            },
            new LegalStructure
            {
                StructureId = "ESCROW-MASTER",
                StructureName = "Master Escrow Account",
                StructureType = LegalStructureType.EscrowAccount,
                Jurisdiction = "ZA",
                GoverningLaw = "Escrow Agreement",
                TotalValue = 1_000_000_000m,
                OwnershipType = OwnershipType.Fiduciary,
                IsBankruptcyRemote = true,
                BeneficialOwners = new List<string> { "Escrow Beneficiaries" },
                LegalOwners = new List<string> { "KoreNet Escrow Agent" }
            }
        };
    }

    private async Task<decimal> GetTotalClientAssetsAsync(CancellationToken ct)
    {
        var clientVaultTypes = new[] { "Standard", "PayLockX", "Client" };
        return await _dataAccess.GetVaultBalanceByTypeAsync(clientVaultTypes, ct);
    }

    private async Task<decimal> GetTotalHouseAssetsAsync(CancellationToken ct)
    {
        var houseVaultTypes = new[] { "Treasury", "Institutional", "House", "Operating" };
        return await _dataAccess.GetVaultBalanceByTypeAsync(houseVaultTypes, ct);
    }

    private async Task<decimal> GetSegregatedClientAssetsAsync(CancellationToken ct)
    {
        var clientVaultTypes = new[] { "Standard", "PayLockX", "Client" };
        return await _dataAccess.GetVaultBalanceByTypeAsync(clientVaultTypes, ct);
    }

    private async Task<decimal> GetTotalAssetsAsync(CancellationToken ct)
    {
        return await _dataAccess.GetTotalVaultBalanceAsync(ct);
    }

    private async Task<decimal> GetBankruptcyRemoteAssetsAsync(CancellationToken ct)
    {
        var remoteVaultTypes = new[] { "Standard", "PayLockX", "Client", "Trust", "Escrow" };
        return await _dataAccess.GetVaultBalanceByTypeAsync(remoteVaultTypes, ct);
    }

    private async Task<decimal> GetTotalEstateValueAsync(CancellationToken ct)
    {
        return await _dataAccess.GetTotalVaultBalanceAsync(ct);
    }

    private async Task<decimal> GetJurisdictionalAssetsAsync(string jurisdiction, CancellationToken ct)
    {
        var currencyMap = new Dictionary<string, string[]>
        {
            ["ZA"] = new[] { "ZAR" },
            ["US"] = new[] { "USD" },
            ["GB"] = new[] { "GBP" },
            ["EU"] = new[] { "EUR" },
            ["SG"] = new[] { "SGD" },
            ["HK"] = new[] { "HKD" },
            ["AE"] = new[] { "AED" },
            ["AU"] = new[] { "AUD" },
            ["CN"] = new[] { "CNY" },
            ["UG"] = new[] { "UGX" }
        };
        
        if (currencyMap.TryGetValue(jurisdiction, out var currencies))
        {
            return await _dataAccess.GetVaultBalanceByCurrencyAsync(currencies, ct);
        }
        return 0m;
    }

    private async Task<decimal> GetJurisdictionalClientAssetsAsync(string jurisdiction, CancellationToken ct)
    {
        var currencyMap = new Dictionary<string, string[]>
        {
            ["ZA"] = new[] { "ZAR" },
            ["US"] = new[] { "USD" },
            ["GB"] = new[] { "GBP" },
            ["EU"] = new[] { "EUR" },
            ["SG"] = new[] { "SGD" },
            ["HK"] = new[] { "HKD" },
            ["AE"] = new[] { "AED" },
            ["AU"] = new[] { "AUD" },
            ["CN"] = new[] { "CNY" },
            ["UG"] = new[] { "UGX" }
        };
        
        if (currencyMap.TryGetValue(jurisdiction, out var currencies))
        {
            return await _dataAccess.GetVaultBalanceByCurrencyAsync(currencies, ct);
        }
        return 0m;
    }

    private static decimal ComputeLegalResilienceScore(LegalSurvivabilityState state)
    {
        var score = 100m;

        if (!state.SegregationStatus.IsProperlySegregated)
            score -= 30;

        if (state.SegregationStatus.Violations.Count > 0)
            score -= state.SegregationStatus.Violations.Count * 5;

        if (!state.BankruptcyRemoteness.IsRemote)
            score -= 20;

        score -= state.BankruptcyRemoteness.IdentifiedRisks.Count * 5;

        if (state.InsolvencyAnalysis.AverageClientRecoveryRate < 0.9m)
            score -= 15;

        return Math.Max(0, score) / 100m;
    }

    private static SurvivabilityStatus DetermineOverallStatus(LegalSurvivabilityState state)
    {
        if (!state.SegregationStatus.IsProperlySegregated)
            return SurvivabilityStatus.Critical;

        if (state.LegalResilienceScore < 0.5m)
            return SurvivabilityStatus.Critical;

        if (state.LegalResilienceScore < 0.7m)
            return SurvivabilityStatus.Warning;

        if (!state.BankruptcyRemoteness.IsRemote)
            return SurvivabilityStatus.Warning;

        if (state.InsolvencyAnalysis.AverageClientRecoveryRate < 0.95m)
            return SurvivabilityStatus.Warning;

        return SurvivabilityStatus.Healthy;
    }

    #endregion
}
