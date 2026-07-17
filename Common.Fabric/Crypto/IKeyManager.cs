using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Crypto
{
    public interface IKeyManager
    {
        Task<(byte[] publicKey, byte[] privateKey)> GenerateAsync(string purpose, CancellationToken ct = default);
        Task<byte[]> GetPublicKeyAsync(string purpose, CancellationToken ct = default);
        Task<byte[]> GetPrivateKeyAsync(string purpose, CancellationToken ct = default);
    }
}
