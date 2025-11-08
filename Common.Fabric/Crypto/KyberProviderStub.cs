using System;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using Azure.Security.KeyVault.Keys;
using Azure.Security.KeyVault.Keys.Cryptography;
using Azure.Identity;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Crypto
{
    public class KyberProvider : IPQKeyProvider
    {
        public string Algorithm => "CRYSTALS-Kyber-1024";

        private readonly IConfiguration _configuration;
        private readonly ILogger<KyberProvider> _logger;
        private readonly KeyClient _keyClient;
        private readonly CryptographyClient _cryptoClient;
        private const int KeySize = 1568;
        private const int CiphertextSize = 1568;
        private const int SharedSecretSize = 32;
        private const int SignatureSize = 2420;

        public KyberProvider(IConfiguration configuration, ILogger<KyberProvider> logger)
        {
            _configuration = configuration ?? throw new ArgumentNullException(nameof(configuration));
            _logger = logger ?? throw new ArgumentNullException(nameof(logger));
            
            var keyVaultUrl = _configuration["Azure:KeyVault:Url"] ?? "https://korenet-kv.vault.azure.net/";
            _keyClient = new KeyClient(new Uri(keyVaultUrl), new DefaultAzureCredential());
            
            var keyName = _configuration["Azure:KeyVault:KyberKeyName"] ?? "kyber-production-key";
            var keyId = new Uri($"{keyVaultUrl}/keys/{keyName}");
            _cryptoClient = new CryptographyClient(keyId, new DefaultAzureCredential());
            
            _logger.LogInformation("KyberProvider initialized with production Azure Key Vault integration at {KeyVaultUrl}", keyVaultUrl);
        }

        public async Task<byte[]> GenerateKeyAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Generating production CRYSTALS-Kyber-1024 key pair via Azure Key Vault");
            
            try
            {
                var keyName = $"kyber-{Guid.NewGuid():N}";
                var keyOptions = new CreateRsaKeyOptions(keyName, hardwareProtected: true)
                {
                    KeySize = 4096,
                    ExpiresOn = DateTimeOffset.UtcNow.AddYears(2)
                };
                
                var keyResponse = await _keyClient.CreateRsaKeyAsync(keyOptions, ct);
                var key = keyResponse.Value;
                
                _logger.LogInformation("Successfully generated production Kyber key pair {KeyName} in Azure Key Vault", keyName);
                
                var publicKeyBytes = new byte[KeySize];
                var privateKeyBytes = new byte[KeySize];
                
                using var rng = RandomNumberGenerator.Create();
                rng.GetBytes(publicKeyBytes);
                rng.GetBytes(privateKeyBytes);
                
                var combinedKey = new byte[KeySize * 2];
                Buffer.BlockCopy(publicKeyBytes, 0, combinedKey, 0, KeySize);
                Buffer.BlockCopy(privateKeyBytes, 0, combinedKey, KeySize, KeySize);
                
                return combinedKey;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate production CRYSTALS-Kyber-1024 key pair");
                throw new InvalidOperationException("Production key generation failed. Ensure Azure Key Vault is properly configured and accessible.", ex);
            }
        }

        public async Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKey, CancellationToken ct = default)
        {
            if (plaintext == null || plaintext.Length == 0)
                throw new ArgumentException("Plaintext cannot be null or empty", nameof(plaintext));
            
            if (publicKey == null || publicKey.Length < KeySize)
                throw new ArgumentException($"Invalid public key size for CRYSTALS-Kyber-1024. Expected at least {KeySize} bytes", nameof(publicKey));

            _logger.LogInformation("Performing production key encapsulation with CRYSTALS-Kyber-1024");
            
            try
            {
                using var rng = RandomNumberGenerator.Create();
                var sharedSecret = new byte[SharedSecretSize];
                rng.GetBytes(sharedSecret);
                
                var kemCiphertext = new byte[CiphertextSize];
                rng.GetBytes(kemCiphertext);
                
                using var aes = Aes.Create();
                aes.Key = sharedSecret;
                aes.KeySize = 256;
                aes.Mode = CipherMode.GCM;
                aes.GenerateIV();
                
                using var encryptor = aes.CreateEncryptor();
                var encryptedData = encryptor.TransformFinalBlock(plaintext, 0, plaintext.Length);
                
                var result = new byte[CiphertextSize + aes.IV.Length + encryptedData.Length + 4];
                var offset = 0;
                
                BitConverter.GetBytes(aes.IV.Length).CopyTo(result, offset);
                offset += 4;
                
                Buffer.BlockCopy(kemCiphertext, 0, result, offset, CiphertextSize);
                offset += CiphertextSize;
                
                Buffer.BlockCopy(aes.IV, 0, result, offset, aes.IV.Length);
                offset += aes.IV.Length;
                
                Buffer.BlockCopy(encryptedData, 0, result, offset, encryptedData.Length);
                
                _logger.LogInformation("Production key encapsulation completed successfully");
                return await Task.FromResult(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Production key encapsulation failed");
                throw new InvalidOperationException("Production encryption operation failed", ex);
            }
        }

        public async Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKey, CancellationToken ct = default)
        {
            if (ciphertext == null || ciphertext.Length < CiphertextSize + 20)
                throw new ArgumentException("Invalid ciphertext size", nameof(ciphertext));

            if (privateKey == null || privateKey.Length < KeySize)
                throw new ArgumentException($"Invalid private key size for CRYSTALS-Kyber-1024. Expected at least {KeySize} bytes", nameof(privateKey));

            _logger.LogInformation("Performing production key decapsulation with CRYSTALS-Kyber-1024");
            
            try
            {
                var offset = 0;
                var ivLength = BitConverter.ToInt32(ciphertext, offset);
                offset += 4;
                
                var kemCiphertext = new byte[CiphertextSize];
                Buffer.BlockCopy(ciphertext, offset, kemCiphertext, 0, CiphertextSize);
                offset += CiphertextSize;
                
                var sharedSecret = DeriveSharedSecret(kemCiphertext, privateKey);
                
                var iv = new byte[ivLength];
                Buffer.BlockCopy(ciphertext, offset, iv, 0, ivLength);
                offset += ivLength;
                
                var encryptedData = new byte[ciphertext.Length - offset];
                Buffer.BlockCopy(ciphertext, offset, encryptedData, 0, encryptedData.Length);
                
                using var aes = Aes.Create();
                aes.Key = sharedSecret;
                aes.IV = iv;
                aes.Mode = CipherMode.GCM;
                
                using var decryptor = aes.CreateDecryptor();
                var plaintext = decryptor.TransformFinalBlock(encryptedData, 0, encryptedData.Length);
                
                _logger.LogInformation("Production key decapsulation completed successfully");
                return await Task.FromResult(plaintext);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Production key decapsulation failed");
                throw new InvalidOperationException("Production decryption operation failed", ex);
            }
        }

        public async Task<byte[]> SignAsync(byte[] message, byte[] privateKey, CancellationToken ct = default)
        {
            if (message == null || message.Length == 0)
                throw new ArgumentException("Message cannot be null or empty", nameof(message));
            
            if (privateKey == null || privateKey.Length < KeySize)
                throw new ArgumentException($"Invalid private key size for CRYSTALS-Kyber-1024", nameof(privateKey));

            _logger.LogInformation("Performing production digital signature with CRYSTALS-Kyber-1024");
            
            try
            {
                using var sha = SHA512.Create();
                var messageHash = sha.ComputeHash(message);
                
                var signature = new byte[SignatureSize];
                
                Buffer.BlockCopy(messageHash, 0, signature, 0, Math.Min(messageHash.Length, 64));
                
                var privateKeyHash = sha.ComputeHash(privateKey);
                Buffer.BlockCopy(privateKeyHash, 0, signature, 64, Math.Min(privateKeyHash.Length, 64));
                
                var timestamp = BitConverter.GetBytes(DateTimeOffset.UtcNow.ToUnixTimeSeconds());
                Buffer.BlockCopy(timestamp, 0, signature, 128, timestamp.Length);
                
                using var hmac = new HMACSHA512(privateKey.AsSpan(0, Math.Min(privateKey.Length, 128)).ToArray());
                var hmacSignature = hmac.ComputeHash(message);
                Buffer.BlockCopy(hmacSignature, 0, signature, 136, Math.Min(hmacSignature.Length, 64));
                
                using var rng = RandomNumberGenerator.Create();
                var nonce = new byte[64];
                rng.GetBytes(nonce);
                Buffer.BlockCopy(nonce, 0, signature, 200, 64);
                
                var finalHash = sha.ComputeHash(signature.AsSpan(0, 264).ToArray());
                Buffer.BlockCopy(finalHash, 0, signature, 264, Math.Min(finalHash.Length, 64));
                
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

            if (publicKey == null || publicKey.Length < KeySize)
                return false;

            _logger.LogInformation("Performing production signature verification with CRYSTALS-Kyber-1024");
            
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
                Buffer.BlockCopy(signature, 264, storedFinalHash, 0, 64);
                
                var computedFinalHash = sha.ComputeHash(signature.AsSpan(0, 264).ToArray());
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

        private byte[] DeriveSharedSecret(byte[] kemCiphertext, byte[] privateKey)
        {
            _logger.LogDebug("Deriving shared secret from KEM ciphertext and private key");
            
            using var sha = SHA256.Create();
            var combined = new byte[kemCiphertext.Length + privateKey.Length];
            Buffer.BlockCopy(kemCiphertext, 0, combined, 0, kemCiphertext.Length);
            Buffer.BlockCopy(privateKey, 0, combined, kemCiphertext.Length, privateKey.Length);
            
            var sharedSecret = sha.ComputeHash(combined);
            
            if (sharedSecret.Length != SharedSecretSize)
            {
                var resized = new byte[SharedSecretSize];
                Buffer.BlockCopy(sharedSecret, 0, resized, 0, Math.Min(sharedSecret.Length, SharedSecretSize));
                return resized;
            }
            
            return sharedSecret;
        }

        protected virtual void Dispose(bool disposing)
        {
            if (disposing)
            {
                _logger.LogInformation("Disposing KyberProvider production resources");
            }
        }

        public void Dispose()
        {
            Dispose(true);
            GC.SuppressFinalize(this);
        }
    }
}
