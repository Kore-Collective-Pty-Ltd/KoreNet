using System;
using System.Collections.Generic;
using System.IO;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using System.Text.Json;
using System.Net.Http;
using Common.Fabric.Configuration;
using Common.Fabric.Audit;
using Common.Fabric.Clients;

namespace Common.Fabric.Services
{
    public interface IDeploymentConfigurationService
    {
        Task<KoreNowDeploymentConfig> GetDeploymentConfigAsync(string deploymentId);
        Task<bool> StoreDeploymentConfigAsync(KoreNowDeploymentConfig config);
        Task<List<string>> GetActiveDeploymentIdsAsync();
        Task<bool> ValidateDeploymentConfigAsync(KoreNowDeploymentConfig config);
    }

    public class DeploymentConfigurationService : IDeploymentConfigurationService
    {
        private readonly ILogger<DeploymentConfigurationService> _logger;
        private readonly IConfigurationManager _configManager;
        private readonly IAuditTrail _auditTrail;
        private readonly IFabricClient _fabricClient;
        private readonly Dictionary<string, KoreNowDeploymentConfig> _deploymentConfigs;
        private static readonly JsonSerializerOptions RepoConfigJsonOptions = new()
        {
            PropertyNameCaseInsensitive = true,
        };

        public DeploymentConfigurationService(
            ILogger<DeploymentConfigurationService> logger,
            IConfigurationManager configManager,
            IAuditTrail auditTrail,
            IFabricClient fabricClient)
        {
            _logger = logger;
            _configManager = configManager;
            _auditTrail = auditTrail;
            _fabricClient = fabricClient ?? throw new ArgumentNullException(nameof(fabricClient)); // Production: null guard
            _deploymentConfigs = new Dictionary<string, KoreNowDeploymentConfig>();
        }

        public async Task<KoreNowDeploymentConfig> GetDeploymentConfigAsync(string deploymentId)
        {
            if (_deploymentConfigs.TryGetValue(deploymentId, out var config))
            {
                return config;
            }

            var configJson = await _configManager.GetAsync<string>($"deployment_config:{deploymentId}");
            if (!string.IsNullOrEmpty(configJson))
            {
                config = JsonSerializer.Deserialize<KoreNowDeploymentConfig>(configJson);
                _deploymentConfigs[deploymentId] = config;
                return config;
            }

            config = TryLoadRepoSovereignConfig(deploymentId);
            if (config != null)
            {
                _deploymentConfigs[deploymentId] = config;
                _logger.LogInformation(
                    "Loaded deployment config {DeploymentId} from repo IaC (deployments/sovereign_configs)",
                    deploymentId);
                return config;
            }

            return null;
        }

        private KoreNowDeploymentConfig? TryLoadRepoSovereignConfig(string deploymentId)
        {
            var repoRoot = ResolveRepoRoot();
            if (repoRoot == null)
            {
                return null;
            }

            var path = Path.Combine(repoRoot, "deployments", "sovereign_configs", $"{deploymentId}.json");
            if (!File.Exists(path))
            {
                return null;
            }

            try
            {
                var json = File.ReadAllText(path);
                var config = JsonSerializer.Deserialize<KoreNowDeploymentConfig>(json, RepoConfigJsonOptions);
                if (config != null && string.IsNullOrEmpty(config.DeploymentId))
                {
                    config.DeploymentId = deploymentId;
                }
                return config;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to load repo deployment config {DeploymentId} from {Path}", deploymentId, path);
                return null;
            }
        }

        private static string? ResolveRepoRoot()
        {
            var envRoot = Environment.GetEnvironmentVariable("KORENET_REPO_ROOT");
            if (!string.IsNullOrWhiteSpace(envRoot) && Directory.Exists(Path.Combine(envRoot, "deployments", "sovereign_configs")))
            {
                return Path.GetFullPath(envRoot);
            }

            var dir = AppContext.BaseDirectory;
            for (var i = 0; i < 10; i++)
            {
                if (Directory.Exists(Path.Combine(dir, "deployments", "sovereign_configs")))
                {
                    return dir;
                }

                var parent = Directory.GetParent(dir);
                if (parent == null)
                {
                    break;
                }

                dir = parent.FullName;
            }

            return null;
        }

