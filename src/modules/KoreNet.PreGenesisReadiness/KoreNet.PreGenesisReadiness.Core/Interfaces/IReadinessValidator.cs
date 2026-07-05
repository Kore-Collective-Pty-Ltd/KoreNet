using KoreNet.PreGenesisReadiness.Core.Enums;

namespace KoreNet.PreGenesisReadiness.Core.Interfaces;

/// <summary>
/// Result of a single check within a domain validator.
/// </summary>
public sealed record CheckResult(
    string CheckName,
    string EntityReference,
    CheckStatus Status,
    string StatusDetail,
    bool IsGenesisBlocker,
    string? EvidenceJson = null);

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
