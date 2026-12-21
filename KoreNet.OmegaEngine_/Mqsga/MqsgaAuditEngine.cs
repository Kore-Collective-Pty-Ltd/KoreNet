using KoreNet.OmegaEngine.Harmonic;

namespace KoreNet.OmegaEngine.Mqsga;

/// <summary>§34 audit kinds.</summary>
public enum MqsgaAuditKind
{
    Continuous,
    Scheduled,
    EventTriggered,
    OnDemand,
    PreDeployment,
    PostDeployment,
    Transaction,
    Institutional,
    Jurisdiction,
    Global,
}

/// <summary>Verdict on a single audit gate.</summary>
public enum GateVerdict { Pass, Fail, NotRun }

/// <summary>
/// §33/45: audit completion is separate from control success. An audit can be
/// COMPLETE with failing controls — conflating the two is exactly the
/// dishonesty MQSGA exists to catch.
/// </summary>
public enum MqsgaOutcome { ControlsVerified, ControlsFailed, AuditIncomplete }

/// <summary>The sixteen certification gates (certification/OMEGA_CERTIFICATION.md).</summary>
public static class MqsgaGates
{
    public static readonly IReadOnlyList<string> All =
    [
        "BUILD", "UNIT", "INTEGRATION", "SECURITY", "CRYPTO", "POLICY",
        "AUTHORIZATION", "RECONCILIATION", "FAILURE", "CHAOS", "RECOVERY",
        "SBOM", "CONTAINER_SCAN", "DEPLOYMENT", "POST_DEPLOYMENT", "AUDIT",
    ];
}

public sealed record MqsgaGateResult(
    string Gate,
    GateVerdict Verdict,
    IReadOnlyList<string> EvidenceRefs,
    IReadOnlyList<string> Findings);

public sealed record MqsgaSubject(
    string SubjectId,
    string OwnerIdentity,
    IReadOnlyList<string> SignerIdentities);

public sealed record MqsgaAuditor(
    string AuditorIdentity,
    IReadOnlyList<string> Permissions);

public sealed record MqsgaAuditReport(
    string AuditId,
    MqsgaAuditKind Kind,
    string SubjectId,
    string AuditorIdentity,
    IReadOnlyList<MqsgaGateResult> Gates,
    IReadOnlyList<string> Exceptions,
    IReadOnlyList<string> Limitations,
    DateTimeOffset StartedAt,
    DateTimeOffset CompletedAt,
    bool AuditComplete,
    MqsgaOutcome Outcome,
    HarmonicSeal AuditSeal);

/// <summary>
/// §33–36 MQSGA audit engine. Evaluates gate evidence into a verdict per gate,
/// enforces auditor independence from the audited subject (an audit signed by
/// its own subject is refused, not flagged — §36), and commits every report to
/// a harmonic audit seal (§35). The engine reports evidence; it never upgrades
/// a NotRun gate and never softens a Fail.
/// </summary>
public sealed class MqsgaAuditEngine
{
    private readonly HarmonicSealService _seals = new();

    /// <summary>
    /// §36 independence: the auditor's identity must be disjoint from the
    /// subject's owner and signer identities, and the auditor must carry an
    /// explicit "audit" permission — independence is structural, not asserted.
    /// </summary>
    public static void RequireIndependent(MqsgaSubject subject, MqsgaAuditor auditor)
    {
        if (string.Equals(subject.OwnerIdentity, auditor.AuditorIdentity, StringComparison.OrdinalIgnoreCase)
            || subject.SignerIdentities.Any(s => string.Equals(s, auditor.AuditorIdentity, StringComparison.OrdinalIgnoreCase)))
            throw new InvalidOperationException(
                $"auditor '{auditor.AuditorIdentity}' is not independent of subject '{subject.SubjectId}'");
        if (!auditor.Permissions.Contains("audit", StringComparer.OrdinalIgnoreCase))
            throw new InvalidOperationException(
                $"auditor '{auditor.AuditorIdentity}' lacks audit permission");
    }

    private static bool HasGateEvidence(MqsgaGateResult gate) =>
        gate.EvidenceRefs != null && gate.EvidenceRefs.Any(
            reference => !string.IsNullOrWhiteSpace(reference)
                && !string.Equals(reference.Trim(), "not-measured", StringComparison.OrdinalIgnoreCase)
                && !string.Equals(reference.Trim(), "no-evidence", StringComparison.OrdinalIgnoreCase));

