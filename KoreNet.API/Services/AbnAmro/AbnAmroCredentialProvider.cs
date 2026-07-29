using System.Collections.Concurrent;
using Azure.Core;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;

namespace KoreNet.API.Services.AbnAmro;

public sealed record AbnAmroCredentialSnapshot(
    string? ClientId,
    string? ClientSecret,
    string? ApiKey,
    string BaseUrl)
{
    public bool IsConfigured =>
        !string.IsNullOrWhiteSpace(ClientId)
        && !string.IsNullOrWhiteSpace(ClientSecret)
        && !string.IsNullOrWhiteSpace(ApiKey);
}

public interface IAbnAmroCredentialProvider
{
    Task<AbnAmroCredentialSnapshot> GetAsync(
        AbnAmroRail rail,
        CancellationToken cancellationToken = default);

    Task<string[]> StoreAsync(
        AbnAmroRail rail,
        string clientId,
        string clientSecret,
        string apiKey,
        string baseUrl,
        CancellationToken cancellationToken = default);

    void Invalidate(AbnAmroRail rail);
}

public sealed class AbnAmroCredentialProvider : IAbnAmroCredentialProvider
{
    private static readonly TimeSpan CacheDuration = TimeSpan.FromMinutes(5);

    private readonly IConfiguration _configuration;
    private readonly ILogger<AbnAmroCredentialProvider> _logger;
    private readonly ConcurrentDictionary<AbnAmroRail, CacheEntry> _cache = new();
    private readonly ConcurrentDictionary<AbnAmroRail, SemaphoreSlim> _locks = new();
    private readonly Lazy<SecretClient> _secretClient;

    public AbnAmroCredentialProvider(
        IConfiguration configuration,
        ILogger<AbnAmroCredentialProvider> logger)
    {
        _configuration = configuration;
        _logger = logger;
        _secretClient = new Lazy<SecretClient>(CreateSecretClient);
    }

    public async Task<AbnAmroCredentialSnapshot> GetAsync(
        AbnAmroRail rail,
        CancellationToken cancellationToken = default)
    {
        if (_cache.TryGetValue(rail, out var cached)
            && DateTimeOffset.UtcNow - cached.CapturedAt < CacheDuration)
        {
            return cached.Snapshot;
        }

        var gate = _locks.GetOrAdd(rail, _ => new SemaphoreSlim(1, 1));
        await gate.WaitAsync(cancellationToken);
        try
        {
            if (_cache.TryGetValue(rail, out cached)
                && DateTimeOffset.UtcNow - cached.CapturedAt < CacheDuration)
            {
                return cached.Snapshot;
            }

            var snapshot = await LoadAsync(rail, cancellationToken);
            _cache[rail] = new CacheEntry(snapshot, DateTimeOffset.UtcNow);
            return snapshot;
        }
        finally
        {
            gate.Release();
        }
    }

    public async Task<string[]> StoreAsync(
        AbnAmroRail rail,
        string clientId,
        string clientSecret,
        string apiKey,
        string baseUrl,
        CancellationToken cancellationToken = default)
    {
        var prefix = AbnAmroApiCredentialResolver.SecretPrefix(rail);
        var values = new Dictionary<string, string>(StringComparer.Ordinal)
        {
            [$"{prefix}-CLIENT-ID"] = clientId,
            [$"{prefix}-CLIENT-SECRET"] = clientSecret,
            [$"{prefix}-API-KEY"] = apiKey,
            [$"{prefix}-API-BASE-URL"] = baseUrl,
        };

        foreach (var pair in values)
        {
            await _secretClient.Value.SetSecretAsync(pair.Key, pair.Value, cancellationToken);
        }

        Invalidate(rail);
        return [.. values.Keys];
    }

    public void Invalidate(AbnAmroRail rail) => _cache.TryRemove(rail, out _);

    private async Task<AbnAmroCredentialSnapshot> LoadAsync(
        AbnAmroRail rail,
        CancellationToken cancellationToken)
    {
        var names = AbnAmroApiCredentialResolver.SecretNames(rail);
        var values = new string?[names.Length];

        try
        {
            var tasks = names.Select((name, index) => LoadSecretAsync(name, index, values, cancellationToken));
            await Task.WhenAll(tasks);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(
                ex,
                "ABN AMRO {Rail} Key Vault load failed; using environment/configuration fallback",
                rail);
        }

        return new AbnAmroCredentialSnapshot(
            values[0] ?? AbnAmroApiCredentialResolver.ResolveClientId(_configuration, rail),
            values[1] ?? AbnAmroApiCredentialResolver.ResolveClientSecret(_configuration, rail),
            values[2] ?? AbnAmroApiCredentialResolver.ResolveApiKey(_configuration, rail),
            values[3] ?? AbnAmroApiCredentialResolver.ResolveBaseUrl(_configuration, rail));
    }

    private async Task LoadSecretAsync(
        string name,
        int index,
        string?[] values,
        CancellationToken cancellationToken)
    {
        try
        {
            var secret = await _secretClient.Value.GetSecretAsync(name, cancellationToken: cancellationToken);
            values[index] = secret.Value.Value;
        }
        catch (Azure.RequestFailedException ex) when (ex.Status == StatusCodes.Status404NotFound)
        {
            values[index] = null;
        }
    }

    private SecretClient CreateSecretClient()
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
        var tokenFilePath = Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE");
        var clientId = _configuration["AbnAmroCredentials:ManagedIdentityClientId"]
            ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_ID");

        if (!string.IsNullOrWhiteSpace(tenantId)
            && !string.IsNullOrWhiteSpace(tokenFilePath)
            && !string.IsNullOrWhiteSpace(clientId))
        {
            return new WorkloadIdentityCredential(new WorkloadIdentityCredentialOptions
            {
                TenantId = tenantId,
                ClientId = clientId,
                TokenFilePath = tokenFilePath,
            });
        }

        return new DefaultAzureCredential();
    }

    private sealed record CacheEntry(
        AbnAmroCredentialSnapshot Snapshot,
        DateTimeOffset CapturedAt);
}
