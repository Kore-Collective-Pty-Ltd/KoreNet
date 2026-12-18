using Azure.Security.KeyVault.Keys;
using Azure.Security.KeyVault.Keys.Cryptography;
using Azure.Identity;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using System.Text;

namespace Common.Fabric.Security
{
    public class LICKKeyService : ILICKKeyService
    {
        private readonly KeyClient _keyClient;
        private readonly ILogger<LICKKeyService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IKoreEventHubPublisher? _eventHub;

        public LICKKeyService(IConfiguration configuration, ILogger<LICKKeyService> logger,
            IKoreEventHubPublisher? eventHub = null)
        {
            _configuration = configuration;
            _logger = logger;
            _eventHub = eventHub;

            var vaultUri = _configuration["Azure:VaultUri"] ?? "https://korenet-vault.vault.azure.net";
            _keyClient = new KeyClient(new Uri(vaultUri), global::Common.Fabric.Security.AzureCredentialFactory.Create());
        }

        public async Task<string> CreateLICKKeyAsync(string keyName, int keySize = 4096, bool hardwareProtected = true)
        {
            try
            {
                _logger.LogInformation("Creating LICK key: {KeyName} with size {KeySize}", keyName, keySize);

                CreateRsaKeyOptions keyOptions = new(keyName)
                {
                    KeySize = keySize,
                    KeyOperations = { KeyOperation.Sign, KeyOperation.Verify }
                };

                KeyVaultKey lickKey = await _keyClient.CreateRsaKeyAsync(keyOptions);

                _logger.LogInformation("LICK key created successfully: {KeyId}", lickKey.Id);
                return lickKey.Id.ToString();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating LICK key: {KeyName}", keyName);
                throw;
            }
        }

        public async Task<bool> ValidateLICKSignatureAsync(string keyId, string data, string signature)
        {
            try
            {
                var cryptoClient = new CryptographyClient(new Uri(keyId), global::Common.Fabric.Security.AzureCredentialFactory.Create());

                var dataBytes = Encoding.UTF8.GetBytes(data);
                var signatureBytes = Convert.FromBase64String(signature);

                var verifyResult = await cryptoClient.VerifyDataAsync(
                    SignatureAlgorithm.RS256,
                    dataBytes,
                    signatureBytes
                );

                if (!verifyResult.IsValid)
                    _ = EmitLickErrorAsync("LICK_RSA_SIGNATURE_INVALID", $"keyId={keyId}");
                return verifyResult.IsValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating LICK signature for key: {KeyId}", keyId);
                _ = EmitLickErrorAsync("LICK_RSA_VALIDATION_ERROR", $"keyId={keyId} error={ex.Message}");
                return false;
            }
        }

        public async Task<string> SignWithLICKKeyAsync(string keyId, string data)
        {
            try
            {
                var cryptoClient = new CryptographyClient(new Uri(keyId), global::Common.Fabric.Security.AzureCredentialFactory.Create());

                var dataBytes = Encoding.UTF8.GetBytes(data);
                var signResult = await cryptoClient.SignDataAsync(SignatureAlgorithm.RS256, dataBytes);

                return Convert.ToBase64String(signResult.Signature);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error signing with LICK key: {KeyId}", keyId);
                throw;
            }
        }

        public async Task<KeyVaultKey> GetLICKKeyAsync(string keyId)
        {
            try
            {
                var response = await _keyClient.GetKeyAsync(keyId);
                return response.Value;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving LICK key: {KeyId}", keyId);
                throw;
            }
        }

        public async Task<bool> RotateLICKKeyAsync(string keyId)
        {
            try
            {
                _logger.LogInformation("Rotating LICK key: {KeyId}", keyId);

                var existingKey = await GetLICKKeyAsync(keyId);
                var newKeyOptions = new CreateRsaKeyOptions(existingKey.Name)
                {
                    KeySize = existingKey.KeyType == KeyType.Rsa ? 4096 : null,
                    KeyOperations = { KeyOperation.Sign, KeyOperation.Verify }
                };

                await _keyClient.CreateRsaKeyAsync(newKeyOptions);

                _logger.LogInformation("LICK key rotated successfully: {KeyId}", keyId);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error rotating LICK key: {KeyId}", keyId);
                _ = EmitLickErrorAsync("LICK_KEY_ROTATION_FAILED", $"keyId={keyId} error={ex.Message}");
                return false;
            }
        }

        public async Task<List<string>> ListLICKKeysAsync()
        {
            try
            {
                var keys = new List<string>();
                await foreach (var keyProperties in _keyClient.GetPropertiesOfKeysAsync())
                {
                    if (keyProperties.Name.StartsWith("lick-"))
                    {
                        keys.Add(keyProperties.Id.ToString());
                    }
                }
                return keys;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error listing LICK keys");
                throw;
            }
        }

        public async Task<string> GenerateSignature(string data, string keyId)
        {
            return await SignWithLICKKeyAsync(keyId, data);
        }

