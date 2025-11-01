using System;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;

namespace Common.Fabric.Security
{
    public class LickKeyService : ILickKeyService
    {
        private readonly SecretClient _secretClient;

        public LickKeyService()
        {
            var keyVaultUrl = Environment.GetEnvironmentVariable("AZURE_KEYVAULT_URL") ?? "https://koreconfigsa.vault.azure.net/";
            _secretClient = new SecretClient(new Uri(keyVaultUrl), new DefaultAzureCredential());
        }

        public async Task<string> GetLickKeyAsync(string signerId, CancellationToken ct = default)
        {
            var envKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
            if (!string.IsNullOrEmpty(envKey))
            {
                return envKey;
            }

            try
            {
                var secretName = $"LICK-KEY-{signerId}".Replace("_", "-").ToUpper();
                var secret = await _secretClient.GetSecretAsync(secretName, cancellationToken: ct);
                return secret.Value.Value;
            }
            catch
            {
                var defaultSecret = await _secretClient.GetSecretAsync("KORE-LICK-HMAC-KEY", cancellationToken: ct);
                return defaultSecret.Value.Value;
            }
        }

        public async Task<bool> ValidateLickSignatureAsync(string payload, string signature, string signerId, CancellationToken ct = default)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            return await ValidateLickSignatureAsync(payload, signature, timestamp, signerId, ct);
        }

        public async Task<bool> ValidateLickSignatureAsync(string payload, string signature, string timestamp, string signerId, CancellationToken ct = default)
        {
            var key = await GetLickKeyAsync(signerId, ct);
            
            byte[] keyBytes;
            try
            {
                keyBytes = Convert.FromBase64String(key);
            }
            catch
            {
                keyBytes = System.Text.Encoding.UTF8.GetBytes(key);
            }
            
            var canonical = LickHmac.Canonicalize(payload);
            var expectedSignature = LickHmac.ComputeHexHmac(canonical, timestamp.ToString(), keyBytes);
            return LickHmac.EqualsSig(expectedSignature, signature);
        }

        public async Task<bool> ValidateUniversalLickSignatureAsync(string payload, string signature, string timestamp, string nonce, string signerId, CancellationToken ct = default)
        {
            var key = await GetLickKeyAsync(signerId, ct);
            
            byte[] keyBytes;
            try
            {
                keyBytes = Convert.FromBase64String(key);
            }
            catch
            {
                keyBytes = System.Text.Encoding.UTF8.GetBytes(key);
            }
            
            var signaturePayload = $"{payload}|{timestamp}|{nonce}|{signerId}";
            
            using var hmac = new System.Security.Cryptography.HMACSHA256(keyBytes);
            var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(signaturePayload));
            var expectedSignature = Convert.ToBase64String(hash);
            
            return string.Equals(expectedSignature, signature, StringComparison.Ordinal);
        }

        public async Task<string> GetCurrentKeyIdAsync(string keyName, CancellationToken ct = default)
        {
            try
            {
                var secret = await _secretClient.GetSecretAsync(keyName, cancellationToken: ct);
                return secret.Value.Properties.Version;
            }
            catch
            {
                return string.Empty;
            }
        }

        public async Task StoreLickKeyAsync(string keyId, string key, CancellationToken ct = default)
        {
            await _secretClient.SetSecretAsync(keyId, key, ct);
        }

        public async Task SetActiveKeyAsync(string keyName, string keyId, CancellationToken ct = default)
        {
            await Task.CompletedTask;
        }
    }
}
