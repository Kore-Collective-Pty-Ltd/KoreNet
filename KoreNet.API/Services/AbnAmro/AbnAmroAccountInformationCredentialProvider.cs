using System.Collections.Concurrent;
using Azure.Core;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;

namespace KoreNet.API.Services.AbnAmro;

public enum AbnAmroAccountInformationAccessMode
{
    Direct,
    BankConnection,
}

public static class AbnAmroAccountInformationCredentialResolver
{
    public const string DirectScope =
        "account:details:read account:balance:read account:transaction:read";
    public const string BankConnectionScope =
        "bankconnection:account-details:read bankconnection:account-balance:read bankconnection:account-transaction:read";

    public static string SecretPrefix(AbnAmroRail rail) =>
        rail == AbnAmroRail.Sandbox
            ? "ABN-AMRO-SANDBOX-ACCOUNT-INFORMATION"
            : "ABN-AMRO-ACCOUNT-INFORMATION";

    public static string[] SecretNames(AbnAmroRail rail)
    {
        var prefix = SecretPrefix(rail);
        return
        [
            $"{prefix}-CLIENT-ID",
            $"{prefix}-API-KEY",
            $"{prefix}-API-BASE-URL",
            $"{prefix}-AUTH-URL",
            $"{prefix}-ACCESS-MODE",
            $"{prefix}-SCOPE",
            $"{prefix}-TRANSPORT-CERTIFICATE",
            $"{prefix}-TRANSPORT-CERTIFICATE-PASSWORD",
        ];
    }

    public static AbnAmroAccountInformationAccessMode ParseAccessMode(string? value) =>
        string.Equals(value?.Trim(), "bankconnection", StringComparison.OrdinalIgnoreCase)
        || string.Equals(value?.Trim(), "bank-connection", StringComparison.OrdinalIgnoreCase)
            ? AbnAmroAccountInformationAccessMode.BankConnection
            : AbnAmroAccountInformationAccessMode.Direct;

    public static bool TryParseAccessMode(
        string? value,
        out AbnAmroAccountInformationAccessMode mode)
    {
        if (string.Equals(value?.Trim(), "direct", StringComparison.OrdinalIgnoreCase))
        {
            mode = AbnAmroAccountInformationAccessMode.Direct;
            return true;
        }

        if (string.Equals(value?.Trim(), "bankconnection", StringComparison.OrdinalIgnoreCase)
            || string.Equals(value?.Trim(), "bank-connection", StringComparison.OrdinalIgnoreCase))
        {
            mode = AbnAmroAccountInformationAccessMode.BankConnection;
            return true;
        }

        mode = default;
        return false;
    }

    public static string AccessModeName(AbnAmroAccountInformationAccessMode mode) =>
        mode == AbnAmroAccountInformationAccessMode.BankConnection
            ? "bankconnection"
            : "direct";

    public static string ScopeFor(AbnAmroAccountInformationAccessMode mode) =>
        mode == AbnAmroAccountInformationAccessMode.BankConnection
            ? BankConnectionScope
            : DirectScope;

    public static string ResolveBaseUrl(IConfiguration configuration, AbnAmroRail rail) =>
        Resolve(configuration, rail, "API-BASE-URL", "BaseUrl")
        ?? AbnAmroApiCredentialResolver.ResolveBaseUrl(configuration, rail);

    public static string ResolveAuthUrl(IConfiguration configuration, AbnAmroRail rail) =>
        Resolve(configuration, rail, "AUTH-URL", "AuthUrl")
        ?? AbnAmroApiCredentialResolver.ResolveAuthUrl(configuration, rail);

    public static string? ResolveClientId(IConfiguration configuration, AbnAmroRail rail) =>
        Resolve(configuration, rail, "CLIENT-ID", "ClientId");

    public static string? ResolveApiKey(IConfiguration configuration, AbnAmroRail rail) =>
        Resolve(configuration, rail, "API-KEY", "ApiKey");

    public static AbnAmroAccountInformationAccessMode ResolveAccessMode(
        IConfiguration configuration,
        AbnAmroRail rail) =>
        ParseAccessMode(Resolve(configuration, rail, "ACCESS-MODE", "AccessMode"));

    public static string ResolveScope(IConfiguration configuration, AbnAmroRail rail)
    {
        var mode = ResolveAccessMode(configuration, rail);
        var configured = Resolve(configuration, rail, "SCOPE", "Scope");
        return string.IsNullOrWhiteSpace(configured) ? ScopeFor(mode) : configured.Trim();
    }

