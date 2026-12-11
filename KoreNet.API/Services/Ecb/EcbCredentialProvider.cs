using System.Collections.Concurrent;
using Azure.Core;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;

namespace KoreNet.API.Services.Ecb;

public interface IEcbCredentialProvider
{
    Task<EcbCredentialSnapshot> GetAsync(EcbEnvironment environment, CancellationToken cancellationToken = default);
    Task<string[]> StoreAsync(EcbEnvironment environment, EcbCredentialStoreRequest request, CancellationToken cancellationToken = default);
    void Invalidate(EcbEnvironment environment);
}

public sealed class EcbCredentialProvider : IEcbCredentialProvider
{
    private static readonly TimeSpan CacheDuration = TimeSpan.FromMinutes(5);
    private readonly IConfiguration _configuration;
    private readonly ConcurrentDictionary<EcbEnvironment, CacheEntry> _cache = new();
    private readonly ConcurrentDictionary<EcbEnvironment, SemaphoreSlim> _locks = new();
    private readonly Lazy<SecretClient> _client;

    public EcbCredentialProvider(IConfiguration configuration)
    {
        _configuration = configuration;
        _client = new Lazy<SecretClient>(CreateClient);
    }

    public async Task<EcbCredentialSnapshot> GetAsync(
        EcbEnvironment environment,
        CancellationToken cancellationToken = default)
    {
        if (_cache.TryGetValue(environment, out var cached)
            && DateTimeOffset.UtcNow - cached.CapturedAt < CacheDuration)
        {
            return cached.Snapshot;
        }

        var gate = _locks.GetOrAdd(environment, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(cancellationToken);
        try
        {
            if (_cache.TryGetValue(environment, out cached)
                && DateTimeOffset.UtcNow - cached.CapturedAt < CacheDuration)
            {
                return cached.Snapshot;
            }

            var names = EcbCredentialNames.SecretNames(environment);
            var values = await Task.WhenAll(names.Select(name => GetSecretAsync(name, cancellationToken)));
            var snapshot = new EcbCredentialSnapshot(
                values[0], values[1], values[2], values[3], values[4], values[5]);
            _cache[environment] = new CacheEntry(snapshot, DateTimeOffset.UtcNow);
            return snapshot;
        }
        finally
        {
            gate.Release();
        }
    }

    public async Task<string[]> StoreAsync(
        EcbEnvironment environment,
        EcbCredentialStoreRequest request,
        CancellationToken cancellationToken = default)
    {
        var names = EcbCredentialNames.SecretNames(environment);
        var values = new[]
        {
            request.ClientId.Trim(),
            request.ClientSecret.Trim(),
            request.ApiKey.Trim(),
            request.ApiBaseUrl.Trim().TrimEnd('/'),
            request.AuthUrl.Trim(),
            request.Scope.Trim(),
        };

        for (var index = 0; index < names.Length; index++)
        {
            await _client.Value.SetSecretAsync(names[index], values[index], cancellationToken);
        }

        Invalidate(environment);
        return names;
    }

    public void Invalidate(EcbEnvironment environment) => _cache.TryRemove(environment, out _);

    private async Task<string?> GetSecretAsync(string name, CancellationToken cancellationToken)
    {
        try
        {
            var response = await _client.Value.GetSecretAsync(name, cancellationToken: cancellationToken);
            return response.Value.Value;
        }
        catch (Azure.RequestFailedException ex) when (ex.Status == StatusCodes.Status404NotFound)
        {
            return null;
        }
    }

    private SecretClient CreateClient()
    {
        var vaultName = _configuration["Azure:KeyVault:Name"]
            ?? Environment.GetEnvironmentVariable("KEYVAULT_NAME")
            ?? "koreconfigsa";
        var vaultUrl = _configuration["Azure:KeyVault:Url"]
            ?? $"https://{vaultName}.vault.azure.net";
        return new SecretClient(new Uri(vaultUrl), CreateCredential());
    }

    private TokenCredential CreateCredential()
    {
        var tenantId = Environment.GetEnvironmentVariable("AZURE_TENANT_ID");
        var tokenFile = Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE");
        var clientId = _configuration["EcbCredentials:ManagedIdentityClientId"]
            ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_ID");

        if (!string.IsNullOrWhiteSpace(tenantId)
            && !string.IsNullOrWhiteSpace(tokenFile)
            && !string.IsNullOrWhiteSpace(clientId))
        {
            return new WorkloadIdentityCredential(new WorkloadIdentityCredentialOptions
            {
                TenantId = tenantId,
                ClientId = clientId,
                TokenFilePath = tokenFile,
            });
        }

        return global::Common.Fabric.Security.AzureCredentialFactory.Create();
    }

    private sealed record CacheEntry(EcbCredentialSnapshot Snapshot, DateTimeOffset CapturedAt);
}
