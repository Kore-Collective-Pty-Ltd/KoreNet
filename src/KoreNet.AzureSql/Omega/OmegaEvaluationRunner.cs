using KoreNet.AzureSql.Entities.Evidence;
using KoreNet.AzureSql.Entities.Omega;
using KoreNet.AzureSql.Services;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// Runs the certification engine over one capability and persists the derived
/// outcome. Shared by the gRPC boundary and the continuous-certification
/// worker so both derive status the same way (directive §2.3, §2.4, §8).
/// </summary>
/// <remarks>
/// Everything this writes is a derivation over recorded state — assessments,
/// evidence, drift and decisions. It never asserts an outcome: a gate row is
/// the engine's conclusion, a status change is recorded as an append-only
/// history row, and a failed requirement becomes a remediation work item.
/// </remarks>
public sealed class OmegaEvaluationRunner
{
    public const string WeightSet = "OMEGA";

    private readonly KoreNetSqlDbContext _db;

    public OmegaEvaluationRunner(KoreNetSqlDbContext db) => _db = db;

    /// <summary>The outcome of a persisted evaluation.</summary>
    public sealed record OmegaEvaluationOutcome(
        string PreviousStatus,
        string DerivedStatus,
        string Reason,
        string? EvidenceRootSha256,
        IReadOnlyList<OmegaCertificationEngine.GateEvaluation> Gates,
        int DimensionsPassing,
        int GatesPassing,
        decimal QualityScore,
        IReadOnlyList<OmegaCertificationEngine.FailedRequirement> FailedRequirements);

    /// <summary>
    /// Idempotent registration of the Omega profiles, the ABIF connector
    /// profiles, the canonical 94-entry capability catalogue and the OMEGA
    /// scorecard weight set (directive §3, §10). Inserts missing identities
    /// only — it never moves a status. The caller saves.
    /// </summary>
    public async Task<int> EnsureSeededAsync(string actor, CancellationToken ct)
    {
        var now = DateTimeOffset.UtcNow;
        var existing = (await _db.OmegaCapabilities
                .Select(c => c.CapabilityId)
                .ToListAsync(ct))
            .ToHashSet(StringComparer.Ordinal);

        var added = 0;
        foreach (var profile in OmegaSeedProfiles.Build()
                     .Concat(OmegaSeedProfiles.BuildAbif())
                     .Concat(OmegaSeedProfiles.BuildCatalogue()))
        {
            // The catalogue overlaps the hand-seeded profiles on OMEGA-01..20;
            // ids added earlier in this same pass must also be skipped.
            if (!existing.Add(profile.CapabilityId))
            {
                continue;
            }

            _db.OmegaCapabilities.Add(profile);
            _db.OmegaStatusHistories.Add(new OmegaStatusHistory
            {
                Capability = profile,
                FromStatus = null,
                ToStatus = profile.CurrentStatus,
                Reason = profile.CurrentStatus == OmegaStatus.Discovered
                    ? "Registered: source artefacts located by repository discovery scan"
                    : "Registered: no source artefacts located by repository discovery scan",
                Actor = actor,
                CorrelationId = $"seed-{profile.CapabilityId}",
                OccurredAt = now,
            });
            added++;
        }

        var existingWeightGroups = await _db.OmegaScorecardWeights
            .Where(w => w.WeightSet == WeightSet)
            .Select(w => w.Group)
            .ToListAsync(ct);

        foreach (var weight in OmegaSeedProfiles.BuildWeights(actor))
        {
            if (!existingWeightGroups.Contains(weight.Group, StringComparer.Ordinal))
            {
                _db.OmegaScorecardWeights.Add(weight);
            }
        }

        return added;
    }

