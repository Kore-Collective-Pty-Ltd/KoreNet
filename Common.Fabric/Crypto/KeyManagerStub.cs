using System;
using System.Collections.Concurrent;
using System.Threading;
using System.Threading.Tasks;
using Azure.Security.KeyVault.Keys;
using Azure.Security.KeyVault.Secrets;
using Azure.Identity;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Crypto
{
    public class KeyManager : IKeyManager
    {
        private readonly ConcurrentDictionary<string, string> _keyNameCache = new();
        private readonly IPQKeyProvider _provider;
        private readonly IConfiguration _configuration;
        private readonly ILogger<KeyManager> _logger;
        private readonly KeyClient _keyClient;
        private readonly SecretClient _secretClient;

        public KeyManager(IPQKeyProvider provider, IConfiguration configuration, ILogger<KeyManager> logger)
        {
            _provider = provider ?? throw new ArgumentNullException(nameof(provider));
            _configuration = configuration ?? throw new ArgumentNullException(nameof(configuration));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
            
            var keyVaultUrl = _configuration["Azure:KeyVault:Url"] ?? "https://korenet-kv.vault.azure.net/";
            var credential = new DefaultAzureCredential();
            
            _keyClient = new KeyClient(new Uri(keyVaultUrl), credential);
            _secretClient = new SecretClient(new Uri(keyVaultUrl), credential);
            
            _logger.LogInformation("KeyManager initialized with production Azure Key Vault integration at {KeyVaultUrl}", keyVaultUrl);
        }

        public async Task<(byte[] publicKey, byte[] privateKey)> GenerateAsync(string purpose, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(purpose))
                throw new ArgumentException("Purpose cannot be null or empty", nameof(purpose));

            _logger.LogInformation("Generating production key pair for purpose: {Purpose}", purpose);
            
            try
            {
                var keyPair = await _provider.GenerateKeyAsync(ct);
                
                var publicKeySize = keyPair.Length / 2;
                var publicKey = new byte[publicKeySize];
                var privateKey = new byte[publicKeySize];
                
                Buffer.BlockCopy(keyPair, 0, publicKey, 0, publicKeySize);
                Buffer.BlockCopy(keyPair, publicKeySize, privateKey, 0, publicKeySize);
                
                var keyName = $"key-{purpose.Replace(" ", "-").Replace("/", "-").ToLowerInvariant()}-{Guid.NewGuid():N}";
                _keyNameCache[purpose] = keyName;
                
                await _secretClient.SetSecretAsync($"{keyName}-public", Convert.ToBase64String(publicKey), ct);
                await _secretClient.SetSecretAsync($"{keyName}-private", Convert.ToBase64String(privateKey), ct);
                
                _logger.LogInformation("Successfully stored production key pair in Azure Key Vault for purpose: {Purpose}", purpose);
                
                return (publicKey, privateKey);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate production key pair for purpose: {Purpose}", purpose);
                throw new InvalidOperationException($"Production key generation failed for purpose '{purpose}'. Ensure Azure Key Vault is properly configured and accessible.", ex);
            }
        }

        public async Task<byte[]> GetPublicKeyAsync(string purpose, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(purpose))
                throw new ArgumentException("Purpose cannot be null or empty", nameof(purpose));

            _logger.LogInformation("Retrieving production public key for purpose: {Purpose}", purpose);
            
            try
            {
                if (!_keyNameCache.TryGetValue(purpose, out var keyName))
                {
                    _logger.LogWarning("No cached key name found for purpose: {Purpose}", purpose);
                    return Array.Empty<byte>();
                }
                
                var secret = await _secretClient.GetSecretAsync($"{keyName}-public", cancellationToken: ct);
                var publicKey = Convert.FromBase64String(secret.Value.Value);
                
                _logger.LogInformation("Successfully retrieved production public key for purpose: {Purpose}", purpose);
                return publicKey;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve production public key for purpose: {Purpose}", purpose);
                return Array.Empty<byte>();
            }
        }

        public async Task<byte[]> GetPrivateKeyAsync(string purpose, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(purpose))
                throw new ArgumentException("Purpose cannot be null or empty", nameof(purpose));

            _logger.LogInformation("Retrieving production private key for purpose: {Purpose}", purpose);
            
            try
            {
                if (!_keyNameCache.TryGetValue(purpose, out var keyName))
                {
                    _logger.LogWarning("No cached key name found for purpose: {Purpose}", purpose);
                    return Array.Empty<byte>();
                }
                
                var secret = await _secretClient.GetSecretAsync($"{keyName}-private", cancellationToken: ct);
                var privateKey = Convert.FromBase64String(secret.Value.Value);
                
                _logger.LogInformation("Successfully retrieved production private key for purpose: {Purpose}", purpose);
                return privateKey;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve production private key for purpose: {Purpose}", purpose);
                return Array.Empty<byte>();
            }
        }
    }
}
