namespace KoreNetMobileApp.Services.Api;

/// <summary>
/// LICK key backed by platform secure storage (Android Keystore / iOS Keychain).
/// The key is provisioned during device enrolment; absence means "not enrolled",
/// and signed endpoints then fail closed rather than send with an empty key.
/// </summary>
public sealed class SecureLickKeyProvider : ILickKeyProvider
{
    private const string StorageKey = "korenet.lick.hmac";

    public async Task<string?> GetKeyAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            return await SecureStorage.GetAsync(StorageKey).WaitAsync(cancellationToken);
        }
        catch
        {
            return null;
        }
    }

    /// <summary>Called by the enrolment flow after server-side key issuance.</summary>
    public static Task ProvisionAsync(string key) => SecureStorage.SetAsync(StorageKey, key);

    public static void Revoke() => SecureStorage.Remove(StorageKey);
}

public static class IdempotencyStore
{
    /// <summary>
    /// Durable idempotency provider: keys persisted in SecureStorage so they
    /// survive process death mid-submission (§59). Cache layer prevents
    /// repeated keystore reads.
    /// </summary>
    public static IdempotencyKeyProvider Create() => new(
        (key, _) => SecureStorage.GetAsync($"korenet.idem.{key}"),
        (key, value, _) => SecureStorage.SetAsync($"korenet.idem.{key}", value),
        (key, _) => { SecureStorage.Remove($"korenet.idem.{key}"); return Task.CompletedTask; });
}
