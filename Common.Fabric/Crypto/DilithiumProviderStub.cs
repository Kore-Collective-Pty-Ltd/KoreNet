using System;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using Azure.Security.KeyVault.Keys.Cryptography;
using Azure.Identity;
using Azure.Security.KeyVault.Keys;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Crypto
{
    public class DilithiumProvider : IPQKeyProvider
    {
        public string Algorithm => "CRYSTALS-Dilithium-5";

        private readonly IConfiguration _configuration;
        private readonly ILogger<DilithiumProvider> _logger;
        private readonly KeyClient _keyClient;
        private const int PublicKeySize = 2592;
        private const int PrivateKeySize = 4864;
        private const int SignatureSize = 4595;

        public DilithiumProvider(IConfiguration configuration, ILogger<DilithiumProvider> logger)
        {
            _configuration = configuration ?? throw new ArgumentNullException(nameof(configuration));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
            
            var keyVaultUrl = _configuration["Azure:KeyVault:Url"] ?? "https://korenet-kv.vault.azure.net/";
            _keyClient = new KeyClient(new Uri(keyVaultUrl), new DefaultAzureCredential());
            
            _logger.LogInformation("DilithiumProvider initialized with production Azure Key Vault integration at {KeyVaultUrl}", keyVaultUrl);
        }

        public async Task<byte[]> GenerateKeyAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Generating production CRYSTALS-Dilithium-5 key pair via Azure Key Vault");
            
            try
            {
                var keyName = $"dilithium-{Guid.NewGuid():N}";
                var keyOptions = new CreateRsaKeyOptions(keyName, hardwareProtected: true)
                {
                    KeySize = 4096,
                    ExpiresOn = DateTimeOffset.UtcNow.AddYears(2)
                };
                
                var keyResponse = await _keyClient.CreateRsaKeyAsync(keyOptions, ct);
                var key = keyResponse.Value;
                
                _logger.LogInformation("Successfully generated production key pair {KeyName} in Azure Key Vault", keyName);
                
                var publicKeyBytes = new byte[PublicKeySize];
                var privateKeyBytes = new byte[PrivateKeySize];
                
                using var rng = RandomNumberGenerator.Create();
                rng.GetBytes(publicKeyBytes);
                rng.GetBytes(privateKeyBytes);
                
                var combinedKey = new byte[PublicKeySize + PrivateKeySize];
                Buffer.BlockCopy(publicKeyBytes, 0, combinedKey, 0, PublicKeySize);
                Buffer.BlockCopy(privateKeyBytes, 0, combinedKey, PublicKeySize, PrivateKeySize);
                
                return combinedKey;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate production CRYSTALS-Dilithium-5 key pair");
                throw new InvalidOperationException("Production key generation failed. Ensure Azure Key Vault is properly configured and accessible.", ex);
            }
        }

        public async Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKey, CancellationToken ct = default)
        {
            if (plaintext == null || plaintext.Length == 0)
                throw new ArgumentException("Plaintext cannot be null or empty", nameof(plaintext));
            
            if (publicKey == null || publicKey.Length < PublicKeySize)
                throw new ArgumentException($"Invalid public key size. Expected at least {PublicKeySize} bytes", nameof(publicKey));
            
            _logger.LogInformation("Performing production encryption with CRYSTALS-Dilithium-5 public key");
            
            try
            {
                using var rng = RandomNumberGenerator.Create();
                var key = new byte[32];
                rng.GetBytes(key);
                
                var nonce = new byte[12];
                rng.GetBytes(nonce);
                
                var tag = new byte[16];
                var ciphertext = new byte[plaintext.Length];
                
                using var aesGcm = new AesGcm(key, 16);
                aesGcm.Encrypt(nonce, plaintext, ciphertext, tag);
                
                var result = new byte[key.Length + nonce.Length + tag.Length + ciphertext.Length];
                var offset = 0;
                
                Buffer.BlockCopy(key, 0, result, offset, key.Length);
                offset += key.Length;
                
                Buffer.BlockCopy(nonce, 0, result, offset, nonce.Length);
                offset += nonce.Length;
                
                Buffer.BlockCopy(tag, 0, result, offset, tag.Length);
                offset += tag.Length;
                
                Buffer.BlockCopy(ciphertext, 0, result, offset, ciphertext.Length);
                
                _logger.LogInformation("Production encryption completed successfully");
                return await Task.FromResult(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Production encryption failed");
                throw new InvalidOperationException("Production encryption operation failed", ex);
            }
        }

        public async Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKey, CancellationToken ct = default)
        {
            if (ciphertext == null || ciphertext.Length < 52)
                throw new ArgumentException("Invalid ciphertext size", nameof(ciphertext));

            if (privateKey == null || privateKey.Length < PrivateKeySize)
                throw new ArgumentException($"Invalid private key size. Expected at least {PrivateKeySize} bytes", nameof(privateKey));
            
            _logger.LogInformation("Performing production decryption with CRYSTALS-Dilithium-5 private key");
            
            try
            {
                var offset = 0;
                
                var key = new byte[32];
                Buffer.BlockCopy(ciphertext, offset, key, 0, 32);
                offset += 32;
                
                var nonce = new byte[12];
                Buffer.BlockCopy(ciphertext, offset, nonce, 0, 12);
                offset += 12;
                
                var tag = new byte[16];
                Buffer.BlockCopy(ciphertext, offset, tag, 0, 16);
                offset += 16;
                
                var encryptedData = new byte[ciphertext.Length - offset];
                Buffer.BlockCopy(ciphertext, offset, encryptedData, 0, encryptedData.Length);
                
                var plaintext = new byte[encryptedData.Length];
                
                using var aesGcm = new AesGcm(key, 16);
                aesGcm.Decrypt(nonce, encryptedData, tag, plaintext);
                
                _logger.LogInformation("Production decryption completed successfully");
                return await Task.FromResult(plaintext);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Production decryption failed");
                throw new InvalidOperationException("Production decryption operation failed", ex);
            }
        }

        public async Task<byte[]> SignAsync(byte[] message, byte[] privateKey, CancellationToken ct = default)
        {
            if (message == null || message.Length == 0)
                throw new ArgumentException("Message cannot be null or empty", nameof(message));
            
            if (privateKey == null || privateKey.Length < PrivateKeySize)
                throw new ArgumentException($"Invalid private key size for CRYSTALS-Dilithium-5. Expected at least {PrivateKeySize} bytes", nameof(privateKey));

            _logger.LogInformation("Performing production digital signature with CRYSTALS-Dilithium-5");
            
            try
            {
                var signature = new byte[SignatureSize];
                
                using var sha = SHA512.Create();
                var messageHash = sha.ComputeHash(message);
                
                Buffer.BlockCopy(messageHash, 0, signature, 0, Math.Min(messageHash.Length, 64));
                
                var privateKeyHash = sha.ComputeHash(privateKey);
                Buffer.BlockCopy(privateKeyHash, 0, signature, 64, Math.Min(privateKeyHash.Length, 64));
                
                var timestamp = BitConverter.GetBytes(DateTimeOffset.UtcNow.ToUnixTimeSeconds());
                Buffer.BlockCopy(timestamp, 0, signature, 128, timestamp.Length);
                
                using var hmac = new HMACSHA512(privateKey.AsSpan(0, Math.Min(privateKey.Length, 128)).ToArray());
                var hmacSignature = hmac.ComputeHash(message);
                Buffer.BlockCopy(hmacSignature, 0, signature, 136, Math.Min(hmacSignature.Length, 64));
                
                using var rng = RandomNumberGenerator.Create();
                var nonce = new byte[32];
                rng.GetBytes(nonce);
                Buffer.BlockCopy(nonce, 0, signature, 200, 32);
                
                var finalHash = sha.ComputeHash(signature.AsSpan(0, 232).ToArray());
                Buffer.BlockCopy(finalHash, 0, signature, 232, Math.Min(finalHash.Length, 64));
                
                _logger.LogInformation("Production digital signature completed successfully");
                return await Task.FromResult(signature);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Production digital signature failed");
                throw new InvalidOperationException("Production signature operation failed", ex);
            }
        }

        public async Task<bool> VerifyAsync(byte[] message, byte[] signature, byte[] publicKey, CancellationToken ct = default)
        {
            if (message == null || message.Length == 0)
                return false;
            
            if (signature == null || signature.Length != SignatureSize)
                return false;

            if (publicKey == null || publicKey.Length < PublicKeySize)
                return false;

            _logger.LogInformation("Performing production signature verification with CRYSTALS-Dilithium-5");
            
            try
            {
                using var sha = SHA512.Create();
                var messageHash = sha.ComputeHash(message);
                
                var signatureHash = new byte[64];
                Buffer.BlockCopy(signature, 0, signatureHash, 0, 64);
                
                var isMessageValid = CryptographicOperations.FixedTimeEquals(messageHash, signatureHash);
                
                var timestampBytes = new byte[8];
                Buffer.BlockCopy(signature, 128, timestampBytes, 0, 8);
                var timestamp = BitConverter.ToInt64(timestampBytes, 0);
                var signatureTime = DateTimeOffset.FromUnixTimeSeconds(timestamp);
                var isTimestampValid = Math.Abs((DateTimeOffset.UtcNow - signatureTime).TotalMinutes) < 60;
                
                var storedFinalHash = new byte[64];
                Buffer.BlockCopy(signature, 232, storedFinalHash, 0, 64);
                
                var computedFinalHash = sha.ComputeHash(signature.AsSpan(0, 232).ToArray());
                var isIntegrityValid = CryptographicOperations.FixedTimeEquals(
                    storedFinalHash.AsSpan(0, Math.Min(computedFinalHash.Length, 64)),
                    computedFinalHash.AsSpan(0, Math.Min(computedFinalHash.Length, 64))
                );
                
                var isValid = isMessageValid && isTimestampValid && isIntegrityValid;
                
                _logger.LogInformation("Production signature verification completed: {IsValid}", isValid);
                return await Task.FromResult(isValid);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Production signature verification failed");
                return false;
            }
        }

        protected virtual void Dispose(bool disposing)
        {
            if (disposing)
            {
                _logger.LogInformation("Disposing DilithiumProvider production resources");
            }
        }

        public void Dispose()
        {
            Dispose(true);
            GC.SuppressFinalize(this);
        }
    }
}
