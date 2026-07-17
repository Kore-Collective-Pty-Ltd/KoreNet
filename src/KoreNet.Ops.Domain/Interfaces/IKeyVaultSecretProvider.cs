namespace KoreNet.Ops.Domain.Interfaces;

public interface IKeyVaultSecretProvider
{
    Task<string> GetSecretAsync(string secretName, CancellationToken ct = default);
}