    /// <summary>
    /// Evaluate a capability and persist gate results, the derived status
    /// (with a history row on change), the scorecard, and remediation work
    /// items for newly failed requirements. The caller saves unless
    /// <paramref name="saveChanges"/> is left at its default.
    /// </summary>
    public async Task<OmegaEvaluationOutcome> EvaluateAsync(
        OmegaCapability capability,
        string actor,
        string correlationId,
        DateTimeOffset now,
        CancellationToken ct,
        TimeSpan? nextEvaluationIn = null,
        bool saveChanges = true)
    {
        var assessments = await _db.OmegaDimensionAssessments
            .Where(a => a.CapabilityPk == capability.CapabilityPk)
            .ToListAsync(ct);

        var evidence = await _db.OmegaEvidenceItems
            .Where(e => e.CapabilityPk == capability.CapabilityPk && e.Valid)
            .ToListAsync(ct);

        var drift = await _db.OmegaDriftSignals
            .Where(d => d.CapabilityPk == capability.CapabilityPk && d.ResolvedAt == null)
            .ToListAsync(ct);

        var decision = await _db.OmegaCertificationRecords
            .Where(r => r.CapabilityPk == capability.CapabilityPk)
            .OrderByDescending(r => r.DecidedAt)
            .FirstOrDefaultAsync(ct);

        var seal = decision?.SealPk is long sealPk
            ? await _db.OmegaSeals.FirstOrDefaultAsync(s => s.SealPk == sealPk, ct)
            : null;

        var scorecard = await LoadScorecardAsync(ct);
        var result = new OmegaCertificationEngine().Evaluate(
            new OmegaCertificationEngine.EvaluationInput(
                capability, assessments, evidence, drift, decision, seal),
            scorecard, actor, now, correlationId);

        var previous = capability.CurrentStatus;

        await PersistGateResultsAsync(capability, result, actor, now, correlationId, ct);
        await PersistRemediationAsync(capability, result, now, correlationId, ct);
        PersistStatus(capability, result, actor, now, nextEvaluationIn, correlationId);

        if (saveChanges)
        {
            await _db.SaveChangesAsync(ct);
        }

        return new OmegaEvaluationOutcome(
            previous,
            result.DerivedStatus,
            result.Reason,
            result.EvidenceRootSha256,
            result.Gates,
            result.DimensionsPassing,
            result.GatesPassing,
            result.QualityScore,
            result.FailedRequirements);
    }

    /// <summary>Load the governance weight set, falling back to the directive defaults.</summary>
    public async Task<OmegaScorecard> LoadScorecardAsync(CancellationToken ct)
    {
        var rows = await _db.OmegaScorecardWeights
            .Where(w => w.WeightSet == WeightSet)
            .ToListAsync(ct);
        return new OmegaScorecard(rows);
    }

    /// <summary>
    /// Append a hash-chained audit event and commit immediately — the chain tip
    /// must be settled before the next event reads it. The read-tip-plus-insert
    /// sequence is serialised across processes (see <see cref="AuditChainWriter"/>):
    /// concurrent writers queue instead of colliding on the same tip and being
    /// rejected by the chain trigger with SQL error 50021.
    /// </summary>
    public async Task EmitAuditAsync(
        string eventType,
        string entityType,
        string entityId,
        string action,
        string actor,
        string correlationId,
        CancellationToken ct)
    {
        var entity = new AuditEvent
        {
            EventId = Guid.NewGuid().ToString("N"),
            EventType = eventType,
            EntityType = entityType,
            EntityId = entityId,
            Action = action,
            Actor = actor,
            CorrelationId = correlationId,
            OccurredAt = DateTimeOffset.UtcNow,
            RecordedAt = DateTimeOffset.UtcNow,
        };

        await AuditChainWriter.AppendAsync(_db, entity, ct);
    }

    private async Task PersistGateResultsAsync(
        OmegaCapability capability,
        OmegaCertificationEngine.EvaluationResult result,
        string actor,
        DateTimeOffset now,
        string correlationId,
        CancellationToken ct)
    {
        var existing = await _db.OmegaGateResults
            .Where(g => g.CapabilityPk == capability.CapabilityPk)
            .ToListAsync(ct);

        foreach (var g in result.Gates)
        {
            var row = existing.FirstOrDefault(x => x.Gate == g.Gate);
            if (row is null)
            {
                row = new OmegaGateResult
                {
                    CapabilityPk = capability.CapabilityPk,
                    Gate = g.Gate,
                };
                _db.OmegaGateResults.Add(row);
            }

            row.Outcome = g.Outcome;
            row.EvidenceRootSha256 = g.EvidenceRootSha256;
            row.CertificationRecordPk = g.CertificationRecordPk;
            row.EvaluatedBy = actor;
            row.EvaluatedAt = now;
            row.CorrelationId = correlationId;
            row.Detail = g.Detail;
        }
    }

