using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Crypto
{
    public class DilithiumProviderStub : IPQKeyProvider
    {
        public string Algorithm => "CRYSTALS-Dilithium-Stub";

        public Task<byte[]> GenerateKeyAsync(CancellationToken ct = default)
        {
            var key = RandomNumberGenerator.GetBytes(32);
            return Task.FromResult(key);
        }

        public Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKey, CancellationToken ct = default)
        {
            return Task.FromResult(plaintext);
        }

        public Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKey, CancellationToken ct = default)
        {
            return Task.FromResult(ciphertext);
        }

        public Task<byte[]> SignAsync(byte[] message, byte[] privateKey, CancellationToken ct = default)
        {
            using var sha = SHA512.Create();
            var sig = sha.ComputeHash(message);
            return Task.FromResult(sig);
        }

        public Task<bool> VerifyAsync(byte[] message, byte[] signature, byte[] publicKey, CancellationToken ct = default)
        {
            using var sha = SHA512.Create();
            var expected = sha.ComputeHash(message);
            var ok = CryptographicOperations.FixedTimeEquals(expected, signature);
            return Task.FromResult(ok);
        }
    }
}
