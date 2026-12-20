using System.Text.Json;
using KoreNet.AzureSql.Entities.Omega;
using Microsoft.EntityFrameworkCore;
using Ev = KoreNet.AzureSql.Entities.Evidence;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// Machine identity and evidence-linkage rules for continuous capability
/// self-probes.
/// </summary>
/// <remarks>
/// A probe proves the implementation executes its own invariants — nothing
/// more. The evidence it writes is INTERNAL_GENERATED with scope "self-probe";
/// it remains visible in C01/C09, the quality score and the matrix, but the
/// certification engine does not treat it as gate-eligible evidence. Probe
/// rows are machine-marked by the reserved omega-engine: producer prefix and
/// the self-verification detail prefix so later externally evidenced
/// assessments are not silently overwritten by the continuous probe loop.
/// </remarks>
internal static class OmegaSelfProbe
{
    public const string EvidenceScope = "self-probe";
    public const string ProducerPrefix = "omega-engine:";
    public const string DetailPrefix = "self-verification probe";

    /// <summary>Assessment identity used for probe-written rows.</summary>
    public static string AssessmentProducer(string producer) =>
        producer.StartsWith(ProducerPrefix, StringComparison.Ordinal)
            ? producer
            : ProducerPrefix + producer;

    /// <summary>
    /// Whether an assessment row is owned by the probe bridge. The detail
    /// prefix also recognises rows ingested before the producer prefix was
    /// normalised at the boundary.
    /// </summary>
    public static bool IsProbeAssessment(OmegaDimensionAssessment assessment) =>
        assessment.EvaluatedBy.StartsWith(ProducerPrefix, StringComparison.Ordinal)
        || assessment.Detail?.StartsWith(DetailPrefix, StringComparison.Ordinal) == true;

    /// <summary>Whether an evidence item is continuous self-probe evidence.</summary>
    public static bool IsProbeEvidence(OmegaEvidenceItem evidence) =>
        string.Equals(evidence.Scope, EvidenceScope, StringComparison.Ordinal)
        && evidence.Provenance == Ev.EvidenceProvenance.InternalGenerated;

    /// <summary>
    /// Whether a PASS is backed only by the self-probe bridge. Probe ingestion
    /// commits to one evidence item per covered dimension per run, so the
    /// direct digest and the canonical singleton root both identify that
    /// linkage for legacy rows without a schema change. The reserved
    /// producer/detail marker is the primary machine contract; the digest
    /// checks keep legacy and externally relayed probe rows honest.
    /// </summary>
    public static bool IsSelfProbeOnlyAssessment(
        OmegaDimensionAssessment assessment,
        IReadOnlyList<OmegaEvidenceItem> validEvidence)
    {
        if (IsProbeAssessment(assessment))
        {
            return true;
        }

        if (assessment.EvidenceRootSha256 is not { } root)
        {
            return false;
        }

        // F04 intake commits a dimension PASS to the recomputed root over all
        // valid evidence tagged to that dimension plus capability-wide evidence.
        // Recompute that same set here: if every contributing item is a
        // self-probe, the root is self-probe-only even when multiple probe runs
        // are folded into it. This closes the direct-intake bypass without any
        // schema change or root-subset guessing.
        var dimensionEvidence = validEvidence
            .Where(e => e.Dimension == assessment.Dimension || e.Dimension is null)
            .ToList();
        if (dimensionEvidence.Count > 0
            && dimensionEvidence.All(IsProbeEvidence)
            && OmegaEvidenceRoot.Compute(dimensionEvidence.Select(e => e.Sha256)) == root)
        {
            return true;
        }

        return validEvidence.Any(e => IsProbeEvidence(e)
            && (string.Equals(e.Sha256, root, StringComparison.OrdinalIgnoreCase)
                || OmegaEvidenceRoot.Compute([e.Sha256]) == root));
    }
}

/// <summary>
/// Ingests a capability's self-verification probe into the certification
/// store: TEST_RESULT evidence committed to the probe's digest, the C01
/// (implementation) and C09 (functional) probe assessments the probe covers,
/// then a full engine re-derivation. Shared by the gRPC boundary and the
/// continuous-certification worker so both ingest identically (directive §7).
/// </summary>
/// <remarks>
/// Probe assessments are operational health signals, not certification-grade
/// implementation or functional-test evidence. They remain visible in the
/// dimension count and quality score, but the engine excludes them from gate
/// satisfaction; externally evidenced assessments take precedence and are not
/// overwritten by later probe sweeps.
/// </remarks>
public sealed class OmegaProbeIngestion
{
    private readonly KoreNetSqlDbContext _db;

