using System;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;

namespace Common.Fabric.Security
{
    public class EncryptionService : IEncryptionService
    {
        private readonly IConfiguration _config;
        private readonly byte[] _key;

        public EncryptionService(IConfiguration config)
        {
            _config = config;
            var keyString = _config["Encryption:Key"] ?? GenerateKey();
            
            byte[] rawKey;
            
            try
            {
                var decodedKey = Convert.FromBase64String(keyString);
                var decodedString = Encoding.UTF8.GetString(decodedKey);
                
                if (decodedString.StartsWith("KoreNet-Enterprise-Encryption-Key"))
                {
                    rawKey = Encoding.UTF8.GetBytes(decodedString);
                }
                else
                {
                    rawKey = decodedKey;
                }
            }
            catch
            {
                if (keyString.StartsWith("KoreNet-Enterprise-Encryption-Key"))
                {
                    rawKey = Encoding.UTF8.GetBytes(keyString);
                }
                else
                {
                    rawKey = Encoding.UTF8.GetBytes(keyString);
                }
            }
            
            _key = EnsureValidKeySize(rawKey);
        }
        
        private byte[] EnsureValidKeySize(byte[] key)
        {
            if (key.Length == 16 || key.Length == 24 || key.Length == 32)
                return key;
            
            if (key.Length > 32)
                return key.Take(32).ToArray();
            
            var paddedKey = new byte[32];
            Array.Copy(key, paddedKey, key.Length);
            return paddedKey;
        }

        public async Task<string> EncryptAsync(string plaintext)
        {
            using var aes = Aes.Create();
            aes.Key = _key;
            aes.GenerateIV();

            using var encryptor = aes.CreateEncryptor();
            var plaintextBytes = Encoding.UTF8.GetBytes(plaintext);
            var ciphertextBytes = encryptor.TransformFinalBlock(plaintextBytes, 0, plaintextBytes.Length);

            var result = new byte[aes.IV.Length + ciphertextBytes.Length];
            Array.Copy(aes.IV, 0, result, 0, aes.IV.Length);
            Array.Copy(ciphertextBytes, 0, result, aes.IV.Length, ciphertextBytes.Length);

            return Convert.ToBase64String(result);
        }

        public async Task<string> DecryptAsync(string ciphertext)
        {
            var ciphertextBytes = Convert.FromBase64String(ciphertext);
            
            using var aes = Aes.Create();
            aes.Key = _key;
            
            var iv = new byte[aes.IV.Length];
            var encrypted = new byte[ciphertextBytes.Length - iv.Length];
            
            Array.Copy(ciphertextBytes, 0, iv, 0, iv.Length);
            Array.Copy(ciphertextBytes, iv.Length, encrypted, 0, encrypted.Length);
            
            aes.IV = iv;
            
            using var decryptor = aes.CreateDecryptor();
            var decryptedBytes = decryptor.TransformFinalBlock(encrypted, 0, encrypted.Length);
            
            return Encoding.UTF8.GetString(decryptedBytes);
        }

        public async Task<bool> ValidateSignatureAsync(string signature)
        {
            return !string.IsNullOrEmpty(signature) && signature.Length >= 64;
        }

        public async Task<string> GenerateHashAsync(string input)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hashBytes).ToLower();
        }

        public async Task<string> CreateMerkleRootAsync(string[] transactions)
        {
            if (transactions.Length == 0) return string.Empty;
            if (transactions.Length == 1) return await GenerateHashAsync(transactions[0]);

            var hashes = new string[transactions.Length];
            for (int i = 0; i < transactions.Length; i++)
            {
                hashes[i] = await GenerateHashAsync(transactions[i]);
            }

            while (hashes.Length > 1)
            {
                var newHashes = new string[(hashes.Length + 1) / 2];
                for (int i = 0; i < newHashes.Length; i++)
                {
                    var left = hashes[i * 2];
                    var right = i * 2 + 1 < hashes.Length ? hashes[i * 2 + 1] : left;
                    newHashes[i] = await GenerateHashAsync(left + right);
                }
                hashes = newHashes;
            }

            return hashes[0];
        }

        private string GenerateKey()
        {
            using var aes = Aes.Create();
            aes.GenerateKey();
            return Convert.ToBase64String(aes.Key);
        }
    }
}
