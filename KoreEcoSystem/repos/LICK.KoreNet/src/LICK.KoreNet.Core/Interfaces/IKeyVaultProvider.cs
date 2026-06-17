namespace LICK.KoreNet.Core.Interfaces;

public interface IKeyVaultProvider
{
    Task<byte[]> GetSigningKeyAsync(string keyId, CancellationToken cancellationToken = default);
    Task<string> CreateKeyAsync(string? keyId, string algorithm, CancellationToken cancellationToken = default);
    Task<IReadOnlyList<string>> ListKeyIdsAsync(CancellationToken cancellationToken = default);
    Task<string> GetCurrentKeyIdAsync(CancellationToken cancellationToken = default);
    Task SetCurrentKeyIdAsync(string keyId, CancellationToken cancellationToken = default);
}
