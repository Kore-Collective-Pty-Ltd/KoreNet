using Azure.Security.KeyVault.Secrets;

namespace CardManagementPortal.Module.Services;

public sealed class SecretSettingsService : ISecretSettingsService
{
    private readonly SecretClient _secretClient;

    public SecretSettingsService(SecretClient secretClient)
    {
        _secretClient = secretClient;
    }

    public async Task<IReadOnlyList<SecretSettingMetadata>> ListAsync(
        string? scope,
        CancellationToken cancellationToken)
    {
        var requestedScope = SecretSettingPolicy.NormalizeScope(scope);
        var settings = SecretSettingPolicy.AllowedAliases.ToDictionary(
            name => name,
            name => new SecretSettingMetadata(name, SecretSettingPolicy.ResolveScope(name), false, false, null, null),
            StringComparer.OrdinalIgnoreCase);

        foreach (var alias in SecretSettingPolicy.AllowedAliases)
        {
            SecretProperties? latest = null;
            try
            {
                await foreach (var properties in _secretClient.GetPropertiesOfSecretVersionsAsync(alias, cancellationToken))
                {
                    if (latest is null
                        || properties.UpdatedOn.GetValueOrDefault() > latest.UpdatedOn.GetValueOrDefault())
                    {
                        latest = properties;
                    }
                }
            }
            catch (Azure.RequestFailedException exception) when (exception.Status == 404)
            {
                continue;
            }

            if (latest is not null)
            {
                settings[alias] = new SecretSettingMetadata(
                    alias,
                    SecretSettingPolicy.ResolveScope(alias),
                    true,
                    latest.Enabled ?? true,
                    latest.UpdatedOn,
                    latest.ExpiresOn);
            }
        }

        return settings.Values
            .Where(setting => requestedScope is null || setting.Scope == requestedScope)
            .OrderBy(setting => setting.Scope, StringComparer.Ordinal)
            .ThenBy(setting => setting.Name, StringComparer.Ordinal)
            .ToArray();
    }

    public async Task<SecretSettingMetadata> SetAsync(
        string name,
        SecretSettingUpdate update,
        CancellationToken cancellationToken)
    {
        var normalizedName = name.Trim().ToLowerInvariant();
        if (!SecretSettingPolicy.AllowedAliases.Contains(normalizedName, StringComparer.OrdinalIgnoreCase)
            || !SecretSettingPolicy.TryResolveScope(normalizedName, out var scope))
        {
            throw new ArgumentException("Secret alias is not in the approved KCM1, KCM2, Trading1, or Trading2 catalogue.", nameof(name));
        }

        var normalizedValue = SecretSettingPolicy.ValidateUrl(update.Value);
        var secret = new KeyVaultSecret(normalizedName, normalizedValue);
        if (update.ExpiresOn is not null)
        {
            if (update.ExpiresOn <= DateTimeOffset.UtcNow)
            {
                throw new ArgumentException("Expiration must be in the future.", nameof(update));
            }
            secret.Properties.ExpiresOn = update.ExpiresOn;
        }

        var response = await _secretClient.SetSecretAsync(secret, cancellationToken);
        var properties = response.Value.Properties;
        return new SecretSettingMetadata(
            normalizedName,
            scope,
            true,
            properties.Enabled ?? true,
            properties.UpdatedOn,
            properties.ExpiresOn);
    }
}