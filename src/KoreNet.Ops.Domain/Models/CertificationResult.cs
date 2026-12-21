namespace KoreNet.Ops.Domain.Models;

using KoreNet.Ops.Domain.Enums;

public sealed class CertificationResult
{
    public required string ConnectorId { get; init; }
    public required DateTimeOffset EvaluatedAt { get; init; }
    public required List<CertificationCheckResult> Checks { get; init; }

    public bool Passed => Checks.Count > 0 && Checks.TrueForAll(c => c.Passed);

    public List<CertificationCheckResult> FailedChecks =>
        Checks.Where(c => !c.Passed).ToList();
}

public sealed class CertificationCheckResult
{
    public required CertificationCheckType CheckType { get; init; }
    public required bool Passed { get; init; }
    public required string Details { get; init; }
    public DateTimeOffset EvaluatedAt { get; init; } = DateTimeOffset.UtcNow;
}
