namespace CardManagementPortal.Module.Services;

public sealed record SecretSettingMetadata(
    string Name,
    string Scope,
    bool Exists,
    bool Enabled,
    DateTimeOffset? UpdatedOn,
    DateTimeOffset? ExpiresOn);

public sealed record SecretSettingUpdate(string Value, DateTimeOffset? ExpiresOn);

public interface ISecretSettingsService
{
    Task<IReadOnlyList<SecretSettingMetadata>> ListAsync(
        string? scope,
        CancellationToken cancellationToken);

    Task<SecretSettingMetadata> SetAsync(
        string name,
        SecretSettingUpdate update,
        CancellationToken cancellationToken);
}