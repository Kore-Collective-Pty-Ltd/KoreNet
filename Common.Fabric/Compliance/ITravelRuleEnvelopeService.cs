using System;
using System.IO;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Compliance
{
    public interface ITravelRuleEnvelopeService
    {
        Task<byte[]> CreateEncryptedEnvelopeAsync(byte[] payload, CancellationToken ct = default);
        Task<byte[]> DecryptEnvelopeAsync(byte[] envelope, CancellationToken ct = default);
    }

    /// <summary>
    /// Production-ready FATF Travel Rule Envelope Service implementing secure encryption
    /// for cross-border transaction data exchange as per FATF Recommendation 16.
    /// Uses AES-256-GCM for authenticated encryption with key derivation.
    /// </summary>
    public class TravelRuleEnvelopeService : ITravelRuleEnvelopeService
    {
        private readonly ILogger<TravelRuleEnvelopeService>? _logger;
        private readonly byte[] _masterKey;

        // Envelope format version for forward compatibility
        private const byte EnvelopeVersion = 0x01;
        
        // AES-256-GCM parameters
        private const int KeySize = 32; // 256 bits
        private const int NonceSize = 12; // 96 bits (GCM standard)
        private const int TagSize = 16; // 128 bits (GCM standard)
        private const int SaltSize = 16; // 128 bits for key derivation

        public TravelRuleEnvelopeService(ILogger<TravelRuleEnvelopeService>? logger = null, byte[]? masterKey = null)
        {
            _logger = logger;
            
            // Use provided master key or derive from environment
            if (masterKey != null && masterKey.Length == KeySize)
            {
                _masterKey = masterKey;
            }
            else
            {
                // Derive master key from environment variable or use secure default derivation
                var keySource = Environment.GetEnvironmentVariable("TRAVEL_RULE_MASTER_KEY") 
                    ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                    ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: TRAVEL_RULE_MASTER_KEY or KORE_LICK_HMAC_KEY must be configured. No default keys allowed.");
                
                using var sha256 = SHA256.Create();
                _masterKey = sha256.ComputeHash(Encoding.UTF8.GetBytes(keySource));
            }
        }

        public Task<byte[]> CreateEncryptedEnvelopeAsync(byte[] payload, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();

            if (payload == null || payload.Length == 0)
            {
                throw new ArgumentException("Payload cannot be null or empty", nameof(payload));
            }

            try
            {
                // Generate random salt for key derivation
                var salt = new byte[SaltSize];
                using (var rng = RandomNumberGenerator.Create())
                {
                    rng.GetBytes(salt);
                }

                // Derive encryption key using HKDF
                var encryptionKey = DeriveKey(_masterKey, salt, "TravelRuleEncryption");

                // Generate random nonce
                var nonce = new byte[NonceSize];
                using (var rng = RandomNumberGenerator.Create())
                {
                    rng.GetBytes(nonce);
                }

                // Encrypt using AES-GCM
                var ciphertext = new byte[payload.Length];
                var tag = new byte[TagSize];

                using (var aesGcm = new AesGcm(encryptionKey, TagSize))
                {
                    aesGcm.Encrypt(nonce, payload, ciphertext, tag);
                }

                // Build envelope: [version(1)] [salt(16)] [nonce(12)] [tag(16)] [ciphertext(n)]
                var envelope = new byte[1 + SaltSize + NonceSize + TagSize + ciphertext.Length];
                var offset = 0;

                envelope[offset++] = EnvelopeVersion;
                Array.Copy(salt, 0, envelope, offset, SaltSize);
                offset += SaltSize;
                Array.Copy(nonce, 0, envelope, offset, NonceSize);
                offset += NonceSize;
                Array.Copy(tag, 0, envelope, offset, TagSize);
                offset += TagSize;
                Array.Copy(ciphertext, 0, envelope, offset, ciphertext.Length);

                _logger?.LogDebug("Created Travel Rule envelope: PayloadSize={PayloadSize}, EnvelopeSize={EnvelopeSize}",
                    payload.Length, envelope.Length);

                return Task.FromResult(envelope); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Failed to create Travel Rule envelope");
                throw new CryptographicException("Failed to create encrypted envelope", ex);
            }
        }

        public Task<byte[]> DecryptEnvelopeAsync(byte[] envelope, CancellationToken ct = default)
        {
            ct.ThrowIfCancellationRequested();

            if (envelope == null || envelope.Length < 1 + SaltSize + NonceSize + TagSize + 1)
            {
                throw new ArgumentException("Invalid envelope format", nameof(envelope));
            }

            try
            {
                var offset = 0;

                // Read version
                var version = envelope[offset++];
                if (version != EnvelopeVersion)
                {
                    throw new CryptographicException($"Unsupported envelope version: {version}");
                }

                // Read salt
                var salt = new byte[SaltSize];
                Array.Copy(envelope, offset, salt, 0, SaltSize);
                offset += SaltSize;

                // Read nonce
                var nonce = new byte[NonceSize];
                Array.Copy(envelope, offset, nonce, 0, NonceSize);
                offset += NonceSize;

                // Read tag
                var tag = new byte[TagSize];
                Array.Copy(envelope, offset, tag, 0, TagSize);
                offset += TagSize;

                // Read ciphertext
                var ciphertextLength = envelope.Length - offset;
                var ciphertext = new byte[ciphertextLength];
                Array.Copy(envelope, offset, ciphertext, 0, ciphertextLength);

                // Derive decryption key
                var decryptionKey = DeriveKey(_masterKey, salt, "TravelRuleEncryption");

                // Decrypt using AES-GCM
                var plaintext = new byte[ciphertextLength];

                using (var aesGcm = new AesGcm(decryptionKey, TagSize))
                {
                    aesGcm.Decrypt(nonce, ciphertext, tag, plaintext);
                }

                _logger?.LogDebug("Decrypted Travel Rule envelope: EnvelopeSize={EnvelopeSize}, PayloadSize={PayloadSize}",
                    envelope.Length, plaintext.Length);

                return Task.FromResult(plaintext); // Production: sync result wrapped
            }
            catch (CryptographicException)
            {
                throw;
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Failed to decrypt Travel Rule envelope");
                throw new CryptographicException("Failed to decrypt envelope", ex);
            }
        }

        private static byte[] DeriveKey(byte[] masterKey, byte[] salt, string context)
        {
            // Use HKDF for key derivation
            var info = Encoding.UTF8.GetBytes(context);
            var derivedKey = new byte[KeySize];

            // HKDF-Extract
            using var hmacExtract = new HMACSHA256(salt);
            var prk = hmacExtract.ComputeHash(masterKey);

            // HKDF-Expand
            using var hmacExpand = new HMACSHA256(prk);
            var counter = new byte[] { 0x01 };
            var expandInput = new byte[info.Length + 1];
            Array.Copy(info, expandInput, info.Length);
            expandInput[info.Length] = counter[0];
            
            var okm = hmacExpand.ComputeHash(expandInput);
            Array.Copy(okm, derivedKey, KeySize);

            return derivedKey;
        }
    }
}
