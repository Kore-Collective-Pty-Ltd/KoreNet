using KoreNet.AzureSql;
using KoreNet.AzureSql.Entities.Omega;
using KoreNet.AzureSql.Omega;
using KoreNet.OmegaEngine.Capabilities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.AzureSql.Host;

/// <summary>
/// The continuous-certification sweep (directive §8).
/// </summary>
/// <remarks>
/// Certification is not a one-time exercise. Each tick the worker:
///   1. marks expired evidence invalid and raises an EVICENCE_EXPIRY drift
///      signal — a certified capability that loses critical evidence loses its
///      verified status on the same sweep;
///   2. re-derives every capability that is due, through the same engine the
///      API path uses, so the matrix is always evidence-backed rather than
///      whatever was last written;
///   3. emits hash-chained audit events for everything it did.
///
/// The worker outlives any single operator session — it runs inside the host
/// process, so continuous certification does not depend on an agent staying
/// connected (directive §17).
/// </remarks>
public sealed class OmegaCertificationWorker : BackgroundService
{
    private static readonly TimeSpan DefaultInterval = TimeSpan.FromMinutes(15);
    private static readonly TimeSpan ReassessmentHorizon = TimeSpan.FromDays(90);

    private readonly IServiceScopeFactory _scopeFactory;
    private readonly ILogger<OmegaCertificationWorker> _logger;
    private readonly TimeSpan _interval;
    private readonly bool _probing;

    public OmegaCertificationWorker(
        IServiceScopeFactory scopeFactory,
        ILogger<OmegaCertificationWorker> logger,
        IConfiguration config)
    {
        _scopeFactory = scopeFactory;
        _logger = logger;
        _interval = config.GetValue("Omega:EvaluationIntervalMinutes", 15) is > 0 and var m
            ? TimeSpan.FromMinutes(m)
            : DefaultInterval;
        _probing = !string.Equals(
            Environment.GetEnvironmentVariable("OMEGA_CAPABILITY_PROBING"),
            "false", StringComparison.OrdinalIgnoreCase);
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        // Registration is idempotent: it inserts the profiles that are missing
        // and nothing more. A restarted worker never rewrites the registry.
        try
        {
            await Seed(stoppingToken);
        }
        catch (Exception ex)
        {
            // The certification schema may not be migrated yet. The worker must
            // not take the host down over it — the gap is logged, and the sweep
            // will surface the same failure each cycle until it is resolved.
            _logger.LogError(ex, "Omega certification seeding failed — schema not migrated?");
        }

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await Sweep(stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
            catch (Exception ex)
            {
                // A failed sweep must be loud, not silent — log it and try again
                // on the next tick rather than pretending certification is current.
                _logger.LogError(ex, "Omega certification sweep failed");
            }

            await Task.Delay(_interval, stoppingToken);
        }
    }

    private async Task Seed(CancellationToken ct)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<KoreNetSqlDbContext>();
        var runner = new OmegaEvaluationRunner(db);