    public MqsgaAuditReport RunAudit(
        MqsgaAuditKind kind,
        MqsgaSubject subject,
        MqsgaAuditor auditor,
        IReadOnlyList<MqsgaGateResult> gates,
        IReadOnlyList<string> exceptions,
        IReadOnlyList<string> limitations,
        DateTimeOffset startedAt,
        DateTimeOffset completedAt)
    {
        RequireIndependent(subject, auditor);

        var known = MqsgaGates.All.ToHashSet(StringComparer.Ordinal);
        var unknown = gates.Where(g => !known.Contains(g.Gate)).Select(g => g.Gate).ToList();
        if (unknown.Count > 0)
            throw new InvalidOperationException($"unknown audit gates: {string.Join(", ", unknown)}");
        var duplicates = gates.GroupBy(g => g.Gate, StringComparer.Ordinal)
            .Where(g => g.Count() > 1).Select(g => g.Key).ToList();
        if (duplicates.Count > 0)
            throw new InvalidOperationException($"duplicate audit gates: {string.Join(", ", duplicates)}");

        // Absent controls remain NotRun. A PASS without even a non-placeholder
        // evidence reference is *failed*, never ControlsVerified. A reference
        // is still only a claim until an independent verifier checks provenance.
        var normalized = MqsgaGates.All.Select(g =>
        {
            var input = gates.FirstOrDefault(x => x.Gate == g)
                ?? new MqsgaGateResult(g, GateVerdict.NotRun, [], []);
            return input.Verdict == GateVerdict.Pass && !HasGateEvidence(input)
                ? input with {
                    Verdict = GateVerdict.Fail,
                    Findings = (input.Findings ?? []).Concat(
                        ["PASS rejected: no traceable evidence reference"]).ToList()
                  }
                : input;
        }).ToList();

        var complete = normalized.All(g => g.Verdict != GateVerdict.NotRun);
        var anyFail = normalized.Any(g => g.Verdict == GateVerdict.Fail);
        var outcome = anyFail
            ? MqsgaOutcome.ControlsFailed
            : complete ? MqsgaOutcome.ControlsVerified : MqsgaOutcome.AuditIncomplete;

        var seal = _seals.Create(
            SealTier.H5_InstitutionalHarmonic,
            evidence: normalized.SelectMany(g => g.EvidenceRefs).DefaultIfEmpty("no-evidence"),
            ledgerEntries: normalized.Select(g => $"{g.Gate}:{g.Verdict}"),
            dependencies: [subject.SubjectId],
            policyCommitment: $"mqsga:{kind}",
            authorityCommitment: auditor.AuditorIdentity,
            signatures: [auditor.AuditorIdentity],
            scope: $"audit:{subject.SubjectId}:{kind}",
            limitations: limitations,
            previousSealId: null,
            timestamp: completedAt);

        return new MqsgaAuditReport(
            AuditId: $"mqsga-{Guid.NewGuid():N}",
            Kind: kind,
            SubjectId: subject.SubjectId,
            AuditorIdentity: auditor.AuditorIdentity,
            Gates: normalized,
            Exceptions: exceptions,
            Limitations: limitations,
            StartedAt: startedAt,
            CompletedAt: completedAt,
            AuditComplete: complete,
            Outcome: outcome,
            AuditSeal: seal);
    }

    /// <summary>
    /// True only when the report satisfies the MQSGA criterion: the audit ran
    /// to completion AND every control passed. An incomplete audit or any
    /// failed gate does not satisfy — never has, never will.
    /// </summary>
    public static bool IsSatisfying(MqsgaAuditReport report) =>
        report.AuditComplete
        && report.Outcome == MqsgaOutcome.ControlsVerified
        && report.Gates.Select(g => g.Gate).SequenceEqual(MqsgaGates.All)
        && report.Gates.All(g => g.Verdict == GateVerdict.Pass && HasGateEvidence(g));

    /// <summary>
    /// Verifies a report's audit seal binds to its content: the seal's roots
    /// must recompute from the report's gate verdicts and evidence, and the
    /// seal's own commitment must verify. A report whose gates or evidence
    /// were altered after sealing fails — the seal commits to content, not
    /// to the act of sealing.
    /// </summary>
    public bool VerifySeal(MqsgaAuditReport report)
    {
        // The seal binds gate evidence and verdicts, but the outcome/complete
        // fields must be checked against those sealed gates too. Otherwise an
        // attacker could flip ControlsFailed -> ControlsVerified without
        // changing the seal. Reject that inconsistent record fail-closed.
        if (!report.Gates.Select(g => g.Gate).SequenceEqual(MqsgaGates.All))
            return false;
        if (report.Gates.Any(g => g.Verdict == GateVerdict.Pass && !HasGateEvidence(g)))
            return false;
        var expectedComplete = report.Gates.All(g => g.Verdict != GateVerdict.NotRun);
        var expectedOutcome = report.Gates.Any(g => g.Verdict == GateVerdict.Fail)
            ? MqsgaOutcome.ControlsFailed
            : expectedComplete ? MqsgaOutcome.ControlsVerified : MqsgaOutcome.AuditIncomplete;
        if (report.AuditComplete != expectedComplete || report.Outcome != expectedOutcome)
            return false;

        var seal = report.AuditSeal;
        return _seals.Verify(seal)
               && seal.LedgerRoot == HarmonicSealService.Root(
                   report.Gates.Select(g => $"{g.Gate}:{g.Verdict}"))
               && seal.EvidenceRoot == HarmonicSealService.Root(
                   report.Gates.SelectMany(g => g.EvidenceRefs).DefaultIfEmpty("no-evidence"))
               && seal.DependencyRoot == HarmonicSealService.Root([report.SubjectId])
               && seal.AuthorityCommitment == report.AuditorIdentity
               && seal.Scope == $"audit:{report.SubjectId}:{report.Kind}"
               && seal.Limitations.SequenceEqual(report.Limitations, StringComparer.Ordinal);
    }
}
