using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Crypto
{
    public interface IPQKeyProvider
    {
        Task<byte[]> GenerateKeyAsync(CancellationToken ct = default);
        Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKey, CancellationToken ct = default);
        Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKey, CancellationToken ct = default);
        Task<byte[]> SignAsync(byte[] message, byte[] privateKey, CancellationToken ct = default);
        Task<bool> VerifyAsync(byte[] message, byte[] signature, byte[] publicKey, CancellationToken ct = default);
        string Algorithm { get; }
    }
}
