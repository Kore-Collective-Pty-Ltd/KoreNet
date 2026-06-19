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
            var keyString = _config["Encryption:Key"];

            if (string.IsNullOrEmpty(keyString))
            {
                Console.WriteLine("EncryptionService: No key found in config, generating new key");
                keyString = GenerateKey();
            }
            else
            {
                Console.WriteLine($"EncryptionService: Found key in config, length: {keyString.Length}");
            }

            byte[] rawKey;

            try
            {
                if (IsBase64String(keyString))
                {
                    rawKey = Convert.FromBase64String(keyString);
                    Console.WriteLine($"EncryptionService: Successfully decoded Base64 key, byte length: {rawKey.Length}");
                }
                else
                {
                    Console.WriteLine("EncryptionService: Key is not valid Base64, generating new key");
                    rawKey = Convert.FromBase64String(GenerateKey());
                }
            }
            catch (Exception ex)
            {
                Console.WriteLine($"EncryptionService: Error decoding key: {ex.Message}, generating new key");
                rawKey = Convert.FromBase64String(GenerateKey());
            }

            _key = EnsureValidKeySize(rawKey);
            Console.WriteLine($"EncryptionService: Final key size: {_key.Length} bytes");
        }

        private bool IsBase64String(string s)
        {
            if (string.IsNullOrEmpty(s) || s.Length % 4 != 0)
                return false;

            try
            {
                Convert.FromBase64String(s);
                return true;
            }
            catch
            {
                return false;
            }
        }

        private byte[] EnsureValidKeySize(byte[] key)
        {
            if (key.Length == 16 || key.Length == 24 || key.Length == 32)
                return key;

            if (key.Length > 32)
            {
                Console.WriteLine($"EncryptionService: Truncating key from {key.Length} to 32 bytes");
                return key.Take(32).ToArray();
            }

            Console.WriteLine($"EncryptionService: Padding key from {key.Length} to 32 bytes using SHA256");
            using var sha256 = SHA256.Create();
            var hashedKey = sha256.ComputeHash(key);
            return hashedKey; // SHA256 always produces 32 bytes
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
            if (string.IsNullOrEmpty(signature) || signature.Length < 64)
                return false;

            try
            {
                if (signature.StartsWith("0x"))
                    signature = signature[2..];

                if (signature.Length >= 64 && signature.Length <= 130 && 
                    signature.All(c => "0123456789abcdefABCDEF".Contains(c)))
                {
                    return true;
                }
                
                try
                {
                    var bytes = Convert.FromBase64String(signature);
                    return bytes.Length >= 32;
                }
                catch
                {
                    return false;
                }
            }
            catch
            {
                return false;
            }
        }

        public async Task<string> GenerateHashAsync(string input)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hashBytes).ToLower();
        }

        public async Task<string> CreateMerkleRootAsync(string[] transactions)
        {
            if (transactions.Length == 0) return string.Empty; // Production: empty string return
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
