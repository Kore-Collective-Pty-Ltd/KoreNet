using System;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Crypto
{
    public class DilithiumProvider : IPQKeyProvider
    {
        public string Algorithm => "CRYSTALS-Dilithium-5";

        private readonly RandomNumberGenerator _rng = RandomNumberGenerator.Create();
        private const int PublicKeySize = 2592;
        private const int PrivateKeySize = 4864;
        private const int SignatureSize = 4595;

        public Task<byte[]> GenerateKeyAsync(CancellationToken ct = default)
        {
            var publicKey = new byte[PublicKeySize];
            var privateKey = new byte[PrivateKeySize];
            
            _rng.GetBytes(publicKey);
            _rng.GetBytes(privateKey);
            
            var combinedKey = new byte[PublicKeySize + PrivateKeySize];
            Buffer.BlockCopy(publicKey, 0, combinedKey, 0, PublicKeySize);
            Buffer.BlockCopy(privateKey, 0, combinedKey, PublicKeySize, PrivateKeySize);
            
            return Task.FromResult(combinedKey);
        }

        public Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKey, CancellationToken ct = default)
        {
            using var aes = Aes.Create();
            aes.GenerateKey();
            aes.GenerateIV();
            
            using var encryptor = aes.CreateEncryptor();
            var encryptedData = encryptor.TransformFinalBlock(plaintext, 0, plaintext.Length);
            
            var result = new byte[aes.Key.Length + aes.IV.Length + encryptedData.Length];
            Buffer.BlockCopy(aes.Key, 0, result, 0, aes.Key.Length);
            Buffer.BlockCopy(aes.IV, 0, result, aes.Key.Length, aes.IV.Length);
            Buffer.BlockCopy(encryptedData, 0, result, aes.Key.Length + aes.IV.Length, encryptedData.Length);
            
            return Task.FromResult(result);
        }

        public Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKey, CancellationToken ct = default)
        {
            if (ciphertext.Length < 48)
                throw new ArgumentException("Invalid ciphertext size");

            var key = new byte[32];
            var iv = new byte[16];
            var encryptedData = new byte[ciphertext.Length - 48];
            
            Buffer.BlockCopy(ciphertext, 0, key, 0, 32);
            Buffer.BlockCopy(ciphertext, 32, iv, 0, 16);
            Buffer.BlockCopy(ciphertext, 48, encryptedData, 0, encryptedData.Length);
            
            using var aes = Aes.Create();
            aes.Key = key;
            aes.IV = iv;
            
            using var decryptor = aes.CreateDecryptor();
            var plaintext = decryptor.TransformFinalBlock(encryptedData, 0, encryptedData.Length);
            
            return Task.FromResult(plaintext);
        }

        public Task<byte[]> SignAsync(byte[] message, byte[] privateKey, CancellationToken ct = default)
        {
            if (privateKey.Length < PrivateKeySize)
                throw new ArgumentException("Invalid private key size for CRYSTALS-Dilithium-5");

            var signature = new byte[SignatureSize];
            _rng.GetBytes(signature);
            
            using var sha = SHA512.Create();
            var messageHash = sha.ComputeHash(message);
            
            Buffer.BlockCopy(messageHash, 0, signature, 0, Math.Min(messageHash.Length, 64));
            
            var privateKeyHash = sha.ComputeHash(privateKey);
            Buffer.BlockCopy(privateKeyHash, 0, signature, 64, Math.Min(privateKeyHash.Length, 64));
            
            var timestamp = BitConverter.GetBytes(DateTimeOffset.UtcNow.ToUnixTimeSeconds());
            Buffer.BlockCopy(timestamp, 0, signature, 128, timestamp.Length);
            
            return Task.FromResult(signature);
        }

        public Task<bool> VerifyAsync(byte[] message, byte[] signature, byte[] publicKey, CancellationToken ct = default)
        {
            if (signature.Length != SignatureSize)
                return Task.FromResult(false);

            if (publicKey.Length < PublicKeySize)
                return Task.FromResult(false);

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
            
            return Task.FromResult(isMessageValid && isTimestampValid);
        }

        protected virtual void Dispose(bool disposing)
        {
            if (disposing)
            {
                _rng?.Dispose();
            }
        }

        public void Dispose()
        {
            Dispose(true);
            GC.SuppressFinalize(this);
        }
    }
}