        public async Task<bool> ValidateKeyIntegrity(string keyId)
        {
            try
            {
                var key = await GetLICKKeyAsync(keyId);
                if (key == null)
                {
                    _logger.LogWarning($"Key {keyId} not found");
                    return false;
                }

                if (key.KeyType != KeyType.Rsa || key.Key.N.Length < 256)
                {
                    _logger.LogWarning($"Key {keyId} has insufficient size or wrong type");
                    return false;
                }

                _logger.LogInformation($"Key {keyId} integrity validated successfully");
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, $"Error validating key integrity for {keyId}");
                return false;
            }
        }
        public async Task<string> GetLickKeyAsync(string signerId, CancellationToken ct = default)
        {
            var keys = await ListLICKKeysAsync();
            return keys.FirstOrDefault() ?? string.Empty;
        }

        public async Task<bool> ValidateLickSignatureAsync(string payload, string signature, string signerId, CancellationToken ct = default)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            return await ValidateLickSignatureAsync(payload, signature, timestamp, signerId, ct);
        }

        public async Task<bool> ValidateLickSignatureAsync(string payload, string signature, string timestamp, string signerId, CancellationToken ct = default)
        {
            var key = await GetLickKeyAsync(signerId, ct);
            var keyBytes = Encoding.UTF8.GetBytes(key);
            var canonical = LickHmac.Canonicalize(payload);
            var expectedSignature = LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);
            var valid = LickHmac.EqualsSig(expectedSignature, signature);
            if (!valid)
                _ = EmitLickErrorAsync("LICK_SIGNATURE_INVALID", $"signerId={signerId}");
            return valid;
        }

        public async Task<bool> ValidateUniversalLickSignatureAsync(string payload, string signature, string timestamp, string nonce, string signerId, CancellationToken ct = default)
        {
            var key = await GetLickKeyAsync(signerId, ct);
            var keyBytes = Encoding.UTF8.GetBytes(key);
            var canonical = LickHmac.Canonicalize(payload);
            var expectedCanonicalHex = LickHmac.ComputeHexHmac(canonical, timestamp, keyBytes);
            if (LickHmac.EqualsSig(expectedCanonicalHex, signature))
            {
                return true;
            }
            var legacyPayload = $"{payload}|{timestamp}|{nonce}|{signerId}";
            using var hmac = new System.Security.Cryptography.HMACSHA256(keyBytes);
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(legacyPayload));
            var expectedLegacySignature = Convert.ToBase64String(hash);
            var valid = string.Equals(expectedLegacySignature, signature, StringComparison.Ordinal);
            if (!valid)
                _ = EmitLickErrorAsync("LICK_UNIVERSAL_SIGNATURE_INVALID", $"signerId={signerId}");
            return valid;
        }

        public async Task<string> GetCurrentKeyIdAsync(string keyName, CancellationToken ct = default)
        {
            try
            {
                var key = await GetLICKKeyAsync(keyName);
                return key?.Id?.ToString() ?? string.Empty;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GetCurrentKeyIdAsync failed for keyName={KeyName}", keyName);
                _ = EmitLickErrorAsync("LICK_KEY_ID_FETCH_FAILED", $"keyName={keyName} error={ex.Message}");
                return string.Empty;
            }
        }

        private Task EmitLickErrorAsync(string errorType, string detail)
        {
            if (_eventHub is null || !_eventHub.IsEnabled) return Task.CompletedTask;
            try
            {
                var payload = JsonSerializer.Serialize(new
                {
                    event_type = errorType,
                    severity = "CRITICAL",
                    detail,
                    source = "LICKKeyService",
                    timestamp = DateTimeOffset.UtcNow.ToString("O"),
                });
                return _eventHub.SendAsync("security-events", errorType, payload);
            }
            catch
            {
                return Task.CompletedTask;
            }
        }

        public async Task StoreLickKeyAsync(string keyId, string key, CancellationToken ct = default)
        {
            await CreateLICKKeyAsync(keyId);
        }

        public async Task SetActiveKeyAsync(string keyName, string keyId, CancellationToken ct = default)
        {
            await Task.CompletedTask;
        }

        public async Task<string> GenerateKeyAsync(int keySize = 256, CancellationToken ct = default)
        {
            var keyBytes = new byte[keySize / 8];
            using var rng = System.Security.Cryptography.RandomNumberGenerator.Create();
            rng.GetBytes(keyBytes);
            return await Task.FromResult(Convert.ToBase64String(keyBytes));
        }

        public async Task<string> SignAsync(string data, string signerId, CancellationToken ct = default)
        {
            return await SignWithLICKKeyAsync(signerId, data);
        }

        public async Task<string> RotateKeyAsync(string keyDomain, CancellationToken ct = default)
        {
            var newKey = await GenerateKeyAsync(256, ct);
            await RotateLICKKeyAsync(keyDomain);
            return newKey;
        }
    }
}
