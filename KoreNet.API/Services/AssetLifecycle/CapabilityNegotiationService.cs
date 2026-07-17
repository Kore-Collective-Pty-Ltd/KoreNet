using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.AssetLifecycle;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.AssetLifecycle
{
    public class CapabilityContractOutput
    {
        public string ContractId { get; set; } = string.Empty;
        public string CapabilityContractJson { get; set; } = string.Empty;
        public string UpgradeRoadmapJson { get; set; } = string.Empty;
        public string RiskReportJson { get; set; } = string.Empty;
        public string SignatureHash { get; set; } = string.Empty;
    }

    public interface ICapabilityNegotiationService
    {
        Task<CapabilityContractOutput> NegotiateCapabilitiesAsync(string assetId, string actor, string ipAddress, string correlationId);
        Task<AssetCapabilityContractEntity> SignContractAsync(string contractId, string signer, string signatureHash, string ipAddress, string correlationId);
    }

    public class CapabilityNegotiationService : ICapabilityNegotiationService
    {
        private readonly FabricDbContext _db;
        private readonly IAssetLifecycleStateMachineService _stateMachine;
        private readonly ILogger<CapabilityNegotiationService> _logger;

        private static readonly Dictionary<string, string[]> SettlementRailsByType = new()
        {
            { AssetTypes.FIAT, new[] { "Fedwire", "SWIFT", "SEPA" } },
            { AssetTypes.TOKENIZED_DEPOSIT, new[] { "Blockchain", "Fedwire" } },
            { AssetTypes.STABLECOIN, new[] { "Blockchain" } },
            { AssetTypes.SECURITY_TOKEN, new[] { "Blockchain", "SWIFT" } },
            { AssetTypes.COMMODITY_TOKEN, new[] { "Blockchain", "SWIFT" } },
            { AssetTypes.REAL_WORLD_ASSET, new[] { "Blockchain", "SWIFT", "SEPA" } },
            { AssetTypes.NFT, new[] { "Blockchain" } },
            { AssetTypes.DERIVATIVE, new[] { "Blockchain", "Fedwire", "SWIFT" } },
            { AssetTypes.INTERNAL_CREDIT, new[] { "Internal" } },
            { AssetTypes.REWARD_POINT, new[] { "Internal" } },
        };

        private static readonly Dictionary<string, int> SettlementTimeouts = new()
        {
            { "Blockchain", 5 },
            { "Fedwire", 300 },
            { "SWIFT", 3600 },
            { "SEPA", 600 },
            { "Internal", 1 },
        };

        public CapabilityNegotiationService(FabricDbContext db, IAssetLifecycleStateMachineService stateMachine, ILogger<CapabilityNegotiationService> logger)
        {
            _db = db;
            _stateMachine = stateMachine;
            _logger = logger;
        }

        public async Task<CapabilityContractOutput> NegotiateCapabilitiesAsync(string assetId, string actor, string ipAddress, string correlationId)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {assetId} not found");

            var app = await _db.AssetApplications.FirstOrDefaultAsync(a => a.AssetId == assetId);

            var settlementRails = SettlementRailsByType.GetValueOrDefault(asset.AssetType, new[] { "Internal" });
            var isRegulated = asset.AssetClass == AssetClasses.REGULATED;
            var isRestricted = asset.AssetClass == AssetClasses.RESTRICTED;

            var capabilityContract = new
            {
                contractVersion = "1.0.0",
                assetId,
                assetType = asset.AssetType,
                assetClass = asset.AssetClass,
                settlementRails = Array.ConvertAll(settlementRails, r => new
                {
                    rail = r,
                    timeoutSeconds = SettlementTimeouts.GetValueOrDefault(r, 60),
                    enabled = true
                }),
                ledgerRequirements = new
                {
                    universalLedgerIntegration = true,
                    reconciliationFrequency = isRegulated ? "REAL_TIME" : "HOURLY",
                    auditRetentionDays = 2555,
                    immutableLog = true
                },
                reportingObligations = new
                {
                    supplyReports = true,
                    liquidityReports = true,
                    settlementVolume = true,
                    circulationReports = true,
                    complianceExports = isRegulated || isRestricted,
                    auditTrails = true,
                    frequency = isRegulated ? "DAILY" : "WEEKLY"
                },
                complianceControls = new
                {
                    kycRequired = isRegulated || isRestricted,
                    amlScreening = isRegulated || isRestricted,
                    fatfTravelRule = isRegulated,
                    baselIII = isRegulated,
                    jurisdictionValidation = true,
                    sanctionsScreening = isRegulated
                },
                monitoringControls = new
                {
                    supplyDriftDetection = true,
                    transferSpikeDetection = true,
                    redemptionPressureMonitoring = true,
                    pricingAnomalyDetection = asset.AssetType != AssetTypes.INTERNAL_CREDIT && asset.AssetType != AssetTypes.REWARD_POINT,
                    settlementFailureTracking = true,
                    liquidityImbalanceDetection = true,
                    ledgerDivergenceDetection = true
                },
                liquidityFeatures = new
                {
                    mintEnabled = true,
                    burnEnabled = true,
                    transferEnabled = true,
                    freezeEnabled = true,
                    throttleEnabled = true,
                    rebalanceEnabled = true,
                    unlockEnabled = true
                },
                monetisationPermissions = new
                {
                    collateralisation = isRegulated || asset.AssetClass == AssetClasses.STANDARD,
                    repoIssuance = isRegulated,
                    liquidityLeasing = true,
                    financingPrograms = isRegulated,
                    derivatives = isRegulated,
                    yieldDistribution = true
                },
                transferPermissions = new
                {
                    vaultToVault = true,
                    crossPlatform = asset.AssetType != AssetTypes.INTERNAL_CREDIT,
                    crossJurisdiction = isRegulated,
                    peerToPeer = asset.AssetClass == AssetClasses.STANDARD || asset.AssetClass == AssetClasses.EXPERIMENTAL
                },
                generatedAt = DateTime.UtcNow
            };

            var upgradeRoadmap = new
            {
                assetId,
                phases = new[]
                {
                    new { phase = 1, name = "Foundation", description = "Core ledger integration and basic operations", durationWeeks = 2 },
                    new { phase = 2, name = "Compliance", description = "Full compliance controls and reporting", durationWeeks = 4 },
                    new { phase = 3, name = "Monetisation", description = "Enable monetisation features", durationWeeks = 6 },
                    new { phase = 4, name = "Advanced", description = "Cross-platform and advanced features", durationWeeks = 8 }
                },
                generatedAt = DateTime.UtcNow
            };

            var riskReport = new
            {
                assetId,
                assetType = asset.AssetType,
                assetClass = asset.AssetClass,
                initialRiskScore = asset.AssetClass switch
                {
                    "REGULATED" => 75,
                    "RESTRICTED" => 55,
                    "STANDARD" => 65,
                    "EXPERIMENTAL" => 40,
                    _ => 50
                },
                initialRiskTier = asset.AssetClass switch
                {
                    "REGULATED" => "Stable",
                    "RESTRICTED" => "Moderate",
                    "STANDARD" => "Moderate",
                    "EXPERIMENTAL" => "High",
                    _ => "High"
                },
                riskFactors = new[]
                {
                    new { factor = "Jurisdiction", level = isRegulated ? "LOW" : "MEDIUM" },
                    new { factor = "Issuer", level = "PENDING_EVALUATION" },
                    new { factor = "Liquidity", level = "PRE_LIQUID" },
                    new { factor = "Settlement", level = settlementRails.Length > 1 ? "LOW" : "MEDIUM" },
                    new { factor = "Compliance", level = isRegulated ? "LOW" : "MEDIUM" },
                    new { factor = "Volatility", level = "PENDING_EVALUATION" }
                },
                generatedAt = DateTime.UtcNow
            };

            var contractJson = JsonSerializer.Serialize(capabilityContract, new JsonSerializerOptions { WriteIndented = true });
            var roadmapJson = JsonSerializer.Serialize(upgradeRoadmap, new JsonSerializerOptions { WriteIndented = true });
            var riskJson = JsonSerializer.Serialize(riskReport, new JsonSerializerOptions { WriteIndented = true });

            var signaturePayload = $"{contractJson}|{roadmapJson}|{riskJson}";
            var signatureHash = ComputeSha256(signaturePayload);

            var contractId = $"KORE-CAP-{Guid.NewGuid():N}".Substring(0, 34);
            var contractEntity = new AssetCapabilityContractEntity
            {
                ContractId = contractId,
                AssetId = assetId,
                Version = 1,
                SettlementRails = JsonSerializer.Serialize(settlementRails),
                LedgerRequirements = contractJson,
                ReportingObligations = JsonSerializer.Serialize(capabilityContract.reportingObligations),
                ComplianceControls = JsonSerializer.Serialize(capabilityContract.complianceControls),
                MonitoringControls = JsonSerializer.Serialize(capabilityContract.monitoringControls),
                LiquidityFeatures = JsonSerializer.Serialize(capabilityContract.liquidityFeatures),
                MonetisationPermissions = JsonSerializer.Serialize(capabilityContract.monetisationPermissions),
                TransferPermissions = JsonSerializer.Serialize(capabilityContract.transferPermissions),
                UpgradeRoadmap = roadmapJson,
                RiskReport = riskJson,
                ContractState = "GENERATED",
                ContractSignature = signatureHash,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };

            _db.AssetCapabilityContracts.Add(contractEntity);

            asset.CapabilityContractId = contractId;
            asset.UpdatedAt = DateTime.UtcNow;

            await _stateMachine.TransitionStateAsync(assetId, AssetLifecycleStates.NEGOTIATING, actor, "System", ipAddress, correlationId);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Capability contract {ContractId} generated for asset {AssetId}", contractId, assetId);

            return new CapabilityContractOutput
            {
                ContractId = contractId,
                CapabilityContractJson = contractJson,
                UpgradeRoadmapJson = roadmapJson,
                RiskReportJson = riskJson,
                SignatureHash = signatureHash
            };
        }

        public async Task<AssetCapabilityContractEntity> SignContractAsync(string contractId, string signer, string signatureHash, string ipAddress, string correlationId)
        {
            var contract = await _db.AssetCapabilityContracts.FirstOrDefaultAsync(c => c.ContractId == contractId);
            if (contract == null)
                throw new InvalidOperationException($"Contract {contractId} not found");

            if (contract.ContractState == "SIGNED")
                throw new InvalidOperationException($"Contract {contractId} is already signed");

            contract.ContractState = "SIGNED";
            contract.SignedBy = signer;
            contract.SignedAt = DateTime.UtcNow;
            contract.ContractSignature = signatureHash;
            contract.UpdatedAt = DateTime.UtcNow;

            await _stateMachine.TransitionStateAsync(contract.AssetId, AssetLifecycleStates.APPROVED, signer, "Compliance", ipAddress, correlationId);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Capability contract {ContractId} signed by {Signer} for asset {AssetId}", contractId, signer, contract.AssetId);
            return contract;
        }

        private static string ComputeSha256(string input)
        {
            using var sha = SHA256.Create();
            var bytes = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }
    }
}
