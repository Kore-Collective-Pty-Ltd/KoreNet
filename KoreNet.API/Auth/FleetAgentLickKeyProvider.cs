using System;
using System.Collections.Concurrent;
using System.Linq;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using KoreNet.API.Services.Fleet;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Auth
{
    /// <summary>
    /// Resolves per-fleet-agent LICK HMAC keys from Key Vault. Secret names follow
    /// the fleet provisioning convention fleet-{shortName}-lick-hmac-key; keys are
    /// cached briefly and never logged.
    /// </summary>
    public interface IFleetAgentLickKeyProvider
    {
        Task<byte[]?> TryGetKeyAsync(string agentIdOrShortName, CancellationToken ct = default);
    }

    public sealed class FleetAgentLickKeyProvider : IFleetAgentLickKeyProvider
    {
        private static readonly ConcurrentDictionary<string, (byte[] Key, DateTimeOffset ExpiresAt)> Cache = new(StringComparer.Ordinal);
        private readonly IFleetRegistry _registry;
        private readonly IConfiguration _configuration;
        private readonly ILogger<FleetAgentLickKeyProvider> _logger;
        private readonly Lazy<SecretClient> _secretClient;

        public FleetAgentLickKeyProvider(
            IFleetRegistry registry,
            IConfiguration configuration,
            ILogger<FleetAgentLickKeyProvider> logger)
        {
            _registry = registry;
            _configuration = configuration;
            _logger = logger;
            _secretClient = new Lazy<SecretClient>(() =>
            {
                var vault = configuration["Fleet:AgentLickKeyVaultUrl"]
                    ?? Environment.GetEnvironmentVariable("AZURE_KEYVAULT_URL")
                    ?? Environment.GetEnvironmentVariable("AZURE_KEYVAULT_URI")
                    ?? "https://koreconfigsa.vault.azure.net/";
                return new SecretClient(new Uri(vault), new WorkloadIdentityCredential());
            });
        }

        public async Task<byte[]?> TryGetKeyAsync(string agentIdOrShortName, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(agentIdOrShortName))
                return null;

            var agent = _registry.Agents.FirstOrDefault(a =>
                string.Equals(a.AgentId, agentIdOrShortName, StringComparison.OrdinalIgnoreCase) ||
                string.Equals(a.ShortName, agentIdOrShortName, StringComparison.OrdinalIgnoreCase));
            if (agent is null)
                return null;

            var secretName = string.Format(
                _configuration["Fleet:AgentLickKeySecretNameFormat"] ?? "fleet-{0}-lick-hmac-key",
                agent.ShortName);

            var now = DateTimeOffset.UtcNow;
            if (Cache.TryGetValue(secretName, out var cached) && now < cached.ExpiresAt)
                return cached.Key;

            try
            {
                var secret = await _secretClient.Value.GetSecretAsync(secretName, cancellationToken: ct);
                var key = DecodeKey(secret.Value.Value);
                Cache[secretName] = (key, now.AddSeconds(
                    _configuration.GetValue("Fleet:AgentLickKeyCacheSeconds", 300)));
                return key;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Per-agent LICK key unavailable for fleet agent {ShortName}", agent.ShortName);
                return null;
            }
        }

        internal static byte[] DecodeKey(string secret)
        {
            var value = (secret ?? string.Empty).Trim();
            if (value.StartsWith("0x", StringComparison.OrdinalIgnoreCase))
            {
                try { return Convert.FromHexString(value[2..]); }
                catch { /* fall through to other encodings */ }
            }
            if (value.Length == 64 && value.All(Uri.IsHexDigit))
                return Convert.FromHexString(value);
            try
            {
                var decoded = Convert.FromBase64String(value);
                if (decoded.Length > 0)
                    return decoded;
            }
            catch
            {
                // Raw UTF-8 is a legacy accepted encoding.
            }
            return Encoding.UTF8.GetBytes(value);
        }
    }
}
