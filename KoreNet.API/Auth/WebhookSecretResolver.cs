using System;
using System.Collections.Concurrent;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Auth
{
    /// <summary>
    /// Shared webhook-secret resolution for all webhook/callback receivers, per
    /// docs/SERVICE-AUTH-CONTRACT-PROPOSAL-2026-11-25.md.
    ///
    /// Resolution order (same as <see cref="ServiceAuthAuthenticationHandler"/>):
    ///   1. Environment variable
    ///   2. Configuration key
    ///   3. Azure Key Vault secret (when ServiceAuth:VaultUri or
    ///      AZURE_KEY_VAULT_URI is configured), cached 5 minutes with the same
    ///      refresh-lock + negative-cache style as the ServiceAuth handler.
    ///
    /// Callers pass the names explicitly so each provider keeps its own
    /// documented secret name while sharing one resolution path.
    /// </summary>
    public static class WebhookSecretResolver
    {
        private static readonly ConcurrentDictionary<string, (string? Secret, DateTimeOffset ExpiresAt)> VaultCache
            = new(StringComparer.Ordinal);
        private static readonly SemaphoreSlim VaultRefreshLock = new(1, 1);
        private static readonly object ClientLock = new();
        private static SecretClient? _secretClient;
        private static bool _clientInitialized;

        /// <summary>
        /// Resolves a webhook secret: environment variable first, then the
        /// configuration key, then the named Key Vault secret. Returns null when
        /// nothing is provisioned — callers decide fail-open vs fail-closed.
        /// </summary>
        public static async Task<string?> ResolveAsync(
            string? envVar,
            string? configKey,
            string? vaultSecretName,
            IConfiguration configuration,
            ILogger? logger = null,
            CancellationToken ct = default)
        {
            if (!string.IsNullOrWhiteSpace(envVar))
            {
                var envValue = Environment.GetEnvironmentVariable(envVar);
                if (!string.IsNullOrWhiteSpace(envValue))
                    return envValue.Trim();
            }

            if (!string.IsNullOrWhiteSpace(configKey))
            {
                var cfgValue = configuration[configKey];
                if (!string.IsNullOrWhiteSpace(cfgValue))
                    return cfgValue.Trim();
            }

            if (!string.IsNullOrWhiteSpace(vaultSecretName))
            {
                var client = GetOrCreateClient(configuration);
                if (client is not null)
                {
                    var now = DateTimeOffset.UtcNow;
                    if (VaultCache.TryGetValue(vaultSecretName, out var cached) && now < cached.ExpiresAt)
                        return cached.Secret;

                    await VaultRefreshLock.WaitAsync(ct).ConfigureAwait(false);
                    try
                    {
                        now = DateTimeOffset.UtcNow;
                        if (VaultCache.TryGetValue(vaultSecretName, out cached) && now < cached.ExpiresAt)
                            return cached.Secret;

                        try
                        {
                            var response = await client.GetSecretAsync(vaultSecretName, cancellationToken: ct)
                                .ConfigureAwait(false);
                            var value = response.Value.Value;
                            VaultCache[vaultSecretName] =
                                (string.IsNullOrWhiteSpace(value) ? null : value.Trim(),
                                 now.AddMinutes(5));
                            return VaultCache[vaultSecretName].Secret;
                        }
                        catch (Exception ex)
                        {
                            logger?.LogWarning(ex,
                                "WebhookSecretResolver: Key Vault secret {SecretName} unreadable",
                                vaultSecretName);
                            VaultCache[vaultSecretName] = (null, now.AddMinutes(1));
                            return null;
                        }
                    }
                    finally
                    {
                        VaultRefreshLock.Release();
                    }
                }
            }

            return null;
        }

        /// <summary>
        /// Constant-time comparison of a presented secret/signature against the
        /// configured value. UTF-8 byte compare via
        /// <see cref="System.Security.Cryptography.CryptographicOperations.FixedTimeEquals"/>.
        /// </summary>
        public static bool FixedTimeEquals(string? presented, string? expected)
        {
            if (presented is null || expected is null)
                return false;
            var a = System.Text.Encoding.UTF8.GetBytes(presented);
            var b = System.Text.Encoding.UTF8.GetBytes(expected);
            return System.Security.Cryptography.CryptographicOperations.FixedTimeEquals(a, b);
        }

        private static SecretClient? GetOrCreateClient(IConfiguration configuration)
        {
            if (_clientInitialized)
                return _secretClient;

            lock (ClientLock)
            {
                if (_clientInitialized)
                    return _secretClient;

                var vaultUri = configuration["ServiceAuth:VaultUri"]
                    ?? Environment.GetEnvironmentVariable("AZURE_KEY_VAULT_URI");
                if (!string.IsNullOrWhiteSpace(vaultUri)
                    && Uri.TryCreate(vaultUri, UriKind.Absolute, out var parsed))
                {
                    _secretClient = new SecretClient(
                        parsed,
                        new DefaultAzureCredential(new DefaultAzureCredentialOptions
                        {
                            ExcludeEnvironmentCredential = true
                        }));
                }
                _clientInitialized = true;
                return _secretClient;
            }
        }
    }
}
