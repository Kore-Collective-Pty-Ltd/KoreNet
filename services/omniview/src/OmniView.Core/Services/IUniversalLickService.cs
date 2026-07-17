namespace OmniView.Core.Services;

/// <summary>
/// LICK (Liquidity Infrastructure Cryptographic Keystore) authentication levels.
/// Each level provides different security guarantees and is used for different operation types.
/// </summary>
public enum LickLevel
{
    /// <summary>
    /// Standard LICK - Basic authentication for routine operations.
    /// </summary>
    Standard = 0,

    /// <summary>
    /// Sovereign LICK - Enhanced authentication for sovereign operations.
    /// </summary>
    Sovereign = 1,

    /// <summary>
    /// Universal LICK - Cross-system authentication for universal operations.
    /// </summary>
    Universal = 2,

    /// <summary>
    /// Omniversal LICK - Multi-dimensional authentication for omniversal operations.
    /// </summary>
    Omniversal = 3,

    /// <summary>
    /// Passport LICK - Identity-bound authentication for passport operations.
    /// </summary>
    Passport = 4,

    /// <summary>
    /// Symbolic LICK - Symbolic authentication for symbolic operations.
    /// </summary>
    Symbolic = 5,

    /// <summary>
    /// Infinity LICK - Infinite-scope authentication for infinity operations.
    /// </summary>
    Infinity = 6,

    /// <summary>
    /// Omega LICK - Ultimate authentication for omega operations.
    /// </summary>
    Omega = 7,

    /// <summary>
    /// Omega Infinity LICK - Combined omega and infinity authentication.
    /// </summary>
    OmegaInfinity = 8,

    /// <summary>
    /// Omega Omega LICK - Double omega authentication for critical operations.
    /// </summary>
    OmegaOmega = 9,

    /// <summary>
    /// Omega Ultra LICK - Ultra-level omega authentication.
    /// </summary>
    OmegaUltra = 10,

    /// <summary>
    /// Omega Prime Infinity++ LICK - Maximum security authentication.
    /// </summary>
    OmegaPrimeInfinityPlusPlus = 11,

    /// <summary>
    /// OmniView LICK - Specialized authentication for OmniView visibility operations.
    /// </summary>
    OmniView = 12
}

/// <summary>
/// Result of a LICK signature generation operation.
/// </summary>
public sealed class LickSignatureResult
{
    /// <summary>
    /// Whether the signature was generated successfully.
    /// </summary>
    public bool Success { get; set; }

    /// <summary>
    /// The generated LICK signature (HMAC-SHA256).
    /// </summary>
    public string? Signature { get; set; }

    /// <summary>
    /// The LICK level used for signing.
    /// </summary>
    public LickLevel Level { get; set; }

    /// <summary>
    /// Timestamp when the signature was generated.
    /// </summary>
    public DateTime GeneratedAtUtc { get; set; } = DateTime.UtcNow;

    /// <summary>
    /// Signature expiration time.
    /// </summary>
    public DateTime ExpiresAtUtc { get; set; }

    /// <summary>
    /// Domain for which the signature is valid.
    /// </summary>
    public string? Domain { get; set; }

    /// <summary>
    /// Error message if signature generation failed.
    /// </summary>
    public string? Error { get; set; }
}

/// <summary>
/// Result of a LICK signature validation operation.
/// </summary>
public sealed class LickValidationResult
{
    /// <summary>
    /// Whether the signature is valid.
    /// </summary>
    public bool IsValid { get; set; }

    /// <summary>
    /// The LICK level of the validated signature.
    /// </summary>
    public LickLevel Level { get; set; }

    /// <summary>
    /// Whether the signature has expired.
    /// </summary>
    public bool IsExpired { get; set; }

    /// <summary>
    /// Error message if validation failed.
    /// </summary>
    public string? Error { get; set; }
}

/// <summary>
/// Interface for the Universal LICK (Liquidity Infrastructure Cryptographic Keystore) Service.
/// Provides military-grade authentication using HMAC-SHA256 signatures across multiple security levels.
/// </summary>
public interface IUniversalLickService
{
    /// <summary>
    /// Generates a LICK signature for the given payload at the specified level.
    /// </summary>
    /// <param name="payload">The payload to sign.</param>
    /// <param name="level">The LICK level to use.</param>
    /// <param name="domain">The domain for which the signature is valid.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The signature result.</returns>
    Task<LickSignatureResult> GenerateSignatureAsync(
        string payload,
        LickLevel level,
        string domain = "visibility",
        CancellationToken ct = default);

    /// <summary>
    /// Validates a LICK signature.
    /// </summary>
    /// <param name="payload">The original payload.</param>
    /// <param name="signature">The signature to validate.</param>
    /// <param name="level">The expected LICK level.</param>
    /// <param name="domain">The expected domain.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The validation result.</returns>
    Task<LickValidationResult> ValidateSignatureAsync(
        string payload,
        string signature,
        LickLevel level,
        string domain = "visibility",
        CancellationToken ct = default);

    /// <summary>
    /// Determines the appropriate LICK level for a transaction based on amount and type.
    /// </summary>
    /// <param name="amount">The transaction amount.</param>
    /// <param name="currency">The currency code.</param>
    /// <param name="transactionType">The type of transaction.</param>
    /// <returns>The recommended LICK level.</returns>
    LickLevel DetermineLickLevel(decimal amount, string currency, string transactionType);

    /// <summary>
    /// Gets the display name for a LICK level.
    /// </summary>
    /// <param name="level">The LICK level.</param>
    /// <returns>The display name.</returns>
    string GetLevelDisplayName(LickLevel level);
}
