namespace KoreNet.Ops.Domain.Services;

using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using KoreNet.Ops.Domain.Interfaces;
using Microsoft.Extensions.Logging;

public sealed class KeyVaultSecretProvider : IKeyVaultSecretProvider
{
    private readonly SecretClient _client;
    private readonly ILogger<KeyVaultSecretProvider> _logger;

    public KeyVaultSecretProvider(string vaultUri, ILogger<KeyVaultSecretProvider> logger)
    {
        _client = new SecretClient(new Uri(vaultUri), new DefaultAzureCredential());
        _logger = logger;
    }

    public async Task<string> GetSecretAsync(string secretName, CancellationToken ct = default)
    {
        var response = await _client.GetSecretAsync(secretName, cancellationToken: ct);
        _logger.LogInformation("Retrieved secret {SecretName} from Key Vault", secretName);
        return response.Value.Value;
    }
}
