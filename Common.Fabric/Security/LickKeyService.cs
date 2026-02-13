using Azure.Security.KeyVault.Keys;
using Azure.Security.KeyVault.Keys.Cryptography;
using Azure.Identity;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Text;

namespace Common.Fabric.Security
{
    public class LICKKeyService : ILickKeyService
    {
        private readonly KeyClient _keyClient;
        private readonly ILogger<LICKKeyService> _logger;
        private readonly IConfiguration _configuration;

        public LICKKeyService(IConfiguration configuration, ILogger<LICKKeyService> logger)
        {
            _configuration = configuration;
            _logger = logger;

            var vaultUri = _configuration["Azure:VaultUri"] ?? "https://korenet-vault.vault.azure.net";
            _keyClient = new KeyClient(new Uri(vaultUri), new DefaultAzureCredential());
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
                var cryptoClient = new CryptographyClient(new Uri(keyId), new DefaultAzureCredential());

                var dataBytes = Encoding.UTF8.GetBytes(data);
                var signatureBytes = Convert.FromBase64String(signature);

                var verifyResult = await cryptoClient.VerifyDataAsync(
                    SignatureAlgorithm.RS256,
                    dataBytes,
                    signatureBytes
                );

                return verifyResult.IsValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating LICK signature for key: {KeyId}", keyId);
                return false;
            }
        }

        public async Task<string> SignWithLICKKeyAsync(string keyId, string data)
        {
            try
            {
                var cryptoClient = new CryptographyClient(new Uri(keyId), new DefaultAzureCredential());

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
    }
}
