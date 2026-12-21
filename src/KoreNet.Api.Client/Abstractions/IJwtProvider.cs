namespace KoreNet.Api.Client.Abstractions;

/// <summary>
/// Retrieves a bearer JWT for KoreNet API write operations.
/// Implementations must source tokens from secure storage (Key Vault, HSM, managed identity exchange).
/// </summary>
public interface IJwtProvider
{
    Task<string> GetBearerTokenAsync(CancellationToken cancellationToken = default);
}
