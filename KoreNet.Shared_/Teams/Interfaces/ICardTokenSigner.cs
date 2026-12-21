using KoreNet.Shared.Teams.DTOs;

namespace KoreNet.Shared.Teams.Interfaces;

/// <summary>
/// Interface for Adaptive Card token signing and verification.
/// Provides anti-spoof protection for card submissions.
/// </summary>
public interface ICardTokenSigner
{
    /// <summary>
    /// Creates a signed card token.
    /// </summary>
    /// <param name="caseId">Case ID</param>
    /// <param name="action">Action type (trace, escalate, approve, reject, execute)</param>
    /// <param name="correlationId">Correlation ID</param>
    /// <param name="ttlSeconds">Token time-to-live in seconds (null for default)</param>
    /// <returns>Signed token string</returns>
    string CreateToken(
        Guid caseId,
        string action,
        Guid correlationId,
        int? ttlSeconds = null);

    /// <summary>
    /// Creates a signed card token with custom payload.
    /// </summary>
    /// <param name="payload">Token payload</param>
    /// <returns>Signed token string</returns>
    string CreateToken(CardTokenPayload payload);

    string CreateApprovalToken(TeamsApprovalDto approval);

    CardTokenVerificationResponse VerifyApprovalToken(
        string token, TeamsApprovalDto approval, Guid authenticatedActorId);

    /// <summary>
    /// Verifies a card token.
    /// </summary>
    /// <param name="token">Token to verify</param>
    /// <param name="expectedCaseId">Expected case ID</param>
    /// <param name="expectedAction">Expected action</param>
    /// <returns>Verification response</returns>
    CardTokenVerificationResponse VerifyToken(
        string token,
        Guid expectedCaseId,
        string expectedAction);

    /// <summary>
    /// Verifies a card token without action validation.
    /// </summary>
    /// <param name="token">Token to verify</param>
    /// <returns>Verification response with payload</returns>
    CardTokenVerificationResponse VerifyToken(string token);

    /// <summary>
    /// Checks if a nonce has been used (replay protection).
    /// </summary>
    /// <param name="nonce">Nonce to check</param>
    /// <returns>True if nonce has been used</returns>
    Task<bool> IsNonceUsedAsync(string nonce);

    /// <summary>
    /// Marks a nonce as used.
    /// </summary>
    /// <param name="nonce">Nonce to mark</param>
    /// <param name="expirationTime">When the nonce record can be cleaned up</param>
    Task MarkNonceUsedAsync(string nonce, DateTimeOffset expirationTime);

    /// <summary>
    /// Cleans up expired nonce records.
    /// </summary>
    /// <param name="cancellationToken">Cancellation token</param>
    /// <returns>Number of records cleaned up</returns>
    Task<int> CleanupExpiredNoncesAsync(CancellationToken cancellationToken = default);

    /// <summary>
    /// Generates a cryptographically secure nonce.
    /// </summary>
    /// <returns>Nonce string</returns>
    string GenerateNonce();

    /// <summary>
    /// Validates a card token asynchronously.
    /// </summary>
    /// <param name="token">Token to validate</param>
    /// <returns>Validation result with IsValid and Error properties</returns>
    Task<CardTokenValidationResult> ValidateTokenAsync(string token);

    /// <summary>
    /// Generates a signed card token asynchronously.
    /// </summary>
    /// <param name="caseId">Case ID</param>
    /// <param name="action">Action type</param>
    /// <param name="correlationId">Correlation ID</param>
    /// <returns>Signed token string</returns>
    Task<string> GenerateTokenAsync(Guid caseId, string action, Guid correlationId);
}

/// <summary>
/// Result of card token validation.
/// </summary>
public sealed class CardTokenValidationResult
{
    /// <summary>
    /// Whether the token is valid.
    /// </summary>
    public bool IsValid { get; set; }

    /// <summary>
    /// Error message if validation failed.
    /// </summary>
    public string? Error { get; set; }

    /// <summary>
    /// Creates a successful validation result.
    /// </summary>
    public static CardTokenValidationResult Success() => new() { IsValid = true };

    /// <summary>
    /// Creates a failed validation result.
    /// </summary>
    public static CardTokenValidationResult Failure(string error) => new() { IsValid = false, Error = error };
}
