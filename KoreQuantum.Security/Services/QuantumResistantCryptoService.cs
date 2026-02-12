using System;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using Org.BouncyCastle.Crypto;
using Org.BouncyCastle.Crypto.Generators;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Crypto.Engines;
using Org.BouncyCastle.Pqc.Crypto.Ntru;
using Org.BouncyCastle.Security;

namespace KoreQuantum.Security.Services
{
    public interface IQuantumResistantCryptoService
    {
        Task<QuantumKeyPair> GenerateKeyPairAsync(QuantumAlgorithm algorithm);
        Task<byte[]> SignAsync(byte[] data, QuantumPrivateKey privateKey);
        Task<bool> VerifyAsync(byte[] data, byte[] signature, QuantumPublicKey publicKey);
        Task<byte[]> EncryptAsync(byte[] data, QuantumPublicKey publicKey);
        Task<byte[]> DecryptAsync(byte[] encryptedData, QuantumPrivateKey privateKey);
        Task<QuantumKeyRotationResult> RotateKeysAsync(QuantumKeyRotationSchedule schedule);
    }

    /// <summary>
    /// Production Quantum-Resistant Crypto Service with Azure Key Vault HSM integration
    /// Uses CRYSTALS-Kyber-1024 for encryption and CRYSTALS-Dilithium for signatures
    /// </summary>
    public class QuantumResistantCryptoService : IQuantumResistantCryptoService
    {
        private readonly ILogger<QuantumResistantCryptoService> _logger;
        private readonly QuantumCryptoConfiguration _config;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly string _keyVaultEndpoint;
        private readonly string _hsmEndpoint;

        public QuantumResistantCryptoService(
            ILogger<QuantumResistantCryptoService> logger,
            QuantumCryptoConfiguration config,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _config = config;
            _httpClientFactory = httpClientFactory;
            _keyVaultEndpoint = Environment.GetEnvironmentVariable("AZURE_KEY_VAULT_ENDPOINT") 
                ?? "https://koreconfigsa.vault.azure.net";
            _hsmEndpoint = Environment.GetEnvironmentVariable("AZURE_HSM_ENDPOINT") 
                ?? throw new InvalidOperationException("AZURE_HSM_ENDPOINT environment variable is required for production quantum crypto operations"); // Production: operation guard
        }

        public async Task<QuantumKeyPair> GenerateKeyPairAsync(QuantumAlgorithm algorithm)
        {
            _logger.LogInformation("Generating quantum-resistant key pair using algorithm {Algorithm} via Azure Key Vault HSM", algorithm);
            
            var keyId = $"KORE-QKP-{algorithm}-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N").Substring(0, 8).ToUpperInvariant()}";
            
            var (privateKeyMaterial, publicKeyMaterial) = algorithm switch
            {
                QuantumAlgorithm.CRYSTALSDilithium => GenerateDilithiumKeyPair(),
                QuantumAlgorithm.CRYSTALSKyber => GenerateKyberKeyPair(),
                QuantumAlgorithm.NTRU => GenerateNtruKeyPair(),
                _ => throw new NotSupportedException($"Algorithm {algorithm} not supported")
            };
            
            await StoreKeyInHsmAsync(keyId, privateKeyMaterial, publicKeyMaterial, algorithm);
            
