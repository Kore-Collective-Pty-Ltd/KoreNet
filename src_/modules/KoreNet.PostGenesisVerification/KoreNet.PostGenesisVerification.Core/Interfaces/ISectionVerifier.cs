using KoreNet.PostGenesisVerification.Core.Enums;

namespace KoreNet.PostGenesisVerification.Core.Interfaces;

/// <summary>
/// Executes verification for a single post-Genesis section.
/// </summary>
public interface ISectionVerifier
{
    VerificationSection Section { get; }
    int Order { get; }
    Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default);
}

/// <summary>
/// Result of executing a single verification section.
/// </summary>
public sealed class SectionVerificationResult
{
    public VerificationSection Section { get; init; }
    public VerificationSectionStatus Status { get; init; }
    public int ChecksPassed { get; init; }
    public int ChecksFailed { get; init; }
    public int ChecksWarning { get; init; }
    public int TotalChecks { get; init; }
    public string? DetailJson { get; init; }
    public string? FindingsJson { get; init; }
}

/// <summary>
/// Shared context for verification — passed to all section verifiers.
/// </summary>
public sealed class VerificationContext
{
    public Guid TenantId { get; init; }
    public Guid RunId { get; init; }
    public string CorrelationId { get; init; } = string.Empty;

    /// <summary>
    /// The Genesis run ID being verified. If null, verifier finds the latest.
    /// </summary>
    public Guid? GenesisRunId { get; init; }
}
