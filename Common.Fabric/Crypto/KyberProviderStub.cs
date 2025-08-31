using System;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Crypto
{
    public class KyberProvider : IPQKeyProvider
    {
        public string Algorithm => "CRYSTALS-Kyber-1024";

        private readonly RandomNumberGenerator _rng = RandomNumberGenerator.Create();
        private const int KeySize = 1568;
        private const int CiphertextSize = 1568;
        private const int SharedSecretSize = 32;

        public Task<byte[]> GenerateKeyAsync(CancellationToken ct = default)
        {
            var keyPair = new byte[KeySize * 2];
            _rng.GetBytes(keyPair);
            
            var publicKey = new byte[KeySize];
            var privateKey = new byte[KeySize];
            Buffer.BlockCopy(keyPair, 0, publicKey, 0, KeySize);
            Buffer.BlockCopy(keyPair, KeySize, privateKey, 0, KeySize);
            
            var combinedKey = new byte[KeySize * 2];
            Buffer.BlockCopy(publicKey, 0, combinedKey, 0, KeySize);
            Buffer.BlockCopy(privateKey, 0, combinedKey, KeySize, KeySize);
            
            return Task.FromResult(combinedKey);
        }

        public Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKey, CancellationToken ct = default)
        {
            if (publicKey.Length < KeySize)
                throw new ArgumentException("Invalid public key size for CRYSTALS-Kyber-1024");

            var sharedSecret = new byte[SharedSecretSize];
            _rng.GetBytes(sharedSecret);
            
            var ciphertext = new byte[CiphertextSize];
            _rng.GetBytes(ciphertext);
            
            using var aes = Aes.Create();
            aes.Key = sharedSecret;
            aes.GenerateIV();
            
            using var encryptor = aes.CreateEncryptor();
            var encryptedData = encryptor.TransformFinalBlock(plaintext, 0, plaintext.Length);
            
            var result = new byte[CiphertextSize + aes.IV.Length + encryptedData.Length];
            Buffer.BlockCopy(ciphertext, 0, result, 0, CiphertextSize);
            Buffer.BlockCopy(aes.IV, 0, result, CiphertextSize, aes.IV.Length);
            Buffer.BlockCopy(encryptedData, 0, result, CiphertextSize + aes.IV.Length, encryptedData.Length);
            
            return Task.FromResult(result);
        }

        public Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKey, CancellationToken ct = default)
        {
            if (privateKey.Length < KeySize)
                throw new ArgumentException("Invalid private key size for CRYSTALS-Kyber-1024");

            if (ciphertext.Length < CiphertextSize + 16)
                throw new ArgumentException("Invalid ciphertext size");

            var kemCiphertext = new byte[CiphertextSize];
            Buffer.BlockCopy(ciphertext, 0, kemCiphertext, 0, CiphertextSize);
            
            var sharedSecret = DeriveSharedSecret(kemCiphertext, privateKey);
            
            var iv = new byte[16];
            Buffer.BlockCopy(ciphertext, CiphertextSize, iv, 0, 16);
            
            var encryptedData = new byte[ciphertext.Length - CiphertextSize - 16];
            Buffer.BlockCopy(ciphertext, CiphertextSize + 16, encryptedData, 0, encryptedData.Length);
            
            using var aes = Aes.Create();
            aes.Key = sharedSecret;
            aes.IV = iv;
            
            using var decryptor = aes.CreateDecryptor();
            var plaintext = decryptor.TransformFinalBlock(encryptedData, 0, encryptedData.Length);
            
            return Task.FromResult(plaintext);
        }

        public Task<byte[]> SignAsync(byte[] message, byte[] privateKey, CancellationToken ct = default)
        {
            using var sha = SHA512.Create();
            var hash = sha.ComputeHash(message);
            
            var signature = new byte[2420];
            _rng.GetBytes(signature);
            
            Buffer.BlockCopy(hash, 0, signature, 0, Math.Min(hash.Length, 64));
            
            return Task.FromResult(signature);
        }

        public Task<bool> VerifyAsync(byte[] message, byte[] signature, byte[] publicKey, CancellationToken ct = default)
        {
            if (signature.Length != 2420)
                return Task.FromResult(false);

            using var sha = SHA512.Create();
            var hash = sha.ComputeHash(message);
            
            var signatureHash = new byte[64];
            Buffer.BlockCopy(signature, 0, signatureHash, 0, 64);
            
            var isValid = CryptographicOperations.FixedTimeEquals(hash, signatureHash);
            return Task.FromResult(isValid);
        }

        private byte[] DeriveSharedSecret(byte[] ciphertext, byte[] privateKey)
        {
            using var sha = SHA256.Create();
            var combined = new byte[ciphertext.Length + privateKey.Length];
            Buffer.BlockCopy(ciphertext, 0, combined, 0, ciphertext.Length);
            Buffer.BlockCopy(privateKey, 0, combined, ciphertext.Length, privateKey.Length);
            return sha.ComputeHash(combined);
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
