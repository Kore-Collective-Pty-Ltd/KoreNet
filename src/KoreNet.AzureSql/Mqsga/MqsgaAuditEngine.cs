using System.Text.Json;
using KoreNet.AzureSql.Entities.Mqsga;
using KoreNet.AzureSql.Entities.Omega;
using KoreNet.AzureSql.Omega;

namespace KoreNet.AzureSql.Mqsga;

/// <summary>
/// The Master Quantum Sovereign Global Audit's verdict derivation
/// (directive §11).
/// </summary>
/// <remarks>
/// MQSGA reaches its own conclusion over the same recorded state the
/// certification engine used — evidence, assessments, reviews and findings —
/// rather than trusting the engine's answer. An attestation is issued only
/// over this derivation, and its signer can never be the implementer.
/// </remarks>
public static class MqsgaAuditEngine
{
    public sealed record AuditInput(
        OmegaCapability Capability,
        IReadOnlyList<OmegaDimensionAssessment> Assessments,
        IReadOnlyList<OmegaEvidenceItem> ValidEvidence,
        IReadOnlyList<MqsgaEvidenceReview> Reviews,
        IReadOnlyList<MqsgaFinding> OpenFindings);

    public sealed record AuditResult(
        string Verdict,
        string Reason,
        string? EvidenceRootSha256,
        int DimensionsVerified,
        int DimensionsFailed,
        int DimensionsUnverified,
        IReadOnlyList<string> Blockers);

    /// <summary>
    /// Derive the audit verdict. Independence is enforced upstream (the
    /// engagement cannot exist with auditor == implementer); this derives the
    /// conclusion, never assigns it.
    /// </summary>
    public static AuditResult Conclude(AuditInput input, DateTimeOffset now)
    {
        var assessments = input.Assessments
            .Where(a => OmegaDimension.All.Contains(a.Dimension))
            .GroupBy(a => a.Dimension)
            .ToDictionary(g => g.Key, g => g.OrderByDescending(a => a.EvaluatedAt).First());

        var reviewsByEvidence = input.Reviews
            .GroupBy(r => r.EvidencePk)
            .ToDictionary(g => g.Key, g => g.OrderByDescending(r => r.ReviewedAt).First());

        var blockers = new List<string>();
        var verified = 0;
        var failed = 0;
        var unverified = 0;

        // MQSGA verifies the fifteen control dimensions. C16 is the audit
        // itself — the engagement's own output — so it is not graded by the
        // party producing it. Its independence is structural, not self-scored.
        var auditedDimensions = OmegaDimension.All
            .Where(d => d != OmegaDimension.IndependentAudit)
            .ToList();

        foreach (var dim in auditedDimensions)
        {
            // The independent audit does not grade on the engine's gate results.
            // It requires the dimension's own evidence-backed PASS assessment,
            // and every evidence item supporting that dimension to have been
            // reviewed VERIFIED.
            if (!assessments.TryGetValue(dim, out var a)
                || a.Outcome != OmegaOutcome.Pass
                || a.EvidenceRootSha256 is null)
            {
                unverified++;
                continue;
            }

            var dimEvidence = input.ValidEvidence
                .Where(e => e.Dimension == dim)
                .ToList();

            // F04: a PASS over zero dimension-tagged evidence is an asserted
            // pass, not a verified one. Capability-wide evidence supports the
            // intake root, but the audit grades a dimension on evidence that
            // names it — and names the dimension in the blockers when the
            // claim is empty.
            if (dimEvidence.Count == 0)
            {
                unverified++;
                blockers.Add(
                    $"{dim}: PASS assessment is backed by no dimension-tagged evidence");
                continue;
            }

            // F04: the audit does not trust the committed root — it recomputes
            // it over the dimension's current valid evidence (dimension-tagged
            // plus capability-wide, the same rule the intake boundary enforces)
            // and refuses to verify a dimension whose root does not recompute.
            // Evidence added or invalidated after the assessment therefore
            // requires re-assessment: the audit verifies the present, not the past.
            var recomputed = OmegaEvidenceRoot.Compute(
                input.ValidEvidence
                    .Where(e => e.Dimension == dim || e.Dimension is null)
                    .Select(e => e.Sha256));
            if (recomputed is null
                || !string.Equals(recomputed, a.EvidenceRootSha256, StringComparison.Ordinal))
            {
                unverified++;
                blockers.Add(
                    $"{dim}: committed evidence root does not recompute over the " +
                    "dimension's current valid evidence");
                continue;
            }

            var rejected = dimEvidence.Any(e =>
                reviewsByEvidence.TryGetValue(e.EvidencePk, out var r)
                && r.Outcome == MqsgaReviewOutcome.Rejected);
            // Every dimension evidence item must carry a VERIFIED review.
            // Missing reviews — or reviews that concluded INSUFFICIENT — are
            // not verification; only an explicit rejection is a failure.
            var notVerified = dimEvidence.Any(e =>
                !reviewsByEvidence.TryGetValue(e.EvidencePk, out var r)
                || r.Outcome != MqsgaReviewOutcome.Verified);

            if (rejected)
            {
                failed++;
                blockers.Add($"{dim}: reviewed evidence rejected");
                continue;
            }
            if (notVerified)
            {
                unverified++;
                continue;
            }

            verified++;
        }

        var openBlockers = input.OpenFindings
            .Where(f => f.Severity == MqsgaFindingSeverity.Blocker)
            .Select(f => $"{f.SubjectRef}: {f.Title}")
            .ToList();
        blockers.AddRange(openBlockers);

        var evidenceRoot = OmegaEvidenceRoot.Compute(
            input.ValidEvidence.Select(e => e.Sha256));

        string verdict;
        string reason;
        if (blockers.Count > 0)
        {
            verdict = MqsgaVerdict.Adverse;
            reason = $"{blockers.Count} blocking finding(s): {string.Join("; ", blockers.Take(5))}";
        }
        else if (verified == auditedDimensions.Count && failed == 0 && unverified == 0)
        {
            verdict = MqsgaVerdict.Assured;
            reason = "All fifteen control dimensions independently verified over reviewed evidence";
        }
        else if (verified == 0 && failed == 0)
        {
            verdict = MqsgaVerdict.Disclaimed;
            reason = "No dimension could be independently verified — insufficient evidence to conclude";
        }
        else if (unverified > 0 || failed > 0)
        {
            verdict = MqsgaVerdict.Qualified;
            reason = $"{verified}/15 dimensions verified; {failed} failed, {unverified} unverified";
        }
        else
        {
            verdict = MqsgaVerdict.Disclaimed;
            reason = "Insufficient verified coverage to conclude";
        }

        return new AuditResult(verdict, reason, evidenceRoot, verified, failed, unverified, blockers);
    }

