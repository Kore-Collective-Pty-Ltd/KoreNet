namespace KoreNet.Teams.Services;

/// <summary>
/// Anti-replay nonce store for Adaptive Card tokens. Implementations persist
/// hashed nonces in the shared Fabric SQL store (schema "teams").
/// </summary>
public interface ITeamsCardNonceStore
{
    /// <summary>Atomically records the nonce if unseen; returns false when already used or expired.</summary>
    bool TryConsume(string nonce, DateTimeOffset expiresAt);

    /// <summary>Returns true when the nonce has been recorded and is not expired.</summary>
    bool Contains(string nonce);

    /// <summary>Deletes expired nonce rows; returns the number of rows removed.</summary>
    Task<int> CleanupAsync(CancellationToken cancellationToken);
}
