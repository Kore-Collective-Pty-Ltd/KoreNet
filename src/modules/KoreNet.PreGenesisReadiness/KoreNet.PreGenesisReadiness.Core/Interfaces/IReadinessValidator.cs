using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Interfaces;

/// <summary>
/// Result of a single check within a domain validator.
/// </summary>
/// <remarks>
/// A <see cref="CheckStatus.Passed"/> result that carries no <c>EvidenceJson</c> is downgraded
/// to <see cref="CheckStatus.Skipped"/> on construction. An assertion with nothing behind it is
/// not a pass, and this invariant is enforced here because it was previously left to each
/// validator: 21 of 22 returned hardcoded passes with no data access, producing 33.2M results
/// at 99.81% "Passed" against schemas holding zero rows.
/// </remarks>
public sealed record CheckResult(
    string CheckName,
    string EntityReference,
    CheckStatus Status,
    string StatusDetail,
    bool IsGenesisBlocker,
    string? EvidenceJson = null)
{
    public CheckStatus Status { get; init; } = RequireEvidenceToPass(Status, EvidenceJson);

    /// <summary>True when the result is backed by recorded evidence.</summary>
    public bool IsEvidenced => !string.IsNullOrWhiteSpace(EvidenceJson);

    private static CheckStatus RequireEvidenceToPass(CheckStatus status, string? evidenceJson) =>
        status == CheckStatus.Passed && string.IsNullOrWhiteSpace(evidenceJson)
            ? CheckStatus.Skipped
            : status;
}

/// <summary>
/// Result of validating an entire readiness domain.
/// </summary>
public sealed record DomainValidationResult(
    ReadinessDomain Domain,
    ReadinessClassification Classification,
    IReadOnlyList<CheckResult> Checks,
    decimal Score);

/// <summary>
/// Interface for all readiness domain validators.
/// Each domain (Sections 2-21) implements this interface.
/// </summary>
public interface IReadinessValidator
{
    ReadinessDomain Domain { get; }
    int Order { get; }
    Task<DomainValidationResult> ValidateAsync(Guid tenantId, Guid runId, CancellationToken ct = default);
}
