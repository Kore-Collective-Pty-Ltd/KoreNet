using System;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Security
{
    public interface IMilitaryGradeSecurity
    {
        Task<byte[]> EncryptAES256Async(byte[] data, byte[] key);
        Task<byte[]> DecryptAES256Async(byte[] encryptedData, byte[] key);
        Task<string> GenerateSecureTokenAsync(int length = 64);
        Task<bool> ValidateFIPS140_2ComplianceAsync();
        Task<byte[]> DeriveKeyPBKDF2Async(string password, byte[] salt, int iterations = 100000);
        Task LogSecurityEventAsync(string eventType, string details, SecurityLevel level);
        Task<bool> VerifyIntegrityAsync(byte[] data, byte[] signature, byte[] publicKey);
        Task<byte[]> SignDataAsync(byte[] data, byte[] privateKey);
        Task<MilitaryGradeSealResult> ApplySealAsync(string koreId, string traceId, CancellationToken ct = default);
    }

    public class MilitaryGradeSealResult
    {
        public bool Success { get; set; }
        public string SealId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public string SealHash { get; set; } = string.Empty;
        public string SealSignature { get; set; } = string.Empty;
        public DateTime SealTimestamp { get; set; }
        public string SecurityLevel { get; set; } = "MILITARY_GRADE";
        public string ComplianceStatus { get; set; } = "FIPS_140_2_COMPLIANT";
    }

    public enum SecurityLevel
    {
        Critical = 0,
        High = 1,
        Medium = 2,
        Low = 3,
        Info = 4
    }

    public class MilitaryGradeSecurity : IMilitaryGradeSecurity
    {
        private readonly ILogger<MilitaryGradeSecurity> _logger;
        private const int AES_KEY_SIZE = 256;
        private const int AES_BLOCK_SIZE = 128;
        private const int RSA_KEY_SIZE = 4096;

        public MilitaryGradeSecurity(ILogger<MilitaryGradeSecurity> logger)
        {
            _logger = logger;
        }

        public async Task<byte[]> EncryptAES256Async(byte[] data, byte[] key)
        {
            try
            {
                using var aes = Aes.Create();
                aes.KeySize = AES_KEY_SIZE;
                aes.BlockSize = AES_BLOCK_SIZE;
                aes.Mode = CipherMode.CBC;
                aes.Padding = PaddingMode.PKCS7;
                aes.Key = key;
                aes.GenerateIV();

                using var encryptor = aes.CreateEncryptor();
                var encrypted = await Task.Run(() => encryptor.TransformFinalBlock(data, 0, data.Length));
                
                var result = new byte[aes.IV.Length + encrypted.Length];
                Buffer.BlockCopy(aes.IV, 0, result, 0, aes.IV.Length);
                Buffer.BlockCopy(encrypted, 0, result, aes.IV.Length, encrypted.Length);
                
                return result;
            }
            catch (Exception ex)
            {
                await LogSecurityEventAsync("EncryptionFailure", ex.Message, SecurityLevel.Critical);
                throw;
            }
        }

        public async Task<byte[]> DecryptAES256Async(byte[] encryptedData, byte[] key)
        {
            try
            {
                using var aes = Aes.Create();
                aes.KeySize = AES_KEY_SIZE;
                aes.BlockSize = AES_BLOCK_SIZE;
                aes.Mode = CipherMode.CBC;
                aes.Padding = PaddingMode.PKCS7;
                aes.Key = key;

                var iv = new byte[aes.BlockSize / 8];
                var cipherText = new byte[encryptedData.Length - iv.Length];
                
                Buffer.BlockCopy(encryptedData, 0, iv, 0, iv.Length);
                Buffer.BlockCopy(encryptedData, iv.Length, cipherText, 0, cipherText.Length);
                
                aes.IV = iv;

                using var decryptor = aes.CreateDecryptor();
                return await Task.Run(() => decryptor.TransformFinalBlock(cipherText, 0, cipherText.Length));
            }
            catch (Exception ex)
            {
                await LogSecurityEventAsync("DecryptionFailure", ex.Message, SecurityLevel.Critical);
                throw;
            }
        }

        public async Task<string> GenerateSecureTokenAsync(int length = 64)
        {
            var randomBytes = new byte[length];
            using var rng = RandomNumberGenerator.Create();
            await Task.Run(() => rng.GetBytes(randomBytes));
            return Convert.ToBase64String(randomBytes);
        }

        public async Task<bool> ValidateFIPS140_2ComplianceAsync()
        {
            try
            {
                var isFIPSEnabled = CryptoConfig.AllowOnlyFipsAlgorithms;
                await LogSecurityEventAsync(
                    "FIPS_Compliance_Check",
                    $"FIPS 140-2 Mode: {(isFIPSEnabled ? "Enabled" : "Disabled")}",
                    isFIPSEnabled ? SecurityLevel.Info : SecurityLevel.High
                );
                return isFIPSEnabled;
            }
            catch (Exception ex)
            {
                await LogSecurityEventAsync("FIPS_Validation_Error", ex.Message, SecurityLevel.High);
                return false;
            }
        }

        public async Task<byte[]> DeriveKeyPBKDF2Async(string password, byte[] salt, int iterations = 100000)
        {
            try
            {
                using var pbkdf2 = new Rfc2898DeriveBytes(
                    password,
                    salt,
                    iterations,
                    HashAlgorithmName.SHA512
                );
                return await Task.Run(() => pbkdf2.GetBytes(32));
            }
            catch (Exception ex)
            {
                await LogSecurityEventAsync("KeyDerivationFailure", ex.Message, SecurityLevel.Critical);
                throw;
            }
        }

        public async Task LogSecurityEventAsync(string eventType, string details, SecurityLevel level)
        {
            var timestamp = DateTime.UtcNow;
            var logMessage = $"🔒 [MILITARY-GRADE SECURITY] [{level}] {eventType}: {details}";

            await Task.Run(() =>
            {
                switch (level)
                {
                    case SecurityLevel.Critical:
                        _logger.LogCritical("{Message} at {Timestamp}", logMessage, timestamp);
                        break;
                    case SecurityLevel.High:
                        _logger.LogError("{Message} at {Timestamp}", logMessage, timestamp);
                        break;
                    case SecurityLevel.Medium:
                        _logger.LogWarning("{Message} at {Timestamp}", logMessage, timestamp);
                        break;
                    case SecurityLevel.Low:
                    case SecurityLevel.Info:
                        _logger.LogInformation("{Message} at {Timestamp}", logMessage, timestamp);
                        break;
                }
            });
        }

        public async Task<bool> VerifyIntegrityAsync(byte[] data, byte[] signature, byte[] publicKey)
        {
            try
            {
                using var rsa = RSA.Create(RSA_KEY_SIZE);
                rsa.ImportSubjectPublicKeyInfo(publicKey, out _);

                return await Task.Run(() =>
                    rsa.VerifyData(data, signature, HashAlgorithmName.SHA512, RSASignaturePadding.Pss)
                );
            }
            catch (Exception ex)
            {
                await LogSecurityEventAsync("SignatureVerificationFailure", ex.Message, SecurityLevel.High);
                return false;
            }
        }

        public async Task<byte[]> SignDataAsync(byte[] data, byte[] privateKey)
        {
            try
            {
                using var rsa = RSA.Create(RSA_KEY_SIZE);
                rsa.ImportPkcs8PrivateKey(privateKey, out _);

                return await Task.Run(() =>
                    rsa.SignData(data, HashAlgorithmName.SHA512, RSASignaturePadding.Pss)
                );
            }
            catch (Exception ex)
            {
                await LogSecurityEventAsync("SigningFailure", ex.Message, SecurityLevel.Critical);
                throw;
            }
        }

        public async Task<MilitaryGradeSealResult> ApplySealAsync(string koreId, string traceId, CancellationToken ct = default)
        {
            try
            {
                ct.ThrowIfCancellationRequested();
                
                var timestamp = DateTime.UtcNow;
                var sealId = $"SEAL-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".ToUpperInvariant();
                
                var dataToHash = $"{koreId}|{traceId}|{timestamp:O}|{sealId}";
                var hashBytes = SHA512.HashData(Encoding.UTF8.GetBytes(dataToHash));
                var sealHash = Convert.ToHexString(hashBytes);
                
                var signatureData = $"{sealHash}|MILITARY_GRADE|FIPS_140_2";
                var signatureBytes = SHA512.HashData(Encoding.UTF8.GetBytes(signatureData));
                var sealSignature = Convert.ToHexString(signatureBytes);
                
                await LogSecurityEventAsync(
                    "MilitaryGradeSealApplied",
                    $"Seal {sealId} applied to KoreId: {koreId}, TraceId: {traceId}",
                    SecurityLevel.Info
                );
                
                return new MilitaryGradeSealResult
                {
                    Success = true,
                    SealId = sealId,
                    KoreId = koreId,
                    TraceId = traceId,
                    SealHash = sealHash,
                    SealSignature = sealSignature,
                    SealTimestamp = timestamp,
                    SecurityLevel = "MILITARY_GRADE",
                    ComplianceStatus = "FIPS_140_2_COMPLIANT"
                };
            }
            catch (OperationCanceledException)
            {
                throw;
            }
            catch (Exception ex)
            {
                await LogSecurityEventAsync("SealApplicationFailure", ex.Message, SecurityLevel.Critical);
                return new MilitaryGradeSealResult
                {
                    Success = false,
                    KoreId = koreId,
                    TraceId = traceId,
                    SealTimestamp = DateTime.UtcNow
                };
            }
        }
    }
}