    /// <summary>
    /// Canonical JSON audit package — sorted keys so the same package always
    /// digests identically. Commits to: engagement, capability, verdict,
    /// findings, reviewed-evidence digests, evidence root, auditor, timestamp.
    /// </summary>
    public static string CanonicalPackage(
        string engagementId,
        OmegaCapability capability,
        AuditResult result,
        IReadOnlyList<MqsgaEvidenceReview> reviews,
        IReadOnlyList<MqsgaFinding> findings,
        string auditor,
        string? anchorReference,
        DateTimeOffset issuedAt)
    {
        var doc = new SortedDictionary<string, object?>(StringComparer.Ordinal)
        {
            ["anchor"] = anchorReference,
            ["auditor"] = auditor,
            ["capability"] = capability.CapabilityId,
            ["engagement"] = engagementId,
            ["evidenceRoot"] = result.EvidenceRootSha256,
            ["findings"] = findings
                .OrderBy(f => f.FindingPk)
                .Select(f => new SortedDictionary<string, object?>(StringComparer.Ordinal)
                {
                    ["severity"] = f.Severity,
                    ["status"] = f.Status,
                    ["subject"] = f.SubjectRef,
                    ["title"] = f.Title,
                }).ToList(),
            ["issuedAt"] = issuedAt.ToString("O"),
            ["reviews"] = reviews
                .OrderBy(r => r.EvidencePk)
                .Select(r => new SortedDictionary<string, object?>(StringComparer.Ordinal)
                {
                    ["evidencePk"] = r.EvidencePk,
                    ["outcome"] = r.Outcome,
                    ["reviewerSha256"] = r.ReviewerSha256,
                }).ToList(),
            ["scope"] = capability.CertificationScope,
            ["verdict"] = result.Verdict,
            ["version"] = capability.Version,
        };
        return JsonSerializer.Serialize(doc);
    }
}