    public OmegaProbeIngestion(KoreNetSqlDbContext db) => _db = db;

    /// <summary>Transport-neutral probe payload (mirrors OmegaCapabilityProbe on the wire).</summary>
    public sealed record ProbeInput(
        bool Operational,
        IReadOnlyDictionary<string, string> DataPoints,
        IReadOnlyList<string> Findings,
        string EvidenceDigest,
        string Producer,
        DateTimeOffset IssuedAt,
        string CorrelationId);

    /// <summary>
    /// Persist the probe evidence, upsert the C01/C09 assessments, evaluate,
    /// and emit an audit event. Saves once at the end.
    /// </summary>
    public async Task<OmegaEvaluationRunner.OmegaEvaluationOutcome> IngestAsync(
        OmegaCapability capability,
        ProbeInput probe,
        DateTimeOffset now,
        CancellationToken ct,
        TimeSpan? nextEvaluationIn = null)
    {
        var digest = probe.EvidenceDigest.ToLowerInvariant();

        // F04: certification roots now recompute per dimension over
        // dimension-tagged evidence, so the probe writes ONE ROW PER COVERED
        // DIMENSION (C01 implementation, C09 functional) — the same digest,
        // honestly tagged — rather than a single C09 row. A lone C09 row would
        // leave C01's PASS committing to evidence that, dimensionally, does
        // not exist, and the recomputed root would (correctly) reject it.
        var probeDetail = JsonSerializer.Serialize(new
        {
            operational = probe.Operational,
            data_points = probe.DataPoints,
            findings = probe.Findings,
        });
        var coveredDimensions = new[]
        {
            OmegaDimension.ImplementationCompleteness,
            OmegaDimension.FunctionalTesting,
        };
        foreach (var evidenceDim in coveredDimensions)
        {
            _db.OmegaEvidenceItems.Add(new OmegaEvidenceItem
            {
                CapabilityPk = capability.CapabilityPk,
                EvidenceType = OmegaEvidenceType.TestResult,
                Dimension = evidenceDim,
                Provenance = Ev.EvidenceProvenance.InternalGenerated,
                Sha256 = digest,
                Uri = $"omega-engine://probe/{capability.CapabilityId}",
                Scope = OmegaSelfProbe.EvidenceScope,
                Producer = probe.Producer,
                Valid = true,
                RetentionPolicy = "OMEGA_CERTIFICATION_V1",
                IssuedAt = probe.IssuedAt,
                ExpiresAt = OmegaEvidenceRetention.Resolve(
                    OmegaEvidenceType.TestResult, OmegaSelfProbe.EvidenceScope,
                    Ev.EvidenceProvenance.InternalGenerated, probe.IssuedAt, null),
                RecordedAt = now,
                CorrelationId = probe.CorrelationId,
                Detail = probeDetail,
            });
        }

        var outcome = probe.Operational ? OmegaOutcome.Pass : OmegaOutcome.Fail;
        var detail = probe.Operational
            ? "self-verification probe passed"
            : $"self-verification probe failed: {string.Join("; ", probe.Findings)}";

        var existing = await _db.OmegaDimensionAssessments
            .Where(a => a.CapabilityPk == capability.CapabilityPk
                        && (a.Dimension == OmegaDimension.ImplementationCompleteness
                            || a.Dimension == OmegaDimension.FunctionalTesting))
            .ToListAsync(ct);

        var assessmentProducer = OmegaSelfProbe.AssessmentProducer(probe.Producer);
        foreach (var dim in coveredDimensions)
        {
            // The committed root is the recomputed root over the dimension's
            // valid, unexpired evidence — the exact rule RecordOmegaAssessment
            // enforces at the boundary (dimension-tagged plus capability-wide
            // evidence) — so a probe-written PASS is consistent with what the
            // intake path and the MQSGA recompute derive. The rows written
            // above are not yet saved, so the new probe digest is folded in
            // explicitly, once for its own dimension.
            var digests = await _db.OmegaEvidenceItems
                .Where(e => e.CapabilityPk == capability.CapabilityPk && e.Valid
                            && (e.ExpiresAt == null || e.ExpiresAt > now)
                            && (e.Dimension == dim || e.Dimension == null))
                .Select(e => e.Sha256)
                .ToListAsync(ct);
            digests.Add(digest);
            var root = OmegaEvidenceRoot.Compute(digests)
                       ?? throw new InvalidOperationException(
                           "probe evidence produced no root — cannot commit an assessment");

            UpsertAssessment(existing, capability, dim,
                outcome, root, assessmentProducer, now, probe.CorrelationId, detail);
        }

        await ReconcileProbeDriftAsync(capability, probe, now, ct);

        await _db.SaveChangesAsync(ct);

        var runner = new OmegaEvaluationRunner(_db);
        var result = await runner.EvaluateAsync(
            capability, probe.Producer, probe.CorrelationId, now, ct,
            nextEvaluationIn: nextEvaluationIn);

        await runner.EmitAuditAsync(
            "OMEGA_PROBE_INGESTED", "omega_capability", capability.CapabilityId,
            probe.Operational ? "PROBE_PASS" : "PROBE_FAIL",
            probe.Producer, probe.CorrelationId, ct);

        return result;
    }