        var added = await runner.EnsureSeededAsync("korenet-azuresql-host", ct);
        await db.SaveChangesAsync(ct);
        if (added > 0)
        {
            _logger.LogInformation("Registered {Count} Omega certification profiles", added);
        }
    }

    private async Task Sweep(CancellationToken ct)
    {
        await using var scope = _scopeFactory.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<KoreNetSqlDbContext>();
        var runner = new OmegaEvaluationRunner(db);
        var now = DateTimeOffset.UtcNow;

        // ---- 1. expire evidence ------------------------------------------------
        var expired = await db.OmegaEvidenceItems
            .Where(e => e.Valid && e.ExpiresAt != null && e.ExpiresAt <= now)
            .ToListAsync(ct);

        // Expiry is batched per capability: continuously regenerated signals
        // (self-probes, health) lapse routinely as they are superseded, and one
        // drift row per evidence item would flood the signal table with noise on
        // the first real expiry event. An item lapsing is only drift when the
        // capability's evidence base genuinely decays — i.e. no valid, unexpired
        // evidence of that type remains. Audit events stay per item: each
        // invalidation is a fact the chain must record.
        // The invalidations above are not yet saved, and EF queries hit the
        // database — the expired rows would still count as valid there. Exclude
        // them explicitly so lapse detection sees the post-sweep evidence base.
        var expiredEvidencePks = expired.Select(e => e.EvidencePk).ToHashSet();

        foreach (var group in expired.GroupBy(e => e.CapabilityPk))
        {
            var cap = await db.OmegaCapabilities
                .FirstAsync(c => c.CapabilityPk == group.Key, ct);

            foreach (var item in group)
            {
                item.Valid = false;
                await runner.EmitAuditAsync("OMEGA_EVIDENCE_EXPIRED", "omega_capability",
                    cap.CapabilityId, $"EVIDENCE_EXPIRED:{item.EvidencePk}",
                    "omega-certification-worker", item.CorrelationId, ct);
            }

            var lapsedTypes = new List<string>();
            foreach (var typeGroup in group.GroupBy(e => e.EvidenceType))
            {
                var stillValid = await db.OmegaEvidenceItems.AnyAsync(
                    e => e.CapabilityPk == group.Key && e.Valid
                         && e.EvidenceType == typeGroup.Key
                         && !expiredEvidencePks.Contains(e.EvidencePk)
                         && (e.ExpiresAt == null || e.ExpiresAt > now), ct);
                if (!stillValid)
                {
                    lapsedTypes.Add(typeGroup.Key);
                }
            }

            if (lapsedTypes.Count == 0)
            {
                continue;
            }

            // Certification decays when its evidence does. On a certified
            // capability the lapse is critical by definition (directive §8).
            var certified = cap.CurrentStatus is OmegaStatus.CertifiedProduction
                or OmegaStatus.CertificationPending or OmegaStatus.ProductionVerified;
            db.OmegaDriftSignals.Add(new OmegaDriftSignal
            {
                CapabilityPk = cap.CapabilityPk,
                SignalType = OmegaDriftType.EvidenceExpiry,
                Severity = certified ? "CRITICAL" : "HIGH",
                Source = "omega-certification-worker",
                DetectedAt = now,
                CorrelationId = Guid.NewGuid().ToString("N"),
                Detail = $"{group.Count()} evidence item(s) expired; no valid unexpired " +
                         $"evidence remains for: {string.Join(", ", lapsedTypes)}",
            });
        }

        // ---- 1b. expired MQSGA attestations -------------------------------------
        // A certification standing on an expired audit no longer has independent
        // assurance: raise an audit-control-failure drift so the next evaluation
        // suspends it (directive §8, §11).
        var expiredAttestations = await db.MqsgaAttestations
            .Where(a => a.ExpiresAt != null && a.ExpiresAt <= now
                        && a.Capability.CurrentStatus == OmegaStatus.CertifiedProduction)
            .ToListAsync(ct);
        foreach (var att in expiredAttestations)
        {
            var alreadyOpen = await db.OmegaDriftSignals.AnyAsync(
                d => d.CapabilityPk == att.CapabilityPk
                     && d.SignalType == OmegaDriftType.AuditControlFailure
                     && d.Source == $"mqsga:{att.AttestationPk}"
                     && d.ResolvedAt == null, ct);
            if (alreadyOpen)
            {
                continue;
            }
            db.OmegaDriftSignals.Add(new OmegaDriftSignal
            {
                CapabilityPk = att.CapabilityPk,
                SignalType = OmegaDriftType.AuditControlFailure,
                Severity = "CRITICAL",
                Source = $"mqsga:{att.AttestationPk}",
                DetectedAt = now,
                CorrelationId = Guid.NewGuid().ToString("N"),
                Detail = $"MQSGA attestation {att.AttestationPk} ({att.Verdict}) expired {att.ExpiresAt:O}",
            });
        }

        // ---- 1c. capability self-verification probes ---------------------------
        // Each registered capability probes itself and the committed digest is
        // ingested as TEST_RESULT evidence + machine-marked C01/C09 probe
        // assessments, then the engine re-derives the capability's status.
        // These synthetic in-process checks keep probe health visible, but they
        // are not gate-eligible certification evidence; real implementation and
        // functional evidence must arrive through the normal evidence intake.
        // A probe that starts failing still follows the regression signal path
        // (FAIL rows for probe-owned assessments, otherwise HIGH drift).
        if (_probing)
        {
            var probeServices = scope.ServiceProvider
                .GetServices<IOmegaCapabilityService>().ToList();
            if (probeServices.Count > 0)
            {
                var ingestion = new OmegaProbeIngestion(db);
                var byId = await db.OmegaCapabilities
                    .ToDictionaryAsync(c => c.CapabilityId, ct);

                foreach (var probe in await OmegaProbeRunner.RunAllAsync(probeServices, ct))
                {
                    if (!byId.TryGetValue(probe.CapabilityId, out var probeCap))
                    {
                        // A probed capability with no registry profile is a
                        // registry gap, not a probe failure — log it, don't drop.
                        _logger.LogWarning(
                            "probe for {CapabilityId} has no certification profile",
                            probe.CapabilityId);
                        continue;
                    }

                    await ingestion.IngestAsync(probeCap,
                        new OmegaProbeIngestion.ProbeInput(
                            probe.Operational, probe.DataPoints, probe.Findings,
                            probe.EvidenceDigest, $"omega-engine:{probe.CapabilityId}",
                            now, Guid.NewGuid().ToString("N")),
                        now, ct, nextEvaluationIn: ReassessmentHorizon);
                }
            }
        }

        // ---- 2. evaluate capabilities that are due ------------------------------
        var due = await db.OmegaCapabilities
            .Where(c => c.LastEvaluatedAt == null
                        || c.LastEvaluatedAt <= now - _interval
                        || (c.NextEvaluationDue != null && c.NextEvaluationDue <= now)
                        // Certified capabilities face a hard reassessment horizon —
                        // a certification older than the horizon is overdue even if
                        // nothing else drifted.
                        || (c.CurrentStatus == OmegaStatus.CertifiedProduction
                            && c.LastEvaluatedAt <= now - ReassessmentHorizon))
            .ToListAsync(ct);

        foreach (var cap in due)
        {
            var correlationId = Guid.NewGuid().ToString("N");
            var result = await runner.EvaluateAsync(
                cap, "omega-certification-worker", correlationId, now, ct);
            cap.NextEvaluationDue = now + ReassessmentHorizon;

            if (result.DerivedStatus != result.PreviousStatus)
            {
                _logger.LogInformation(
                    "Omega capability {CapabilityId}: {From} -> {To}. {Reason}",
                    cap.CapabilityId, result.PreviousStatus, result.DerivedStatus, result.Reason);
            }
        }

        await db.SaveChangesAsync(ct);
    }
}
