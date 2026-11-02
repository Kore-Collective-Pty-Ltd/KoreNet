using System.Text.Json;
using KoreNet.AzureSql.Entities.Omega;
using Microsoft.EntityFrameworkCore;
using Ev = KoreNet.AzureSql.Entities.Evidence;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// Ingests a capability's self-verification probe into the certification
/// store: one TEST_RESULT evidence item committed to the probe's digest, the
/// C01 (implementation) and C09 (functional) assessments the probe covers,
/// then a full engine re-derivation. Shared by the gRPC boundary and the
/// continuous-certification worker so both ingest identically (directive §7).
/// </summary>
/// <remarks>
/// A probe proves the implementation executes its own invariants — nothing
/// more. The evidence it writes is INTERNAL_GENERATED with scope "self-probe",
/// so it can feed C01/C09 and gate G1/G4 but can never stand in for
/// deployment, runtime or independent-assurance evidence.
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

        _db.OmegaEvidenceItems.Add(new OmegaEvidenceItem
        {
            CapabilityPk = capability.CapabilityPk,
            EvidenceType = OmegaEvidenceType.TestResult,
            Dimension = OmegaDimension.FunctionalTesting,
            Provenance = Ev.EvidenceProvenance.InternalGenerated,
            Sha256 = digest,
            Uri = $"omega-engine://probe/{capability.CapabilityId}",
            Scope = "self-probe",
            Producer = probe.Producer,
            Valid = true,
            RetentionPolicy = "OMEGA_CERTIFICATION_V1",
            IssuedAt = probe.IssuedAt,
            RecordedAt = now,
            CorrelationId = probe.CorrelationId,
            Detail = JsonSerializer.Serialize(new
            {
                operational = probe.Operational,
                data_points = probe.DataPoints,
                findings = probe.Findings,
            }),
        });

        var outcome = probe.Operational ? OmegaOutcome.Pass : OmegaOutcome.Fail;
        var detail = probe.Operational
            ? "self-verification probe passed"
            : $"self-verification probe failed: {string.Join("; ", probe.Findings)}";

        var existing = await _db.OmegaDimensionAssessments
            .Where(a => a.CapabilityPk == capability.CapabilityPk
                        && (a.Dimension == OmegaDimension.ImplementationCompleteness
                            || a.Dimension == OmegaDimension.FunctionalTesting))
            .ToListAsync(ct);

        UpsertAssessment(existing, capability, OmegaDimension.ImplementationCompleteness,
            outcome, digest, probe.Producer, now, probe.CorrelationId, detail);
        UpsertAssessment(existing, capability, OmegaDimension.FunctionalTesting,
            outcome, digest, probe.Producer, now, probe.CorrelationId, detail);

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