    public static string? ResolveTransportCertificate(
        IConfiguration configuration,
        AbnAmroRail rail) =>
        Resolve(configuration, rail, "TRANSPORT-CERTIFICATE", "TransportCertificate");

    public static string? ResolveTransportCertificatePassword(
        IConfiguration configuration,
        AbnAmroRail rail) =>
        Resolve(
            configuration,
            rail,
            "TRANSPORT-CERTIFICATE-PASSWORD",
            "TransportCertificatePassword");

    public static bool ScopeMatchesMode(
        string? scope,
        AbnAmroAccountInformationAccessMode mode)
    {
        if (string.IsNullOrWhiteSpace(scope))
        {
            return false;
        }

        var expected = ScopeFor(mode)
            .Split(' ', StringSplitOptions.RemoveEmptyEntries)
            .Order(StringComparer.Ordinal)
            .ToArray();
        var actual = scope
            .Split(' ', StringSplitOptions.RemoveEmptyEntries)
            .Distinct(StringComparer.Ordinal)
            .Order(StringComparer.Ordinal)
            .ToArray();
        return expected.SequenceEqual(actual, StringComparer.Ordinal);
    }

    private static string? Resolve(
        IConfiguration configuration,
        AbnAmroRail rail,
        string secretSuffix,
        string sectionKey)
    {
        var prefix = SecretPrefix(rail);
        var railName = AbnAmroApiCredentialResolver.RailName(rail);
        var candidates = new[]
        {
            $"{prefix}-{secretSuffix}",
            $"{prefix.Replace('-', '_')}_{secretSuffix.Replace('-', '_')}",
            $"AbnAmroAccountInformation:{railName}:{sectionKey}",
        };
        foreach (var key in candidates)
        {
            var value = configuration[key];
            if (!string.IsNullOrWhiteSpace(value))
            {
                return value.Trim();
            }
        }

        var environmentValue = Environment.GetEnvironmentVariable(
            $"{prefix.Replace('-', '_')}_{secretSuffix.Replace('-', '_')}");
        return string.IsNullOrWhiteSpace(environmentValue)
            ? null
            : environmentValue.Trim();
    }
}

public sealed record AbnAmroAccountInformationCredentialSnapshot(
    string? ClientId,
    string? ApiKey,
    string BaseUrl,
    string AuthUrl,
    AbnAmroAccountInformationAccessMode AccessMode,
    string Scope,
    string? TransportCertificateBase64,
    string? TransportCertificatePassword)
{
    public bool IsConfigured =>
        !string.IsNullOrWhiteSpace(ClientId)
        && !string.IsNullOrWhiteSpace(ApiKey)
        && Uri.TryCreate(BaseUrl, UriKind.Absolute, out var baseUri)
        && baseUri.Scheme == Uri.UriSchemeHttps
        && Uri.TryCreate(AuthUrl, UriKind.Absolute, out var authUri)
        && authUri.Scheme == Uri.UriSchemeHttps
        && AbnAmroAccountInformationCredentialResolver.ScopeMatchesMode(Scope, AccessMode)
        && !string.IsNullOrWhiteSpace(TransportCertificateBase64);

    public AbnAmroCredentialSnapshot ToTransportSnapshot() => new(
        ClientId,
        null,
        ApiKey,
        BaseUrl,
        AuthUrl,
        Scope,
        TransportCertificateBase64,
        TransportCertificatePassword);
}

public interface IAbnAmroAccountInformationCredentialProvider
{
    Task<AbnAmroAccountInformationCredentialSnapshot> GetAsync(
        AbnAmroRail rail,
        CancellationToken cancellationToken = default);

    Task<string[]> StoreAsync(
        AbnAmroRail rail,
        string clientId,
        string apiKey,
        string baseUrl,
        string authUrl,
        AbnAmroAccountInformationAccessMode accessMode,
        string scope,
        string transportCertificateBase64,
        string? transportCertificatePassword,
        CancellationToken cancellationToken = default);

    void Invalidate(AbnAmroRail rail);
}

