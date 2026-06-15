using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Security
{
    public interface ILickKeyService
    {
        Task<string> GetLickKeyAsync(string signerId, CancellationToken ct = default);
        Task<bool> ValidateLickSignatureAsync(string payload, string signature, string signerId, CancellationToken ct = default);
        Task<bool> ValidateLickSignatureAsync(string payload, string signature, string timestamp, string signerId, CancellationToken ct = default);
        Task<bool> ValidateUniversalLickSignatureAsync(string payload, string signature, string timestamp, string nonce, string signerId, CancellationToken ct = default);
        Task<string> GetCurrentKeyIdAsync(string keyName, CancellationToken ct = default);
        Task StoreLickKeyAsync(string keyId, string key, CancellationToken ct = default);
        Task SetActiveKeyAsync(string keyName, string keyId, CancellationToken ct = default);
        Task<string> GenerateKeyAsync(int keySize = 256, CancellationToken ct = default);
        Task<string> SignAsync(string data, string signerId, CancellationToken ct = default);
        Task<string> RotateKeyAsync(string keyDomain, CancellationToken ct = default);
    }
}
