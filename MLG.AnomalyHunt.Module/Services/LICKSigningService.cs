using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Logging;
using MLG.AnomalyHunt.Module.Configuration;
using MLG.AnomalyHunt.Module.Models;

namespace MLG.AnomalyHunt.Module.Evidence
{
    /// <summary>
    /// LICK (Liquidity Integrity Check Key) signing service
    /// Applies all 17 LICK variants to evidence artifacts
    /// </summary>
    public interface ILICKSigningService
    {
        Task<List<LICKSignature>> SignAllVariantsAsync(string dataHash, CancellationToken ct = default);
        Task<LICKSignature> SignAsync(string dataHash, string variant, CancellationToken ct = default);
        Task<bool> VerifySignatureAsync(string dataHash, LICKSignature signature, CancellationToken ct = default);
    }

    public class LICKSigningService : ILICKSigningService
    {
        private readonly ILogger<LICKSigningService> _logger;
        private readonly MLGAnomalyHuntConfig _config;
        private readonly Dictionary<string, byte[]> _keyCache = new();
        private SecretClient? _keyVaultClient;

        private static readonly string[] LICKVariants = new[]
        {
            "any",
            "uv",
            "omniView",
            "omegaCelestial",
            "omegaUltraPrimeInfinity",
            "universal",
            "sovereign",
            "military",
            "passport",
            "symbolic",
            "koreOrchestrator",
            "genesis",
            "celestial",
            "quantum",
            "transcendent",
            "apex",
            "grandmaster"
        };

        public LICKSigningService(ILogger<LICKSigningService> logger, MLGAnomalyHuntConfig config)
        {
            _logger = logger;
            _config = config;
            InitializeKeyVaultClient();
        }

        private void InitializeKeyVaultClient()
        {
            try
            {
                var keyVaultUrl = Environment.GetEnvironmentVariable("AZURE_KEY_VAULT_URL") ?? "https://korenet-kv.vault.azure.net/";
                _keyVaultClient = new SecretClient(new Uri(keyVaultUrl), new DefaultAzureCredential());
                _logger.LogInformation("LICK Key Vault client initialized: {Url}", keyVaultUrl);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to initialize Key Vault client, will use environment variables for LICK keys");
            }
        }

        public async Task<List<LICKSignature>> SignAllVariantsAsync(string dataHash, CancellationToken ct = default)
        {
            var signatures = new List<LICKSignature>();
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();

            _logger.LogInformation("Signing data hash with all {Count} LICK variants", LICKVariants.Length);

            foreach (var variant in LICKVariants)
            {
                ct.ThrowIfCancellationRequested();

                try
                {
                    var signature = await SignAsync(dataHash, variant, ct);
                    signatures.Add(signature);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to sign with LICK variant {Variant}, continuing with other variants", variant);
                }
            }

            _logger.LogInformation("Successfully signed with {Count}/{Total} LICK variants", signatures.Count, LICKVariants.Length);

            return signatures;
        }

        public async Task<LICKSignature> SignAsync(string dataHash, string variant, CancellationToken ct = default)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var signerId = _config.Security.LICK.SignerId;

            var key = await GetLickKeyAsync(variant, ct);
            var dataToSign = $"{dataHash}|{timestamp}|{variant}|{signerId}";

            using var hmac = new HMACSHA256(key);
            var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign));
            var signature = Convert.ToBase64String(signatureBytes);

            return new LICKSignature
            {
                Variant = variant,
                SignerId = signerId,
                Signature = signature,
                Timestamp = timestamp,
                Algorithm = "HMAC-SHA256",
                KeyId = $"LICK-{variant}-{signerId}"
            };
        }

        public async Task<bool> VerifySignatureAsync(string dataHash, LICKSignature signature, CancellationToken ct = default)
        {
            try
            {
                var key = await GetLickKeyAsync(signature.Variant, ct);
                var dataToSign = $"{dataHash}|{signature.Timestamp}|{signature.Variant}|{signature.SignerId}";

                using var hmac = new HMACSHA256(key);
                var expectedSignatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(dataToSign));
                var expectedSignature = Convert.ToBase64String(expectedSignatureBytes);

                return signature.Signature == expectedSignature;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify LICK signature for variant {Variant}", signature.Variant);
                return false;
            }
        }

        private async Task<byte[]> GetLickKeyAsync(string variant, CancellationToken ct = default)
        {
            var cacheKey = $"LICK-{variant}";

            if (_keyCache.TryGetValue(cacheKey, out var cachedKey))
                return cachedKey;

            byte[] key;

            var envKey = Environment.GetEnvironmentVariable($"KORE_LICK_HMAC_KEY_{variant.ToUpperInvariant()}");
            if (!string.IsNullOrEmpty(envKey))
            {
                key = TryDecodeKey(envKey);
                _keyCache[cacheKey] = key;
                return key;
            }

            var defaultEnvKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
            if (!string.IsNullOrEmpty(defaultEnvKey))
            {
                var variantSalt = Encoding.UTF8.GetBytes(variant);
                using var hmac = new HMACSHA256(TryDecodeKey(defaultEnvKey));
                key = hmac.ComputeHash(variantSalt);
                _keyCache[cacheKey] = key;
                return key;
            }

            if (_keyVaultClient != null)
            {
                try
                {
                    var secretName = $"LICK-KEY-{variant.ToUpperInvariant().Replace("_", "-")}";
                    var secret = await _keyVaultClient.GetSecretAsync(secretName, cancellationToken: ct);
                    key = TryDecodeKey(secret.Value.Value);
                    _keyCache[cacheKey] = key;
                    return key;
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to get LICK key from Key Vault for variant {Variant}", variant);
                }

                try
                {
                    var defaultSecret = await _keyVaultClient.GetSecretAsync("KORE-LICK-HMAC-KEY", cancellationToken: ct);
                    var variantSalt = Encoding.UTF8.GetBytes(variant);
                    using var hmac = new HMACSHA256(TryDecodeKey(defaultSecret.Value.Value));
                    key = hmac.ComputeHash(variantSalt);
                    _keyCache[cacheKey] = key;
                    return key;
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to get default LICK key from Key Vault");
                }
            }

            _logger.LogWarning("Using derived key for LICK variant {Variant} - production should use Key Vault", variant);
            var derivedKey = DeriveKeyFromVariant(variant);
            _keyCache[cacheKey] = derivedKey;
            return derivedKey;
        }

        private byte[] TryDecodeKey(string keyString)
        {
            try
            {
                return Convert.FromBase64String(keyString);
            }
            catch
            {
                return Encoding.UTF8.GetBytes(keyString);
            }
        }

        private byte[] DeriveKeyFromVariant(string variant)
        {
            var baseKey = "MLG-ANOMALY-HUNT-LICK-BASE-KEY-2026";
            var combined = $"{baseKey}|{variant}|{_config.Security.LICK.SignerId}";

            using var sha256 = SHA256.Create();
            return sha256.ComputeHash(Encoding.UTF8.GetBytes(combined));
        }
    }
}