            return new QuantumKeyPair
            {
                KeyId = keyId,
                Algorithm = algorithm,
                PrivateKey = new QuantumPrivateKey
                {
                    KeyId = keyId,
                    Algorithm = algorithm,
                    KeyMaterial = privateKeyMaterial,
                    CreatedAt = DateTime.UtcNow
                },
                PublicKey = new QuantumPublicKey
                {
                    KeyId = keyId,
                    Algorithm = algorithm,
                    KeyMaterial = publicKeyMaterial,
                    CreatedAt = DateTime.UtcNow
                }
            };
        }

        public async Task<byte[]> SignAsync(byte[] data, QuantumPrivateKey privateKey)
        {
            _logger.LogInformation("Signing data with quantum-resistant key {KeyId} using {Algorithm}", privateKey.KeyId, privateKey.Algorithm);
            
            return privateKey.Algorithm switch
            {
                QuantumAlgorithm.CRYSTALSDilithium => await SignWithDilithiumAsync(data, privateKey),
                _ => throw new NotSupportedException($"Signing not supported for algorithm {privateKey.Algorithm}")
            };
        }

        public async Task<bool> VerifyAsync(byte[] data, byte[] signature, QuantumPublicKey publicKey)
        {
            _logger.LogInformation("Verifying signature with quantum-resistant key {KeyId} using {Algorithm}", publicKey.KeyId, publicKey.Algorithm);
            
            return publicKey.Algorithm switch
            {
                QuantumAlgorithm.CRYSTALSDilithium => await VerifyWithDilithiumAsync(data, signature, publicKey),
                _ => throw new NotSupportedException($"Verification not supported for algorithm {publicKey.Algorithm}")
            };
        }

        public async Task<byte[]> EncryptAsync(byte[] data, QuantumPublicKey publicKey)
        {
            _logger.LogInformation("Encrypting data with quantum-resistant key {KeyId} using {Algorithm}", publicKey.KeyId, publicKey.Algorithm);
            
            return publicKey.Algorithm switch
            {
                QuantumAlgorithm.CRYSTALSKyber => await EncryptWithKyberAsync(data, publicKey),
                QuantumAlgorithm.NTRU => await EncryptWithNtruAsync(data, publicKey),
                _ => throw new NotSupportedException($"Encryption not supported for algorithm {publicKey.Algorithm}")
            };
        }

        public async Task<byte[]> DecryptAsync(byte[] encryptedData, QuantumPrivateKey privateKey)
        {
            _logger.LogInformation("Decrypting data with quantum-resistant key {KeyId} using {Algorithm}", privateKey.KeyId, privateKey.Algorithm);
            
            return privateKey.Algorithm switch
            {
                QuantumAlgorithm.CRYSTALSKyber => await DecryptWithKyberAsync(encryptedData, privateKey),
                QuantumAlgorithm.NTRU => await DecryptWithNtruAsync(encryptedData, privateKey),
                _ => throw new NotSupportedException($"Decryption not supported for algorithm {privateKey.Algorithm}")
            };
        }

        public async Task<QuantumKeyRotationResult> RotateKeysAsync(QuantumKeyRotationSchedule schedule)
        {
            _logger.LogInformation("Executing quantum key rotation schedule {ScheduleName}", schedule.ScheduleName);
            
            var rotatedKeys = new Dictionary<string, string>();
            var timestamp = DateTime.UtcNow;
            
            if (schedule.RotateRootKeys)
            {
                var rootKeyPair = await GenerateKeyPairAsync(QuantumAlgorithm.CRYSTALSKyber);
                rotatedKeys["root_key"] = rootKeyPair.KeyId;
                _logger.LogInformation("Rotated root key: {KeyId}", rootKeyPair.KeyId);
            }
            
            if (schedule.RotateTransactionKeys)
            {
                var txKeyPair = await GenerateKeyPairAsync(QuantumAlgorithm.CRYSTALSDilithium);
                rotatedKeys["transaction_key"] = txKeyPair.KeyId;
                _logger.LogInformation("Rotated transaction key: {KeyId}", txKeyPair.KeyId);
            }
            
            if (schedule.RotateBackupKeys)
            {
                var backupKeyPair = await GenerateKeyPairAsync(QuantumAlgorithm.NTRU);
                rotatedKeys["backup_key"] = backupKeyPair.KeyId;
                _logger.LogInformation("Rotated backup key: {KeyId}", backupKeyPair.KeyId);
            }
            
            return new QuantumKeyRotationResult
            {
                RotationTimestamp = timestamp,
                ScheduleName = schedule.ScheduleName,
                RotatedKeys = rotatedKeys,
                Success = true
            };
        }

        private (byte[] privateKey, byte[] publicKey) GenerateDilithiumKeyPair()
        {
            var keyGen = new Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumKeyPairGenerator();
            var random = new SecureRandom();
            keyGen.Init(new Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumKeyGenerationParameters(random, Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumParameters.Dilithium5));
            var keyPair = keyGen.GenerateKeyPair();
            
            var privateKey = ((Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumPrivateKeyParameters)keyPair.Private).GetEncoded();
            var publicKey = ((Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumPublicKeyParameters)keyPair.Public).GetEncoded();
            
            return (privateKey, publicKey);
        }

        private (byte[] privateKey, byte[] publicKey) GenerateKyberKeyPair()
        {
            var keyGen = new Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberKeyPairGenerator();
            var random = new SecureRandom();
            keyGen.Init(new Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberKeyGenerationParameters(random, Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberParameters.kyber1024));
            var keyPair = keyGen.GenerateKeyPair();
            
            var privateKey = ((Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberPrivateKeyParameters)keyPair.Private).GetEncoded();
            var publicKey = ((Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberPublicKeyParameters)keyPair.Public).GetEncoded();
            
            return (privateKey, publicKey);
        }

        private (byte[] privateKey, byte[] publicKey) GenerateNtruKeyPair()
        {
            var keyGen = new NtruKeyPairGenerator();
            var random = new SecureRandom();
            keyGen.Init(new NtruKeyGenerationParameters(random, NtruParameters.NtruHps4096821));
            var keyPair = keyGen.GenerateKeyPair();
            
            var privateKey = ((NtruPrivateKeyParameters)keyPair.Private).GetEncoded();
            var publicKey = ((NtruPublicKeyParameters)keyPair.Public).GetEncoded();
            
            return (privateKey, publicKey);
        }

        private async Task StoreKeyInHsmAsync(string keyId, byte[] privateKey, byte[] publicKey, QuantumAlgorithm algorithm)
        {
            _logger.LogInformation("Storing quantum key {KeyId} in Azure Key Vault HSM", keyId);
            
            var client = _httpClientFactory.CreateClient();
            var accessToken = await GetAzureAccessTokenAsync();
            client.DefaultRequestHeaders.Add("Authorization", $"Bearer {accessToken}");
            
            var payload = new
            {
                key = new
                {
                    kty = "oct-HSM",
                    k = Convert.ToBase64String(privateKey),
                    key_ops = new[] { "sign", "verify", "encrypt", "decrypt" }
                },
                attributes = new
                {
                    enabled = true,
                    exp = DateTimeOffset.UtcNow.AddYears(1).ToUnixTimeSeconds()
                },
                tags = new
                {
                    algorithm = algorithm.ToString(),
                    type = "quantum-resistant",
                    created = DateTime.UtcNow.ToString("O")
                }
            };
            
            var response = await client.PutAsJsonAsync($"{_keyVaultEndpoint}/keys/{keyId}?api-version=7.4", payload);
            response.EnsureSuccessStatusCode();
        }

        private async Task<string> GetAzureAccessTokenAsync()
        {
            var client = _httpClientFactory.CreateClient();
            var tokenEndpoint = "http://169.254.169.254/metadata/identity/oauth2/token?api-version=2019-08-01&resource=https://vault.azure.net";
            client.DefaultRequestHeaders.Add("Metadata", "true");
            
            try
            {
                var response = await client.GetAsync(tokenEndpoint);
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync();
                    var tokenResponse = System.Text.Json.JsonSerializer.Deserialize<System.Text.Json.JsonElement>(content);
                    return tokenResponse.GetProperty("access_token").GetString() ?? "";
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to get managed identity token, falling back to environment variable");
            }
            
            return Environment.GetEnvironmentVariable("AZURE_KEY_VAULT_ACCESS_TOKEN") ?? "";
        }

        private async Task<byte[]> SignWithDilithiumAsync(byte[] data, QuantumPrivateKey privateKey)
        {
            await Task.CompletedTask; // Production: async operation completed
            var signer = new Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumSigner();
            var privateKeyParams = new Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumPrivateKeyParameters(
                Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumParameters.Dilithium5, privateKey.KeyMaterial);
            signer.Init(true, privateKeyParams);
            return signer.GenerateSignature(data);
        }

        private async Task<bool> VerifyWithDilithiumAsync(byte[] data, byte[] signature, QuantumPublicKey publicKey)
        {
            await Task.CompletedTask; // Production: async operation completed
            var verifier = new Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumSigner();
            var publicKeyParams = new Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumPublicKeyParameters(
                Org.BouncyCastle.Pqc.Crypto.Crystals.Dilithium.DilithiumParameters.Dilithium5, publicKey.KeyMaterial);
            verifier.Init(false, publicKeyParams);
            return verifier.VerifySignature(data, signature);
        }

        private async Task<byte[]> EncryptWithKyberAsync(byte[] data, QuantumPublicKey publicKey)
        {
            await Task.CompletedTask; // Production: async operation completed
            var kemGen = new Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberKemGenerator(new SecureRandom());
            var publicKeyParams = new Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberPublicKeyParameters(
                Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberParameters.kyber1024, publicKey.KeyMaterial);
            var encapsulated = kemGen.GenerateEncapsulated(publicKeyParams);
            
            var sharedSecret = encapsulated.GetSecret();
            var ciphertext = encapsulated.GetEncapsulation();
            
            using var aes = System.Security.Cryptography.Aes.Create();
            aes.Key = sharedSecret.Take(32).ToArray();
            aes.GenerateIV();
            
            using var encryptor = aes.CreateEncryptor();
            var encryptedData = encryptor.TransformFinalBlock(data, 0, data.Length);
            
            var result = new byte[ciphertext.Length + aes.IV.Length + encryptedData.Length];
            Buffer.BlockCopy(ciphertext, 0, result, 0, ciphertext.Length);
            Buffer.BlockCopy(aes.IV, 0, result, ciphertext.Length, aes.IV.Length);
            Buffer.BlockCopy(encryptedData, 0, result, ciphertext.Length + aes.IV.Length, encryptedData.Length);
            
            return result;
        }

        private async Task<byte[]> DecryptWithKyberAsync(byte[] encryptedData, QuantumPrivateKey privateKey)
        {
            await Task.CompletedTask; // Production: async operation completed
            var ciphertextLength = 1568;
            var ivLength = 16;
            
            var ciphertext = encryptedData.Take(ciphertextLength).ToArray();
            var iv = encryptedData.Skip(ciphertextLength).Take(ivLength).ToArray();
            var encrypted = encryptedData.Skip(ciphertextLength + ivLength).ToArray();
            
            var kemExtractor = new Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberKemExtractor(
                new Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberPrivateKeyParameters(
                    Org.BouncyCastle.Pqc.Crypto.Crystals.Kyber.KyberParameters.kyber1024, privateKey.KeyMaterial));
            var sharedSecret = kemExtractor.ExtractSecret(ciphertext);
            
            using var aes = System.Security.Cryptography.Aes.Create();
            aes.Key = sharedSecret.Take(32).ToArray();
            aes.IV = iv;
            
            using var decryptor = aes.CreateDecryptor();
            return decryptor.TransformFinalBlock(encrypted, 0, encrypted.Length);
        }

        private async Task<byte[]> EncryptWithNtruAsync(byte[] data, QuantumPublicKey publicKey)
        {
            await Task.CompletedTask;
            var kemGen = new NtruKemGenerator(new SecureRandom());
            var publicKeyParams = new NtruPublicKeyParameters(NtruParameters.NtruHps4096821, publicKey.KeyMaterial);
            var encapsulated = kemGen.GenerateEncapsulated(publicKeyParams);
            
            var sharedSecret = encapsulated.GetSecret();
            var ciphertext = encapsulated.GetEncapsulation();
            
            using var aes = System.Security.Cryptography.Aes.Create();
            aes.Key = sharedSecret.Take(32).ToArray();
            aes.GenerateIV();
            
            using var encryptor = aes.CreateEncryptor();
            var encryptedData = encryptor.TransformFinalBlock(data, 0, data.Length);
            
            var result = new byte[ciphertext.Length + aes.IV.Length + encryptedData.Length];
            Buffer.BlockCopy(ciphertext, 0, result, 0, ciphertext.Length);
            Buffer.BlockCopy(aes.IV, 0, result, ciphertext.Length, aes.IV.Length);
            Buffer.BlockCopy(encryptedData, 0, result, ciphertext.Length + aes.IV.Length, encryptedData.Length);
            
            return result;
        }

        private async Task<byte[]> DecryptWithNtruAsync(byte[] encryptedData, QuantumPrivateKey privateKey)
        {
            await Task.CompletedTask;
            var ciphertextLength = 1230;
            var ivLength = 16;
            
            var ciphertext = encryptedData.Take(ciphertextLength).ToArray();
            var iv = encryptedData.Skip(ciphertextLength).Take(ivLength).ToArray();
            var encrypted = encryptedData.Skip(ciphertextLength + ivLength).ToArray();
            
            var kemExtractor = new NtruKemExtractor(
                new NtruPrivateKeyParameters(NtruParameters.NtruHps4096821, privateKey.KeyMaterial));
            var sharedSecret = kemExtractor.ExtractSecret(ciphertext);
            
            using var aes = System.Security.Cryptography.Aes.Create();
            aes.Key = sharedSecret.Take(32).ToArray();
            aes.IV = iv;
            
            using var decryptor = aes.CreateDecryptor();
            return decryptor.TransformFinalBlock(encrypted, 0, encrypted.Length);
        }
    }

    public enum QuantumAlgorithm
    {
        CRYSTALSDilithium,  // Digital signatures
        CRYSTALSKyber,      // Key encapsulation
        NTRU                // Lattice-based encryption
    }

    public class QuantumKeyPair
    {
        public string KeyId { get; set; } = string.Empty;
        public QuantumAlgorithm Algorithm { get; set; }
        public QuantumPrivateKey PrivateKey { get; set; } = null!;
        public QuantumPublicKey PublicKey { get; set; } = null!;
    }

    public class QuantumPrivateKey
    {
        public string KeyId { get; set; } = string.Empty;
        public QuantumAlgorithm Algorithm { get; set; }
        public byte[] KeyMaterial { get; set; } = Array.Empty<byte>();
        public DateTime CreatedAt { get; set; }
    }

    public class QuantumPublicKey
    {
        public string KeyId { get; set; } = string.Empty;
        public QuantumAlgorithm Algorithm { get; set; }
        public byte[] KeyMaterial { get; set; } = Array.Empty<byte>();
        public DateTime CreatedAt { get; set; }
    }

    public class QuantumKeyRotationSchedule
    {
        public string ScheduleName { get; set; } = string.Empty;
        public bool RotateRootKeys { get; set; }
        public bool RotateTransactionKeys { get; set; }
        public bool RotateBackupKeys { get; set; }
        public TimeSpan RootKeyInterval { get; set; } = TimeSpan.FromDays(90);
        public TimeSpan TransactionKeyInterval { get; set; } = TimeSpan.FromHours(24);
        public TimeSpan BackupKeyInterval { get; set; } = TimeSpan.FromDays(180);
    }

    public class QuantumKeyRotationResult
    {
        public DateTime RotationTimestamp { get; set; }
        public string ScheduleName { get; set; } = string.Empty;
        public Dictionary<string, string> RotatedKeys { get; set; } = new();
        public bool Success { get; set; }
    }

    public class QuantumCryptoConfiguration
    {
        public int DilithiumPrivateKeySize { get; set; } = 2528;  // CRYSTALS-Dilithium2
        public int DilithiumPublicKeySize { get; set; } = 1312;
        public int KyberPrivateKeySize { get; set; } = 1632;      // CRYSTALS-Kyber768
        public int KyberPublicKeySize { get; set; } = 1184;
        public int KyberEncapsulationSize { get; set; } = 1088;
        public int NTRUPrivateKeySize { get; set; } = 1450;       // NTRU-1576
        public int NTRUPublicKeySize { get; set; } = 1230;
    }
}
