using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.AssetLifecycle;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.AssetLifecycle
{
    public class GoLiveGateResult
    {
        public string AssetId { get; set; } = string.Empty;
        public bool Passed { get; set; }
        public List<GoLiveGateCheck> Checks { get; set; } = new();
        public DateTime EvaluatedAt { get; set; }
        public string Summary { get; set; } = string.Empty;
    }

    public class GoLiveGateCheck
    {
        public string CheckName { get; set; } = string.Empty;
        public bool Passed { get; set; }
        public string Detail { get; set; } = string.Empty;
    }

    public interface IGoLiveGateService
    {
        Task<GoLiveGateResult> EvaluateGoLiveReadinessAsync(string assetId);
        Task<AssetEntity> ActivateAssetAsync(string assetId, string actor, string ipAddress, string correlationId);
    }

    public class GoLiveGateService : IGoLiveGateService
    {
        private readonly FabricDbContext _db;
        private readonly IAssetLifecycleStateMachineService _stateMachine;
        private readonly IAssetIntegrationService _integrations;
        private readonly ILogger<GoLiveGateService> _logger;

        public GoLiveGateService(
            FabricDbContext db,
            IAssetLifecycleStateMachineService stateMachine,
            IAssetIntegrationService integrations,
            ILogger<GoLiveGateService> logger)
        {
            _db = db;
            _stateMachine = stateMachine;
            _integrations = integrations;
            _logger = logger;
        }

        public async Task<GoLiveGateResult> EvaluateGoLiveReadinessAsync(string assetId)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {assetId} not found");

            var checks = new List<GoLiveGateCheck>();

            var contractCheck = await CheckCapabilityContractSigned(asset);
            checks.Add(contractCheck);

            var liquidityCheck = await CheckLiquidityValidated(asset);
            checks.Add(liquidityCheck);

            var monitoringCheck = await CheckMonitoringActive(asset);
            checks.Add(monitoringCheck);

            var reportingCheck = await CheckReportingWorking(asset);
            checks.Add(reportingCheck);

            var integrationsCheck = await CheckIntegrationsVerified(asset);
            checks.Add(integrationsCheck);

            var policiesCheck = await CheckPoliciesSatisfied(asset);
            checks.Add(policiesCheck);

            var rollbackCheck = await CheckRollbackTested(asset);
            checks.Add(rollbackCheck);

            var allPassed = checks.All(c => c.Passed);
            var failedCount = checks.Count(c => !c.Passed);

            var result = new GoLiveGateResult
            {
                AssetId = assetId,
                Passed = allPassed,
                Checks = checks,
                EvaluatedAt = DateTime.UtcNow,
                Summary = allPassed
                    ? "All go-live gate checks passed. Asset is ready for activation."
                    : $"{failedCount} of {checks.Count} go-live gate checks failed. Asset cannot be activated."
            };

            var auditLog = new AssetAuditLogEntity
            {
                AssetId = assetId,
                Action = "GO_LIVE_GATE_EVALUATION",
                Actor = "SYSTEM",
                ActorRole = "GoLiveGate",
                FromState = asset.LifecycleState,
                ToState = asset.LifecycleState,
                Detail = JsonSerializer.Serialize(new { passed = allPassed, checks = checks.Select(c => new { c.CheckName, c.Passed }) }),
                IpAddress = "internal",
                CorrelationId = Guid.NewGuid().ToString(),
                IsImmutable = true,
                RetentionExpiresAt = DateTime.UtcNow.AddDays(2555),
                OccurredAt = DateTime.UtcNow
            };

            _db.AssetAuditLog.Add(auditLog);
            await _db.SaveChangesAsync();

            _logger.LogInformation("Go-live gate evaluation for asset {AssetId}: {Result} ({Passed}/{Total} checks passed)",
                assetId, allPassed ? "PASSED" : "FAILED", checks.Count - failedCount, checks.Count);

            return result;
        }

        public async Task<AssetEntity> ActivateAssetAsync(string assetId, string actor, string ipAddress, string correlationId)
        {
            var gateResult = await EvaluateGoLiveReadinessAsync(assetId);
            if (!gateResult.Passed)
            {
                var failures = gateResult.Checks.Where(c => !c.Passed).Select(c => c.CheckName);
                throw new InvalidOperationException($"Go-live gate failed. Failed checks: {string.Join(", ", failures)}");
            }

            var asset = await _stateMachine.TransitionStateAsync(assetId, AssetLifecycleStates.ACTIVE, actor, "Compliance", ipAddress, correlationId);

            _logger.LogInformation("Asset {AssetId} activated via go-live gate by {Actor}", assetId, actor);
            return asset;
        }

        private async Task<GoLiveGateCheck> CheckCapabilityContractSigned(AssetEntity asset)
        {
            if (string.IsNullOrEmpty(asset.CapabilityContractId))
                return new GoLiveGateCheck { CheckName = "CapabilityContractSigned", Passed = false, Detail = "No capability contract assigned" };

            var contract = await _db.AssetCapabilityContracts.FirstOrDefaultAsync(c => c.ContractId == asset.CapabilityContractId);
            if (contract == null)
                return new GoLiveGateCheck { CheckName = "CapabilityContractSigned", Passed = false, Detail = "Capability contract not found" };

            var signed = contract.ContractState == "SIGNED";
            return new GoLiveGateCheck
            {
                CheckName = "CapabilityContractSigned",
                Passed = signed,
                Detail = signed ? $"Contract {contract.ContractId} signed by {contract.SignedBy} at {contract.SignedAt}" : $"Contract state is {contract.ContractState}, not SIGNED"
            };
        }

        private async Task<GoLiveGateCheck> CheckLiquidityValidated(AssetEntity asset)
        {
            if (string.IsNullOrEmpty(asset.LiquidityProfileId))
                return new GoLiveGateCheck { CheckName = "LiquidityValidated", Passed = false, Detail = "No liquidity profile assigned" };

            var profile = await _db.AssetLiquidityProfiles.FirstOrDefaultAsync(p => p.ProfileId == asset.LiquidityProfileId);
            if (profile == null)
                return new GoLiveGateCheck { CheckName = "LiquidityValidated", Passed = false, Detail = "Liquidity profile not found" };

            var valid = profile.LiquidityState != LiquidityStates.DISSOLVED && profile.TotalLiquidity >= 0;
            return new GoLiveGateCheck
            {
                CheckName = "LiquidityValidated",
                Passed = valid,
                Detail = valid ? $"Liquidity state: {profile.LiquidityState}, total: {profile.TotalLiquidity}" : $"Invalid liquidity state: {profile.LiquidityState}"
            };
        }

        private async Task<GoLiveGateCheck> CheckMonitoringActive(AssetEntity asset)
        {
            var monitoringIntegration = await _db.AssetIntegrations
                .FirstOrDefaultAsync(i => i.AssetId == asset.AssetId && i.IntegrationType == IntegrationTypes.MONITORING);

            var active = monitoringIntegration != null && monitoringIntegration.IntegrationState == "VERIFIED";
            return new GoLiveGateCheck
            {
                CheckName = "MonitoringActive",
                Passed = active,
                Detail = active ? "Monitoring integration verified and active" : "Monitoring integration not verified"
            };
        }

        private async Task<GoLiveGateCheck> CheckReportingWorking(AssetEntity asset)
        {
            var reportingIntegration = await _db.AssetIntegrations
                .FirstOrDefaultAsync(i => i.AssetId == asset.AssetId && i.IntegrationType == IntegrationTypes.REPORTING_ENGINE);

            var working = reportingIntegration != null && reportingIntegration.IntegrationState == "VERIFIED";
            return new GoLiveGateCheck
            {
                CheckName = "ReportingWorking",
                Passed = working,
                Detail = working ? "Reporting engine integration verified" : "Reporting engine integration not verified"
            };
        }

        private async Task<GoLiveGateCheck> CheckIntegrationsVerified(AssetEntity asset)
        {
            var allVerified = await _integrations.AreAllIntegrationsVerifiedAsync(asset.AssetId);
            return new GoLiveGateCheck
            {
                CheckName = "IntegrationsVerified",
                Passed = allVerified,
                Detail = allVerified ? "All required integrations verified" : "Some integrations are not verified"
            };
        }

        private async Task<GoLiveGateCheck> CheckPoliciesSatisfied(AssetEntity asset)
        {
            var hasRiskScore = await _db.AssetRiskScores.AnyAsync(r => r.AssetId == asset.AssetId);
            var passed = hasRiskScore || asset.AssetClass == AssetClasses.EXPERIMENTAL;
            return new GoLiveGateCheck
            {
                CheckName = "PoliciesSatisfied",
                Passed = passed,
                Detail = passed ? "Risk evaluation completed and policies satisfied" : "No risk evaluation found for asset"
            };
        }

        private async Task<GoLiveGateCheck> CheckRollbackTested(AssetEntity asset)
        {
            var hasRollbackLog = await _db.AssetAuditLog
                .AnyAsync(a => a.AssetId == asset.AssetId && (a.Action == "ROLLBACK_TEST" || a.ToState == AssetLifecycleStates.ROLLED_BACK));

            var passed = hasRollbackLog || asset.AssetClass == AssetClasses.EXPERIMENTAL;
            return new GoLiveGateCheck
            {
                CheckName = "RollbackTested",
                Passed = passed,
                Detail = passed ? "Rollback testing completed" : "No rollback test evidence found"
            };
        }
    }
}