    private async Task PersistRemediationAsync(
        OmegaCapability capability,
        OmegaCertificationEngine.EvaluationResult result,
        DateTimeOffset now,
        string correlationId,
        CancellationToken ct)
    {
        var openRows = await _db.OmegaRemediationWorkItems
            .Where(w => w.CapabilityPk == capability.CapabilityPk
                        && w.Status != OmegaWorkItemStatus.Closed
                        && w.Status != OmegaWorkItemStatus.Verified)
            .ToListAsync(ct);

        // Re-evaluation covers every dimension and gate each run, so a requirement
        // absent from the failure set now passes — the remediation is verified by
        // the engine itself rather than left OPEN forever after the gates moved on.
        var failing = result.FailedRequirements
            .Select(f => (f.DimensionOrGate, f.Component))
            .ToHashSet();
        foreach (var item in openRows)
        {
            if (!failing.Contains((item.FailureRef, item.Component)))
            {
                item.Status = OmegaWorkItemStatus.Verified;
                // CK_omega_work_root_cause rejects any non-OPEN row without a
                // root cause. An engine verification is precisely the case where
                // there is no defect left to root-cause — record that conclusion
                // rather than leaving the column null, or every re-evaluation of
                // a healthy capability fails its save on SQL Server and the
                // backlog can never drain.
                item.RootCause ??=
                    "No defect to root-cause: the failed requirement passes on re-evaluation, "
                    + "so the certification engine itself verifies the item";
                item.UpdatedAt = now;
                item.Detail = (item.Detail is null ? string.Empty : item.Detail + " | ")
                              + $"auto-verified {now:u}: requirement passes on re-evaluation";
            }
        }

        if (result.FailedRequirements.Count == 0)
        {
            return;
        }

        foreach (var failure in result.FailedRequirements)
        {
            if (openRows.Any(w => w.FailureRef == failure.DimensionOrGate && w.Component == failure.Component))
            {
                continue;
            }

            _db.OmegaRemediationWorkItems.Add(new OmegaRemediationWorkItem
            {
                CapabilityPk = capability.CapabilityPk,
                FailureRef = failure.DimensionOrGate,
                Component = failure.Component,
                Status = OmegaWorkItemStatus.Open,
                CorrelationId = correlationId,
                CreatedAt = now,
                UpdatedAt = now,
                Detail = failure.Reason,
            });
        }
    }

    private void PersistStatus(
        OmegaCapability capability,
        OmegaCertificationEngine.EvaluationResult result,
        string actor,
        DateTimeOffset now,
        TimeSpan? nextEvaluationIn,
        string correlationId)
    {
        if (capability.CurrentStatus != result.DerivedStatus)
        {
            _db.OmegaStatusHistories.Add(new OmegaStatusHistory
            {
                CapabilityPk = capability.CapabilityPk,
                FromStatus = capability.CurrentStatus,
                ToStatus = result.DerivedStatus,
                Reason = result.Reason,
                Actor = actor,
                EvidenceRootSha256 = result.EvidenceRootSha256,
                CorrelationId = correlationId,
                OccurredAt = now,
            });
        }

        capability.CurrentStatus = result.DerivedStatus;
        capability.QualityScore = result.QualityScore;
        capability.DimensionsPassing = result.DimensionsPassing;
        capability.GatesPassing = result.GatesPassing;
        capability.LastEvaluatedAt = now;
        if (nextEvaluationIn is not null)
        {
            capability.NextEvaluationDue = now + nextEvaluationIn;
        }
        capability.UpdatedAt = now;
    }
}