public sealed class AbnAmroAccountInformationCredentialProvider
    : IAbnAmroAccountInformationCredentialProvider
{
    private static readonly TimeSpan CacheDuration = TimeSpan.FromMinutes(5);

    private readonly IConfiguration _configuration;
    private readonly ILogger<AbnAmroAccountInformationCredentialProvider> _logger;
    private readonly ConcurrentDictionary<AbnAmroRail, CacheEntry> _cache = new();
    private readonly ConcurrentDictionary<AbnAmroRail, SemaphoreSlim> _locks = new();
    private readonly Lazy<SecretClient> _secretClient;

    public AbnAmroAccountInformationCredentialProvider(
        IConfiguration configuration,
        ILogger<AbnAmroAccountInformationCredentialProvider> logger)
    {
        _configuration = configuration;
        _logger = logger;
        _secretClient = new Lazy<SecretClient>(CreateSecretClient);
    }

    public async Task<AbnAmroAccountInformationCredentialSnapshot> GetAsync(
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
        string apiKey,
        string baseUrl,
        string authUrl,
        AbnAmroAccountInformationAccessMode accessMode,
        string scope,
        string transportCertificateBase64,
        string? transportCertificatePassword,
        CancellationToken cancellationToken = default)
    {
        var prefix = AbnAmroAccountInformationCredentialResolver.SecretPrefix(rail);
        var values = new Dictionary<string, string>(StringComparer.Ordinal)
        {
            [$"{prefix}-CLIENT-ID"] = clientId,
            [$"{prefix}-API-KEY"] = apiKey,
            [$"{prefix}-API-BASE-URL"] = baseUrl,
            [$"{prefix}-AUTH-URL"] = authUrl,
            [$"{prefix}-ACCESS-MODE"] =
                AbnAmroAccountInformationCredentialResolver.AccessModeName(accessMode),
            [$"{prefix}-SCOPE"] = scope,
            [$"{prefix}-TRANSPORT-CERTIFICATE"] = transportCertificateBase64,
        };
        if (!string.IsNullOrWhiteSpace(transportCertificatePassword))
        {
            values[$"{prefix}-TRANSPORT-CERTIFICATE-PASSWORD"] =
                transportCertificatePassword;
        }

        foreach (var pair in values)
        {
            await _secretClient.Value.SetSecretAsync(pair.Key, pair.Value, cancellationToken);
        }

        Invalidate(rail);
        return [.. values.Keys];
    }

    public void Invalidate(AbnAmroRail rail) => _cache.TryRemove(rail, out _);

    private async Task<AbnAmroAccountInformationCredentialSnapshot> LoadAsync(
        AbnAmroRail rail,
        CancellationToken cancellationToken)
    {
        var names = AbnAmroAccountInformationCredentialResolver.SecretNames(rail);
        var values = new string?[names.Length];
        try
        {
            var tasks = names.Select((name, index) =>
                LoadSecretAsync(name, index, values, cancellationToken));
            await Task.WhenAll(tasks);
        }
        catch (Exception ex)
        {
            _logger.LogWarning(
                ex,
                "ABN AMRO Account Information {Rail} Key Vault load failed; using environment/configuration fallback",
                rail);
        }

        var accessMode = AbnAmroAccountInformationCredentialResolver.ParseAccessMode(
            values[4]
            ?? AbnAmroAccountInformationCredentialResolver.AccessModeName(
                AbnAmroAccountInformationCredentialResolver.ResolveAccessMode(
                    _configuration,
                    rail)));
        return new AbnAmroAccountInformationCredentialSnapshot(
            values[0]
            ?? AbnAmroAccountInformationCredentialResolver.ResolveClientId(
                _configuration,
                rail),
            values[1]
            ?? AbnAmroAccountInformationCredentialResolver.ResolveApiKey(
                _configuration,
                rail),
            values[2]
            ?? AbnAmroAccountInformationCredentialResolver.ResolveBaseUrl(
                _configuration,
                rail),
            values[3]
            ?? AbnAmroAccountInformationCredentialResolver.ResolveAuthUrl(
                _configuration,
                rail),
            accessMode,
            values[5]
            ?? AbnAmroAccountInformationCredentialResolver.ResolveScope(
                _configuration,
                rail),
            values[6]
            ?? AbnAmroAccountInformationCredentialResolver.ResolveTransportCertificate(
                _configuration,
                rail),
            values[7]
            ?? AbnAmroAccountInformationCredentialResolver.ResolveTransportCertificatePassword(
                _configuration,
                rail));
    }

    private async Task LoadSecretAsync(
        string name,
        int index,
        string?[] values,
        CancellationToken cancellationToken)
    {
        try
        {
            var response = await _secretClient.Value.GetSecretAsync(
                name,
                cancellationToken: cancellationToken);
            values[index] = response.Value.Value;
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

        return global::Common.Fabric.Security.AzureCredentialFactory.Create();
    }

    private sealed record CacheEntry(
        AbnAmroAccountInformationCredentialSnapshot Snapshot,
        DateTimeOffset CapturedAt);
}
