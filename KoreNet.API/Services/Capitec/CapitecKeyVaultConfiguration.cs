using System.Text.Json;
using Azure.Core;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Configuration;

namespace KoreNet.API.Services.Capitec;

public static class CapitecKeyVaultConfigurationExtensions
{
    public static IConfigurationBuilder AddCapitecKeyVault(
        this IConfigurationBuilder builder,
        Uri vaultUri,
        TokenCredential credential,
        TimeSpan reloadInterval)
    {
        return builder.Add(new CapitecKeyVaultConfigurationSource(
            new SecretClient(vaultUri, credential),
            reloadInterval));
    }
}

public static class CapitecKeyVaultCredentialFactory
{
    public static bool TryCreate(
        IConfiguration configuration,
        out TokenCredential? credential,
        out string reason)
    {
        // A dedicated per-bank identity wins; absent that, the workload identity the AKS
        // webhook injected into the pod (AZURE_CLIENT_ID) is the same identity that RBACs
        // koreconfigsa for every other rail secret, so it is the correct fallback.
        var clientId = configuration["CapitecCredentials:ManagedIdentityClientId"]
            ?? Environment.GetEnvironmentVariable("AZURE_CLIENT_ID");
        if (string.IsNullOrWhiteSpace(clientId))
        {
            credential = null;
            reason = "CapitecCredentials:ManagedIdentityClientId is not configured.";
            return false;
        }

        var tenantId = Environment.GetEnvironmentVariable("AZURE_TENANT_ID");
        var tokenFilePath = Environment.GetEnvironmentVariable("AZURE_FEDERATED_TOKEN_FILE");
        if (string.IsNullOrWhiteSpace(tenantId) || string.IsNullOrWhiteSpace(tokenFilePath))
        {
            credential = null;
            reason = "AKS Workload Identity environment is incomplete.";
            return false;
        }

        credential = new WorkloadIdentityCredential(new WorkloadIdentityCredentialOptions
        {
            TenantId = tenantId,
            ClientId = clientId,
            TokenFilePath = tokenFilePath,
        });
        reason = string.Empty;
        return true;
    }
}

internal sealed class CapitecKeyVaultConfigurationSource(
    SecretClient client,
    TimeSpan reloadInterval) : IConfigurationSource
{
    public IConfigurationProvider Build(IConfigurationBuilder builder) =>
        new CapitecKeyVaultConfigurationProvider(client, reloadInterval);
}

internal sealed class CapitecKeyVaultConfigurationProvider : ConfigurationProvider, IDisposable
{
    private static readonly string[] SecretNames =
    [
        "CAPITEC-CLIENT-ID",
        "CAPITEC-CLIENT-SECRET",
        "CAPITEC-API-KEY",
        "CAPITEC-API-BASE-URL",
        "CAPITEC-SANDBOX-CLIENT-ID",
        "CAPITEC-SANDBOX-CLIENT-SECRET",
        "CAPITEC-SANDBOX-API-KEY",
        "CAPITEC-SANDBOX-API-BASE-URL",
        "CAPITEC-H2H-CLIENT-ID",
        "CAPITEC-H2H-CLIENT-SECRET",
        "CAPITEC-H2H-API-KEY",
        "CAPITEC-H2H-API-BASE-URL",
        "CAPITEC-H2H-AUTH-URL",
        "CAPITEC-H2H-ARMED",
        "CAPITEC-TRUSTED-TOPOLOGY",
        "CAPITEC-TRUSTED-TOPOLOGY-REFERENCE",
        "CAPITEC-TRANSPORT-CERT-PFX",
        "CAPITEC-TRANSPORT-CERT-PASSWORD",
        "CAPITEC-AUTH-URL",
        "CAPITEC-CF-ACCESS-CLIENT-ID",
        "CAPITEC-CF-ACCESS-CLIENT-SECRET",
        "KORENET-AP-NUMBER",
    ];
    private readonly SecretClient _client;
    private readonly TimeSpan _reloadInterval;
    private readonly SemaphoreSlim _reloadLock = new(1, 1);
    private Timer? _timer;

    public CapitecKeyVaultConfigurationProvider(
        SecretClient client,
        TimeSpan reloadInterval)
    {
        _client = client;
        _reloadInterval = reloadInterval;
    }

    public override void Load()
    {
        TryReloadAsync(initialLoad: true).GetAwaiter().GetResult();
        _timer = new Timer(
            _ => _ = TryReloadAsync(initialLoad: false),
            null,
            _reloadInterval,
            _reloadInterval);
    }

    public void Dispose()
    {
        _timer?.Dispose();
    }

    private async Task TryReloadAsync(bool initialLoad)
    {
        if (!await _reloadLock.WaitAsync(0))
        {
            return;
        }

        try
        {
            var loaded = new Dictionary<string, string?>(StringComparer.OrdinalIgnoreCase);
            var unavailable = new List<object>();
            foreach (var secretName in SecretNames)
            {
                try
                {
                    var response = await _client.GetSecretAsync(secretName);
                    if (response.Value.Properties.Enabled != false)
                    {
                        loaded[secretName] = response.Value.Value;
                    }
                }
                catch (Azure.RequestFailedException ex) when (ex.Status is 403 or 404)
                {
                    unavailable.Add(new { secretName, status = ex.Status });
                }
            }

            var changed = !DictionaryEqual(Data, loaded);
            Data = loaded;
            if (!initialLoad && changed)
            {
                OnReload();
            }

            if (unavailable.Count > 0)
            {
                WriteEvent("warning", "CAPITEC_KEYVAULT_ALIASES_UNAVAILABLE", new
                {
                    unavailable,
                });
            }
        }
        catch (Exception ex)
        {
            WriteEvent("error", "CAPITEC_KEYVAULT_RELOAD_FAILED", new
            {
                errorType = ex.GetType().Name,
                detail = ex.Message,
            });
        }
        finally
        {
            _reloadLock.Release();
        }
    }

    private void WriteEvent(string level, string eventType, object detail)
    {
        Console.Error.WriteLine(JsonSerializer.Serialize(new
        {
            level,
            eventType,
            vault = _client.VaultUri.Host,
            detail,
            timestampUtc = DateTimeOffset.UtcNow,
        }));
    }

    private static bool DictionaryEqual(
        IDictionary<string, string?> current,
        IDictionary<string, string?> loaded)
    {
        return current.Count == loaded.Count
            && current.All(pair =>
                loaded.TryGetValue(pair.Key, out var value)
                && string.Equals(pair.Value, value, StringComparison.Ordinal));
    }
}