    /// <summary>
    /// Keep probe failure noisy even when externally owned C01/C09 rows are
    /// left untouched. A failure opens one deduplicated HIGH runtime-failure
    /// drift signal; the next passing probe resolves that signal because the
    /// probe itself is the evidence that the synthetic invariant is healthy
    /// again. The signal is operational noise, not gate-eligible evidence.
    /// </summary>
    private async Task ReconcileProbeDriftAsync(
        OmegaCapability capability,
        ProbeInput probe,
        DateTimeOffset now,
        CancellationToken ct)
    {
        var source = $"self-probe:{capability.CapabilityId}";
        var open = await _db.OmegaDriftSignals
            .Where(d => d.CapabilityPk == capability.CapabilityPk
                        && d.SignalType == OmegaDriftType.RuntimeFailure
                        && d.Source == source
                        && d.ResolvedAt == null)
            .ToListAsync(ct);

        if (!probe.Operational)
        {
            if (open.Count == 0)
            {
                _db.OmegaDriftSignals.Add(new OmegaDriftSignal
                {
                    CapabilityPk = capability.CapabilityPk,
                    SignalType = OmegaDriftType.RuntimeFailure,
                    Severity = "HIGH",
                    Source = source,
                    DetectedAt = now,
                    CorrelationId = probe.CorrelationId,
                    Detail = $"self-verification probe failed: {string.Join("; ", probe.Findings)}",
                });
            }
            return;
        }

        foreach (var drift in open)
        {
            drift.ResolvedAt = now;
            drift.Resolution = "self-verification probe passed";
        }
    }

    private void UpsertAssessment(
        List<OmegaDimensionAssessment> existing,
        OmegaCapability capability,
        string dimension,
        string outcome,
        string evidenceRoot,
        string evaluatedBy,
        DateTimeOffset now,
        string correlationId,
        string detail)
    {
        var row = existing.FirstOrDefault(a => a.Dimension == dimension);

        // The table holds one current assessment per dimension. A probe may
        // maintain rows it created, but it must not overwrite externally
        // evidenced C01/C09 assessments on every worker sweep — doing so would
        // erase the real evidence this bridge is meant to defer to. A failing
        // probe still creates noise through the drift path below.
        if (row is not null && !OmegaSelfProbe.IsProbeAssessment(row))
        {
            return;
        }

        if (row is null)
        {
            row = new OmegaDimensionAssessment
            {
                CapabilityPk = capability.CapabilityPk,
                Dimension = dimension,
            };
            _db.OmegaDimensionAssessments.Add(row);
        }

        row.Outcome = outcome;
        // A FAIL stands on the same committed digest — the probe ran; its
        // result was failure. The PASS-only root constraint is respected:
        // FAIL rows carry the root for provenance, not as a claim.
        row.EvidenceRootSha256 = evidenceRoot;
        row.EvaluatedBy = evaluatedBy;
        row.EvaluatedAt = now;
        row.CorrelationId = correlationId;
        row.Detail = detail;
    }
}
