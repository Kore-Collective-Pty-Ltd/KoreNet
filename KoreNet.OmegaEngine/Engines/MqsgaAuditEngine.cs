namespace KoreNet.OmegaEngine.Engines;

/// <summary>
/// MQSGA — Master Quantum Sovereign Global Audit: the independent-assurance
/// engine (directive §11, C16).
/// </summary>
/// <remarks>
/// Independence is enforced structurally: the audit refuses to issue a verdict
/// where auditor identity equals implementer identity, and a PASS verdict
/// requires every mandatory dimension to carry valid evidence. The audit signs
/// its own verdict — an audit that cannot be attributed is not an audit.
/// </remarks>
public sealed class MqsgaAuditEngine
{
    public enum AuditVerdict { Pass, Fail, InsufficientEvidence, IndependenceViolation }

    public sealed record AuditSubject(
        string SubjectId,
        string ImplementedBy,
        IReadOnlyDictionary<string, bool> DimensionEvidence); // dimension -> evidence-valid

    public sealed record AuditReport(
        string SubjectId,
        AuditVerdict Verdict,
        string Auditor,
        IReadOnlyList<string> FailedDimensions,
        IReadOnlyList<string> Findings,
        DateTimeOffset IssuedAt,
        string ReportDigest);

    /// <summary>The mandatory dimension set an MQSGA audit requires evidence for.</summary>
    private static readonly string[] MandatoryDimensions =
    [
        "IMPLEMENTATION", "INTEGRATION", "SECURITY", "FUNCTIONAL",
        "PRODUCTION_RUNTIME", "RESILIENCE", "OPERATIONAL_READINESS",
    ];

    /// <summary>Independently evaluate a subject. Fail closed on independence.</summary>
    public AuditReport Audit(
        AuditSubject subject,
        string auditor,
        DateTimeOffset issuedAt,
        Func<string, string> digest)
    {
        var findings = new List<string>();

        if (string.Equals(auditor, subject.ImplementedBy, StringComparison.Ordinal))
        {
            findings.Add("auditor identity equals implementer — independence violated");
            var failDigest = digest($"{subject.SubjectId}|{auditor}|INDEPENDENCE_VIOLATION|{issuedAt:O}");
            return new AuditReport(subject.SubjectId, AuditVerdict.IndependenceViolation,
                auditor, [.. MandatoryDimensions], findings, issuedAt, failDigest);
        }

        if (subject.DimensionEvidence.Count == 0)
        {
            findings.Add("no evidence submitted — an audit over nothing proves nothing");
            var ieDigest = digest($"{subject.SubjectId}|{auditor}|INSUFFICIENT|{issuedAt:O}");
            return new AuditReport(subject.SubjectId, AuditVerdict.InsufficientEvidence,
                auditor, [.. MandatoryDimensions], findings, issuedAt, ieDigest);
        }

        var failedDims = MandatoryDimensions
            .Where(d => !subject.DimensionEvidence.TryGetValue(d, out var ok) || !ok)
            .ToList();

        var verdict = failedDims.Count == 0 ? AuditVerdict.Pass : AuditVerdict.Fail;
        if (failedDims.Count > 0)
        {
            findings.Add($"mandatory dimensions without valid evidence: {string.Join(",", failedDims)}");
        }

        var reportDigest = digest(
            $"{subject.SubjectId}|{auditor}|{verdict}|{string.Join(",", failedDims)}|{issuedAt:O}");
        return new AuditReport(subject.SubjectId, verdict, auditor,
            failedDims, findings, issuedAt, reportDigest);
    }
}
