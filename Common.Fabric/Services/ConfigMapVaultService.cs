using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Threading.Tasks;

namespace Common.Fabric.Services
{
    public interface IConfigMapVaultService
    {
        Task<Dictionary<string, VaultConfigEntry>> LoadVaultMappingsAsync();
        Task<bool> UpdateVaultStatusAsync(string vaultName, string newStatus);
        Task<VaultConfigEntry?> GetVaultConfigAsync(string vaultName);
    }

    public class VaultConfigEntry
    {
        public string VaultName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string[] LocalIds { get; set; } = Array.Empty<string>();
        public DateTime LastUpdated { get; set; } = DateTime.UtcNow;
    }

    public class ConfigMapVaultService : IConfigMapVaultService
    {
        private readonly IConfiguration _configuration;
        private readonly ILogger<ConfigMapVaultService> _logger;
        private readonly string _configMapPath;
        private Dictionary<string, VaultConfigEntry> _cachedVaultMappings = new();
        private DateTime _lastCacheUpdate = DateTime.MinValue;
        private readonly TimeSpan _cacheExpiry = TimeSpan.FromMinutes(5);

        public ConfigMapVaultService(IConfiguration configuration, ILogger<ConfigMapVaultService> logger)
        {
            _configuration = configuration;
            _logger = logger;
            _configMapPath = _configuration["KOREVAULT_CONFIGMAP_PATH"] ?? "/etc/korevault/vaults";
        }

        public async Task<Dictionary<string, VaultConfigEntry>> LoadVaultMappingsAsync()
        {
            try
            {
                if (_cachedVaultMappings.Any() && DateTime.UtcNow - _lastCacheUpdate < _cacheExpiry)
                {
                    _logger.LogDebug("Returning cached vault mappings");
                    return _cachedVaultMappings;
                }

                if (!File.Exists(_configMapPath))
                {
                    _logger.LogWarning("ConfigMap vault file not found at {Path}, using fallback mappings", _configMapPath);
                    return GetFallbackVaultMappings();
                }

                var configMapContent = await File.ReadAllTextAsync(_configMapPath);
                var vaultMappings = ParseVaultMappings(configMapContent);

                _cachedVaultMappings = vaultMappings;
                _lastCacheUpdate = DateTime.UtcNow;

                _logger.LogInformation("Loaded {Count} vault mappings from ConfigMap", vaultMappings.Count);
                return vaultMappings;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to load vault mappings from ConfigMap, using fallback");
                return GetFallbackVaultMappings();
            }
        }

        public async Task<bool> UpdateVaultStatusAsync(string vaultName, string newStatus)
        {
            try
            {
                var vaultMappings = await LoadVaultMappingsAsync();

                if (!vaultMappings.ContainsKey(vaultName))
                {
                    _logger.LogWarning("Vault {VaultName} not found in ConfigMap", vaultName);
                    return false;
                }

                var vaultEntry = vaultMappings[vaultName];
                var oldStatus = vaultEntry.Status;
                vaultEntry.Status = newStatus;
                vaultEntry.LastUpdated = DateTime.UtcNow;

                _cachedVaultMappings[vaultName] = vaultEntry;

                _logger.LogInformation("Updated vault {VaultName} status from {OldStatus} to {NewStatus}",
                    vaultName, oldStatus, newStatus);

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update vault status for {VaultName}", vaultName);
                return false;
            }
        }

        public async Task<VaultConfigEntry?> GetVaultConfigAsync(string vaultName)
        {
            try
            {
                var vaultMappings = await LoadVaultMappingsAsync();
                return vaultMappings.TryGetValue(vaultName, out var entry) ? entry : null;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get vault config for {VaultName}", vaultName);
                return null;
            }
        }

        private Dictionary<string, VaultConfigEntry> ParseVaultMappings(string configMapContent)
        {
            var vaultMappings = new Dictionary<string, VaultConfigEntry>();
            var lines = configMapContent.Split('\n', StringSplitOptions.RemoveEmptyEntries);

            foreach (var line in lines)
            {
                var trimmedLine = line.Trim();
                if (string.IsNullOrEmpty(trimmedLine) || trimmedLine.StartsWith("#"))
                    continue;

                var parts = trimmedLine.Split('=', 2);
                if (parts.Length != 2)
                    continue;

                var vaultName = parts[0].Trim();
                var statusAndIds = parts[1].Trim();
                var statusParts = statusAndIds.Split(':', 2);

                if (statusParts.Length != 2)
                    continue;

                var status = statusParts[0].Trim();
                var localIds = statusParts[1].Split(',', StringSplitOptions.RemoveEmptyEntries)
                    .Select(id => id.Trim())
                    .ToArray();

                vaultMappings[vaultName] = new VaultConfigEntry
                {
                    VaultName = vaultName,
                    Status = status,
                    LocalIds = localIds,
                    LastUpdated = DateTime.UtcNow
                };
            }

            return vaultMappings;
        }

        private Dictionary<string, VaultConfigEntry> GetFallbackVaultMappings()
        {
            return new Dictionary<string, VaultConfigEntry>
            {
                ["NBD"] = new VaultConfigEntry { VaultName = "NBD", Status = "SYNCED", LocalIds = new[] { "NBD-VAULT-202508-0097745-AE" } },
                ["Sasfin"] = new VaultConfigEntry { VaultName = "Sasfin", Status = "SYNCED", LocalIds = new[] { "SASF-VAULT-202508-001", "SASF-VAULT-202508-002" } },
                ["Capitec"] = new VaultConfigEntry { VaultName = "Capitec", Status = "PENDING_BANK_ID", LocalIds = new[] { "CAP-VAULT-202508-004" } },
                ["Investec"] = new VaultConfigEntry { VaultName = "Investec", Status = "PENDING_BANK_ID", LocalIds = new[] { "INV-VAULT-202508-007" } },
                ["BNYM"] = new VaultConfigEntry { VaultName = "BNYM", Status = "BLOCKED_SIGNATURES", LocalIds = new[] { "BNYM-ESC-202508-ESC-002" } }
            };
        }
    }
}
