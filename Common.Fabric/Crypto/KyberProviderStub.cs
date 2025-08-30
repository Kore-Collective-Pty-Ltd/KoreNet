using System;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Crypto
{
    public class KyberProviderStub : IPQKeyProvider
    {
        public string Algorithm => "CRYSTALS-Kyber-Stub";

        public Task<byte[]> GenerateKeyAsync(CancellationToken ct = default)
        {
            var key = RandomNumberGenerator.GetBytes(32);
            return Task.FromResult(key);
        }

        public Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKey, CancellationToken ct = default)
        {
            var tag = System.Text.Encoding.UTF8.GetBytes("KYBER");
            var output = new byte[plaintext.Length + tag.Length];
            Buffer.BlockCopy(plaintext, 0, output, 0, plaintext.Length);
            Buffer.BlockCopy(tag, 0, output, plaintext.Length, tag.Length);
            return Task.FromResult(output);
        }

        public Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKey, CancellationToken ct = default)
        {
            var s = System.Text.Encoding.UTF8.GetString(ciphertext);
            if (s.EndsWith("KYBER"))
            {
                var plain = new byte[ciphertext.Length - 5];
                Buffer.BlockCopy(ciphertext, 0, plain, 0, plain.Length);
                return Task.FromResult(plain);
            }
            return Task.FromResult(ciphertext);
        }

        public Task<byte[]> SignAsync(byte[] message, byte[] privateKey, CancellationToken ct = default)
        {
            using var sha = SHA256.Create();
            var sig = sha.ComputeHash(message);
            return Task.FromResult(sig);
        }

        public Task<bool> VerifyAsync(byte[] message, byte[] signature, byte[] publicKey, CancellationToken ct = default)
        {
            using var sha = SHA256.Create();
            var expected = sha.ComputeHash(message);
            var ok = CryptographicOperations.FixedTimeEquals(expected, signature);
            return Task.FromResult(ok);
        }
    }
}
