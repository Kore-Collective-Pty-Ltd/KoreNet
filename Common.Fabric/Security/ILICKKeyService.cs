using System.Threading;
using System.Threading.Tasks;
using Azure.Security.KeyVault.Keys;

namespace Common.Fabric.Security
{
    public interface ILickKeyService
    {
        Task<string> GetLickKeyAsync(string signerId, CancellationToken ct = default);
            Task<string> RotateKeyAsync(string keyDomain, CancellationToken ct = default);
}

    public interface ILICKKeyService : ILickKeyService
    {
        Task<string> CreateLICKKeyAsync(string keyName, int keySize = 4096, bool hardwareProtected = true);
        Task<bool> ValidateLICKSignatureAsync(string keyId, string data, string signature);
        Task<string> SignWithLICKKeyAsync(string keyId, string data);
        Task<KeyVaultKey> GetLICKKeyAsync(string keyId);
        Task<bool> RotateLICKKeyAsync(string keyId);
        Task<List<string>> ListLICKKeysAsync();
        Task<string> GenerateSignature(string data, string keyId);
        Task<bool> ValidateKeyIntegrity(string keyId);
    }
}
