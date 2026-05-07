using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IAdvancedConfigMapService
    {
        Task<ConfigMapResult> CreateConfigMapAsync(string name, Dictionary<string, string> data);
        Task<ConfigMapResult> UpdateConfigMapAsync(string name, Dictionary<string, string> data);
        Task<Dictionary<string, string>> GetConfigMapAsync(string name);
        Task<bool> DeleteConfigMapAsync(string name);
        Task<List<ConfigMapInfo>> ListConfigMapsAsync(string namespaceFilter = null);
        Task<ConfigValidationResult> ValidateConfigAsync(string configMapName);
    }

    public class AdvancedConfigMapService : IAdvancedConfigMapService
    {
        private readonly ILogger<AdvancedConfigMapService> _logger;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions ConfigTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(30) };
        private static string CfgKey(string name) => $"configmap:{name}";

        private static readonly IReadOnlyDictionary<string, Dictionary<string, string>> _defaultConfigs =
            new Dictionary<string, Dictionary<string, string>>
            {
                ["korenet-global-config"] = new() { ["ENVIRONMENT"] = "production", ["LOG_LEVEL"] = "Information", ["API_VERSION"] = "7.7.7", ["ENABLE_METRICS"] = "true", ["ENABLE_TRACING"] = "true" },
                ["vault-config"] = new() { ["VAULT_MODE"] = "PRODUCTION", ["MAX_VAULT_SIZE"] = "1000000000", ["ENABLE_ENCRYPTION"] = "true", ["BACKUP_ENABLED"] = "true" },
                ["blockchain-config"] = new() { ["BLOCKCHAIN_MODE"] = "PRODUCTION", ["BRIDGE_MODE"] = "production", ["ENABLE_BRIDGES"] = "true", ["CONSENSUS_ALGORITHM"] = "PoS" },
                ["monitoring-config"] = new() { ["METRICS_INTERVAL_SECONDS"] = "30", ["HEALTH_CHECK_INTERVAL_SECONDS"] = "60", ["ENABLE_ALERTING"] = "true", ["ALERT_THRESHOLD_CPU"] = "80", ["ALERT_THRESHOLD_MEMORY"] = "85" }
            };

        public AdvancedConfigMapService(ILogger<AdvancedConfigMapService> logger, IDistributedCache cache)
        {
            _logger = logger;
            _cache = cache;
        }

        private async Task<Dictionary<string, string>> GetCachedAsync(string name)
        {
            var raw = await _cache.GetStringAsync(CfgKey(name));
            if (raw != null) return JsonSerializer.Deserialize<Dictionary<string, string>>(raw);
            if (_defaultConfigs.TryGetValue(name, out var def)) return new Dictionary<string, string>(def);
            return null;
        }

        private async Task SetCachedAsync(string name, Dictionary<string, string> data)
            => await _cache.SetStringAsync(CfgKey(name), JsonSerializer.Serialize(data), ConfigTtl);

        public async Task<ConfigMapResult> CreateConfigMapAsync(string name, Dictionary<string, string> data)
        {
            _logger.LogInformation("Creating ConfigMap: {Name}", name);
            if (await GetCachedAsync(name) != null)
                return new ConfigMapResult { Success = false, Message = $"ConfigMap {name} already exists", ConfigMapName = name };
            await SetCachedAsync(name, data);
            return new ConfigMapResult { Success = true, Message = $"ConfigMap {name} created successfully", ConfigMapName = name, KeyCount = data.Count };
        }

        public async Task<ConfigMapResult> UpdateConfigMapAsync(string name, Dictionary<string, string> data)
        {
            _logger.LogInformation("Updating ConfigMap: {Name}", name);
            if (await GetCachedAsync(name) == null)
                return new ConfigMapResult { Success = false, Message = $"ConfigMap {name} not found", ConfigMapName = name };
            await SetCachedAsync(name, data);
            return new ConfigMapResult { Success = true, Message = $"ConfigMap {name} updated successfully", ConfigMapName = name, KeyCount = data.Count };
        }

        public async Task<Dictionary<string, string>> GetConfigMapAsync(string name)
        {
            _logger.LogDebug("Retrieving ConfigMap: {Name}", name);
            return await GetCachedAsync(name) ?? new Dictionary<string, string>();
        }

        public async Task<bool> DeleteConfigMapAsync(string name)
        {
            _logger.LogInformation("Deleting ConfigMap: {Name}", name);
            if (await GetCachedAsync(name) == null) return false;
            await _cache.RemoveAsync(CfgKey(name));
            return true;
        }

        public async Task<List<ConfigMapInfo>> ListConfigMapsAsync(string namespaceFilter = null)
        {
            _logger.LogDebug("Listing ConfigMaps");
            var names = _defaultConfigs.Keys.ToList();
            return await Task.FromResult(names.Select(n => new ConfigMapInfo
            {
                Name = n,
                Namespace = namespaceFilter ?? "korenet",
                KeyCount = _defaultConfigs[n].Count,
                CreatedAt = DateTime.UtcNow.AddDays(-30),
                LastModified = DateTime.UtcNow
            }).ToList());
        }

        public async Task<ConfigValidationResult> ValidateConfigAsync(string configMapName)
        {
            _logger.LogInformation("Validating ConfigMap: {Name}", configMapName);
            var result = new ConfigValidationResult { ConfigMapName = configMapName, IsValid = true, ValidationErrors = new(), ValidationWarnings = new() };
            var config = await GetCachedAsync(configMapName);
            if (config == null)
            {
                result.IsValid = false;
                result.ValidationErrors.Add($"ConfigMap {configMapName} not found");
                return result;
            }
            if (configMapName.Contains("blockchain") && !config.ContainsKey("BLOCKCHAIN_MODE"))
                result.ValidationWarnings.Add("BLOCKCHAIN_MODE not set, using default");
            if (configMapName.Contains("vault") && !config.ContainsKey("VAULT_MODE"))
                result.ValidationWarnings.Add("VAULT_MODE not set, using default");
            return result;
        }
    }

    public class ConfigMapResult
    {
        public bool Success { get; set; }
        public string Message { get; set; }
        public string ConfigMapName { get; set; }
        public int KeyCount { get; set; }
    }

    public class ConfigMapInfo
    {
        public string Name { get; set; }
        public string Namespace { get; set; }
        public int KeyCount { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime LastModified { get; set; }
    }

    public class ConfigValidationResult
    {
        public string ConfigMapName { get; set; }
        public bool IsValid { get; set; }
        public List<string> ValidationErrors { get; set; }
        public List<string> ValidationWarnings { get; set; }
    }
}