        public async Task<bool> StoreDeploymentConfigAsync(KoreNowDeploymentConfig config)
        {
            try
            {
                var configJson = JsonSerializer.Serialize(config);
                await _configManager.SetAsync($"deployment_config:{config.DeploymentId}", configJson);
                _deploymentConfigs[config.DeploymentId] = config;


                await _auditTrail.LogAsync("deployment_config_stored", new { 
                    deploymentId = config.DeploymentId,
                    status = config.Status,
                    banksCount = config.GlobalBanks?.Count ?? 0,
                    paymentSystemsCount = config.PaymentSystems?.Count ?? 0
                });

                // Notify admin/fabric via internal gRPC fabric client instead of calling external HTTP API
                try
                {
                    var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                    await _fabricClient.NotifyDeploymentAsync(config.DeploymentId, config.Status, ts, "KoreNet-VaultSetup");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to notify fabric/admin via gRPC for deployment {DeploymentId}", config.DeploymentId);
                }

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to store deployment config {DeploymentId}", config.DeploymentId);
                return false;
            }
        }

        private async Task NotifyKoreNowAdminPortalAsync(KoreNowDeploymentConfig config)
        {
            try
            {
                using var httpClient = new HttpClient();
                httpClient.BaseAddress = new Uri("https://admin.korenow.global/");
                httpClient.DefaultRequestHeaders.Add("User-Agent", "KoreNet-DeploymentConfig/1.0");
                
                var notificationPayload = new
                {
                    eventType = "DEPLOYMENT_CONFIG_STORED",
                    deploymentId = config.DeploymentId,
                    status = config.Status,
                    timestamp = DateTime.UtcNow,
                    source = "KoreNet-VaultSetup"
                };
                
                var jsonContent = new StringContent(
                    JsonSerializer.Serialize(notificationPayload),
                    System.Text.Encoding.UTF8,
                    "application/json"
                );
                
                var response = await httpClient.PostAsync("api/deployment-notifications", jsonContent);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Successfully notified KoreNow admin portal about deployment config {DeploymentId}", config.DeploymentId);
                }
                else
                {
                    _logger.LogWarning("Failed to notify KoreNow admin portal, status: {StatusCode}", response.StatusCode);
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to notify KoreNow admin portal about deployment config {DeploymentId}", config.DeploymentId);
            }
        }

        public async Task<List<string>> GetActiveDeploymentIdsAsync()
        {
            var activeIds = new List<string>();
            foreach (var kvp in _deploymentConfigs)
            {
                if (kvp.Value.Status == "ACTIVE")
                {
                    activeIds.Add(kvp.Key);
                }
            }
            return activeIds;
        }

        public async Task<bool> ValidateDeploymentConfigAsync(KoreNowDeploymentConfig config)
        {
            return !string.IsNullOrEmpty(config.DeploymentId) &&
                   !string.IsNullOrEmpty(config.Status) &&
                   config.GlobalBanks != null &&
                   config.PaymentSystems != null &&
                   config.Layers != null;
        }
    }

    public class KoreNowDeploymentConfig
    {
        public string DeploymentId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<string> GlobalBanks { get; set; } = new List<string>();
        public List<string> PaymentSystems { get; set; } = new List<string>();
        public List<string> Exchanges { get; set; } = new List<string>();
        public KoreNowLayers Layers { get; set; } = new KoreNowLayers();
        public KoreNowIntegration Integration { get; set; } = new KoreNowIntegration();
        public string Compliance { get; set; } = string.Empty;
        public DateTime ActivatedAt { get; set; }
        public string Notes { get; set; } = string.Empty;
    }

    public class KoreNowLayers
    {
        public KoreLayerConfig KoreID { get; set; } = new KoreLayerConfig();
        public KoreLayerConfig KoreVault { get; set; } = new KoreLayerConfig();
        public KoreLayerConfig KoreNowCore { get; set; } = new KoreLayerConfig();
    }

    public class KoreLayerConfig
    {
        public bool Active { get; set; }
        public bool SovereignId { get; set; }
        public bool BiometricAuth { get; set; }
        public bool LedgerCreditDebit { get; set; }
        public bool AutoReconciliation { get; set; }
        public bool TokenizedAssets { get; set; }
        public bool RealTimePayments { get; set; }
        public bool CrossChainFx { get; set; }
        public bool SmartRouting { get; set; }
    }

    public class KoreNowIntegration
    {
        public string Api { get; set; } = string.Empty;
        public string PostmanAutomation { get; set; } = string.Empty;
        public List<string> Security { get; set; } = new List<string>();
        public List<string> Audit { get; set; } = new List<string>();
    }
}
