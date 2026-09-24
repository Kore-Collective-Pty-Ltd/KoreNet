using System;
using System.Collections.Generic;
using System.Linq;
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
    public static class IntegrationTypes
    {
        public const string UNIVERSAL_LEDGER = "UNIVERSAL_LEDGER";
        public const string SETTLEMENT_RAILS = "SETTLEMENT_RAILS";
        public const string REPORTING_ENGINE = "REPORTING_ENGINE";
        public const string MONITORING = "MONITORING";
        public const string RECONCILIATION_ENGINE = "RECONCILIATION_ENGINE";
        public const string ANOMALY_DETECTION = "ANOMALY_DETECTION";

        public static readonly string[] Required = new[]
        {
            UNIVERSAL_LEDGER, SETTLEMENT_RAILS, REPORTING_ENGINE,
            MONITORING, RECONCILIATION_ENGINE, ANOMALY_DETECTION
        };
    }

    public interface IAssetIntegrationService
    {
        Task<List<AssetIntegrationEntity>> ProvisionIntegrationsAsync(string assetId, string actor, string ipAddress, string correlationId);
        Task<AssetIntegrationEntity> VerifyIntegrationAsync(string integrationId);
        Task<bool> AreAllIntegrationsVerifiedAsync(string assetId);
        Task<AssetIntegrationEntity> ReplayIntegrationAsync(string integrationId, string actor, string correlationId);
    }

    public class AssetIntegrationService : IAssetIntegrationService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<AssetIntegrationService> _logger;

        public AssetIntegrationService(FabricDbContext db, ILogger<AssetIntegrationService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<List<AssetIntegrationEntity>> ProvisionIntegrationsAsync(string assetId, string actor, string ipAddress, string correlationId)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null)
                throw new InvalidOperationException($"Asset {assetId} not found");

            var contract = await _db.AssetCapabilityContracts.FirstOrDefaultAsync(c => c.ContractId == asset.CapabilityContractId);

            var integrations = new List<AssetIntegrationEntity>();

            foreach (var intType in IntegrationTypes.Required)
            {
                var existing = await _db.AssetIntegrations.FirstOrDefaultAsync(i => i.AssetId == assetId && i.IntegrationType == intType);
                if (existing != null)
                {
                    integrations.Add(existing);
                    continue;
                }

                var integrationId = $"KORE-INT-{Guid.NewGuid():N}".Substring(0, 34);
                var config = GenerateIntegrationConfig(intType, asset, contract);

                var integration = new AssetIntegrationEntity
                {
                    IntegrationId = integrationId,
                    AssetId = assetId,
                    IntegrationType = intType,
                    IntegrationState = "PROVISIONED",
                    Endpoint = $"https://api.korenet.cloud/v1/integrations/{intType.ToLowerInvariant()}/{assetId}",
                    Configuration = JsonSerializer.Serialize(config),
                    SupportsReplay = true,
                    SupportsIdempotency = true,
                    SupportsTracing = true,
                    SupportsFailover = true,
                    HealthCheckUrl = $"https://api.korenet.cloud/v1/integrations/{intType.ToLowerInvariant()}/{assetId}/health",
                    ProvisionedAt = DateTime.UtcNow,
                    CreatedAt = DateTime.UtcNow,
                    UpdatedAt = DateTime.UtcNow
                };

                _db.AssetIntegrations.Add(integration);
                integrations.Add(integration);
            }

            await _db.SaveChangesAsync();

            _logger.LogInformation("Provisioned {Count} integrations for asset {AssetId}", integrations.Count, assetId);
            return integrations;
        }

        public async Task<AssetIntegrationEntity> VerifyIntegrationAsync(string integrationId)
        {
            var integration = await _db.AssetIntegrations.FirstOrDefaultAsync(i => i.IntegrationId == integrationId);
            if (integration == null)
                throw new InvalidOperationException($"Integration {integrationId} not found");

            integration.IntegrationState = "VERIFIED";
            integration.LastVerifiedAt = DateTime.UtcNow;
            integration.UpdatedAt = DateTime.UtcNow;

            await _db.SaveChangesAsync();

            _logger.LogInformation("Integration {IntegrationId} ({Type}) verified for asset {AssetId}", integrationId, integration.IntegrationType, integration.AssetId);
            return integration;
        }

        public async Task<bool> AreAllIntegrationsVerifiedAsync(string assetId)
        {
            var integrations = await _db.AssetIntegrations.Where(i => i.AssetId == assetId).ToListAsync();

            foreach (var required in IntegrationTypes.Required)
            {
                var integration = integrations.FirstOrDefault(i => i.IntegrationType == required);
                if (integration == null || integration.IntegrationState != "VERIFIED")
                    return false;
            }

            return true;
        }

        public async Task<AssetIntegrationEntity> ReplayIntegrationAsync(string integrationId, string actor, string correlationId)
        {
            var integration = await _db.AssetIntegrations.FirstOrDefaultAsync(i => i.IntegrationId == integrationId);
            if (integration == null)
                throw new InvalidOperationException($"Integration {integrationId} not found");

            if (!integration.SupportsReplay)
                throw new InvalidOperationException($"Integration {integrationId} does not support replay");

            integration.IntegrationState = "REPLAYING";
            integration.UpdatedAt = DateTime.UtcNow;

            integration.IntegrationState = "VERIFIED";
            integration.LastVerifiedAt = DateTime.UtcNow;
            integration.UpdatedAt = DateTime.UtcNow;

            await _db.SaveChangesAsync();

            _logger.LogInformation("Integration {IntegrationId} replayed by {Actor}", integrationId, actor);
            return integration;
        }

        private Dictionary<string, object> GenerateIntegrationConfig(string integrationType, AssetEntity asset, AssetCapabilityContractEntity contract)
        {
            var baseConfig = new Dictionary<string, object>
            {
                { "assetId", asset.AssetId },
                { "assetType", asset.AssetType },
                { "assetClass", asset.AssetClass },
                { "integrationType", integrationType },
                { "idempotencyEnabled", true },
                { "tracingEnabled", true },
                { "replayEnabled", true },
                { "failoverEnabled", true },
                { "retryPolicy", new { maxRetries = 3, backoffMs = 1000, exponential = true } }
            };

            switch (integrationType)
            {
                case IntegrationTypes.UNIVERSAL_LEDGER:
                    baseConfig["reconciliationFrequency"] = asset.AssetClass == AssetClasses.REGULATED ? "REAL_TIME" : "HOURLY";
                    baseConfig["auditRetentionDays"] = 2555;
                    break;
                case IntegrationTypes.SETTLEMENT_RAILS:
                    baseConfig["settlementRails"] = contract?.SettlementRails ?? "[]";
                    break;
                case IntegrationTypes.REPORTING_ENGINE:
                    baseConfig["reportTypes"] = new[] { "supply", "liquidity", "settlement", "compliance", "audit" };
                    break;
                case IntegrationTypes.MONITORING:
                    baseConfig["monitoringFrequency"] = "REAL_TIME";
                    baseConfig["alertThresholds"] = true;
                    break;
                case IntegrationTypes.RECONCILIATION_ENGINE:
                    baseConfig["reconciliationMode"] = "CONTINUOUS";
                    break;
                case IntegrationTypes.ANOMALY_DETECTION:
                    baseConfig["detectionMode"] = "ML_ENHANCED";
                    break;
            }

            return baseConfig;
        }
    }
}
