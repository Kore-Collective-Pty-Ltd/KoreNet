using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using KorePaymentMirror.Module.Config;
using KorePaymentMirror.Module.Models;
using Microsoft.Extensions.Options;

namespace KorePaymentMirror.Module.Services;

/// <summary>
/// Resolves the KMA superadmin API key + HMAC secret used to sign outbound
/// KoreNet → KMA requests. Resolution order:
///   1. Azure Key Vault (preferred, production)
///   2. Environment variables (local development only — opt-in via config)
///
/// Fail-closed: any retrieval failure raises <see cref="KmaResolutionException"/>
/// so the orchestrator aborts the mint instead of falling back to an unsigned
/// request that the KMA superadmin endpoint would reject anyway.
/// Plaintext credentials must never be placed in appsettings.json, source files,
/// commit history, PR descriptions, or any logged surface.
/// </summary>
public interface IKmaCredentialProvider
{
    Task<KmaCredentials> GetAsync(CancellationToken ct = default);
}

public sealed record KmaCredentials(string ApiKey, string ApiSecret);

public sealed class KmaCredentialProvider : IKmaCredentialProvider
{
    private readonly ILogger<KmaCredentialProvider> _logger;
    private readonly KmaOptions _options;
    private readonly Lazy<SecretClient?> _secrets;
    private KmaCredentials? _cached;
    private readonly SemaphoreSlim _lock = new(1, 1);

    public KmaCredentialProvider(ILogger<KmaCredentialProvider> logger, IOptions<KorePaymentMirrorOptions> root)
    {
        _logger = logger;
        _options = root.Value.Kma;
        _secrets = new Lazy<SecretClient?>(() =>
        {
            if (string.IsNullOrWhiteSpace(_options.KeyVaultUri))
            {
                return null;
            }
            return new SecretClient(new Uri(_options.KeyVaultUri), new DefaultAzureCredential());
        });
    }

    public async Task<KmaCredentials> GetAsync(CancellationToken ct = default)
    {
        if (_cached is not null)
        {
            return _cached;
        }

        await _lock.WaitAsync(ct);
        try
        {
            if (_cached is not null)
            {
                return _cached;
            }

            var creds = await ResolveAsync(ct);
            _cached = creds;
            return creds;
        }
        finally
        {
            _lock.Release();
        }
    }

    private async Task<KmaCredentials> ResolveAsync(CancellationToken ct)
    {
        Exception? keyVaultError = null;

        var client = _secrets.Value;
        if (client is not null
            && !string.IsNullOrWhiteSpace(_options.ApiKeySecretName)
            && !string.IsNullOrWhiteSpace(_options.ApiSecretSecretName))
        {
            try
            {
                var apiKeyTask = client.GetSecretAsync(_options.ApiKeySecretName, cancellationToken: ct);
                var apiSecretTask = client.GetSecretAsync(_options.ApiSecretSecretName, cancellationToken: ct);
                var apiKey = (await apiKeyTask).Value.Value;
                var apiSecret = (await apiSecretTask).Value.Value;

                if (string.IsNullOrWhiteSpace(apiKey) || string.IsNullOrWhiteSpace(apiSecret))
                {
                    throw new InvalidOperationException("KMA Key Vault secrets returned empty values");
                }

                _logger.LogInformation("KMA superadmin credentials loaded from Key Vault {Vault}", _options.KeyVaultUri);
                return new KmaCredentials(apiKey, apiSecret);
            }
            catch (Exception ex)
            {
                keyVaultError = ex;
                _logger.LogWarning(ex, "KMA Key Vault retrieval failed; will attempt env-var fallback if configured");
            }
        }

        var envKey = !string.IsNullOrWhiteSpace(_options.ApiKeyEnvVar)
            ? Environment.GetEnvironmentVariable(_options.ApiKeyEnvVar) : null;
        var envSecret = !string.IsNullOrWhiteSpace(_options.ApiSecretEnvVar)
            ? Environment.GetEnvironmentVariable(_options.ApiSecretEnvVar) : null;

        if (!string.IsNullOrWhiteSpace(envKey) && !string.IsNullOrWhiteSpace(envSecret))
        {
            _logger.LogWarning("KMA superadmin credentials loaded from environment variables (local-development fallback). Production MUST use Key Vault.");
            return new KmaCredentials(envKey!, envSecret!);
        }

        throw new KmaResolutionException(
            customerKoreId: "<n/a>",
            destinationBankAccount: "<n/a>",
            message: $"KMA superadmin credentials unavailable: keyVault={(_secrets.Value is null ? "disabled" : keyVaultError?.GetType().Name ?? "ok")}, env={(envKey is null || envSecret is null ? "missing" : "present")}",
            inner: keyVaultError);
    }
}
