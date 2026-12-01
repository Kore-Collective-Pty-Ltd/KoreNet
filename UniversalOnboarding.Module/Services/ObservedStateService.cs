using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Observed State + Drift Reconciliation service (§28–§30). Ingests OSMs from
/// the control plane/discovery, reconciles DSM ↔ OSM, and emits drift reports
/// — the continuous control loop.
/// </summary>
public class ObservedStateService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly DsmService _dsm;
    private readonly DsmEngine _engine;
    private readonly DsmHasher _hasher;
    private readonly DriftEngine _drift;
    private readonly ResourceGraphBuilder _graph;
    private readonly OnboardingService _onboarding;
    private readonly AuditFabric _audit;

    public ObservedStateService(
        OnboardingDbContext db, DsmService dsm, DsmEngine engine, DsmHasher hasher,
        DriftEngine drift, ResourceGraphBuilder graph, OnboardingService onboarding,
        AuditFabric audit)
    {
        _db = db; _dsm = dsm; _engine = engine; _hasher = hasher;
        _drift = drift; _graph = graph; _onboarding = onboarding; _audit = audit;
    }

    /// <summary>Ingest an observed state snapshot.</summary>
    public async Task<ObservedStateManifestEntity> IngestAsync(
        string onboardingId, ObservedStateManifest osm, string source,
        string actor, CancellationToken ct = default)
    {
        var app = await _onboarding.RequireAsync(onboardingId, ct);
        var current = await _dsm.CurrentAsync(app.OnboardingId, ct);
        var json = JsonSerializer.Serialize(osm, JsonOpts);
        var entity = new ObservedStateManifestEntity
        {
            OnboardingId = app.OnboardingId,
            TenantId = app.CandidateTenantId,
            ObservedAgainstDsmId = current?.DsmId,
            ManifestJson = json,
            Hash = _hasher.HashJson(json),
            Source = source,
            Environment = osm.Metadata["environment"]?.GetValue<string>() ?? "production"
        };
        _db.ObservedStateManifests.Add(entity);
        await _audit.LogAsync("OSMIngested", actor, app.CorrelationId,
            app.OnboardingId, app.CandidateTenantId, osmId: entity.OsmId,
            dsmId: current?.DsmId, dsmHash: current?.Hash);
        await _db.SaveChangesAsync(ct);
        return entity;
    }

    /// <summary>Reconcile latest OSM against a DSM → DriftReport (§29).</summary>
    public async Task<DriftReportEntity> ReconcileAsync(
        Guid dsmId, string actor, CancellationToken ct = default)
    {
        var dsm = await _dsm.RequireDsmAsync(dsmId, ct);
        var osm = await _db.ObservedStateManifests
            .Where(o => o.OnboardingId == dsm.OnboardingId)
            .OrderByDescending(o => o.ObservedAt)
            .FirstOrDefaultAsync(ct)
            ?? throw new InvalidOperationException(
                $"No OSM ingested for onboarding '{dsm.OnboardingId}' — nothing to reconcile.");

        var desired = _engine.Deserialize(dsm.ManifestJson);
        var observed = JsonSerializer.Deserialize<ObservedStateManifest>(osm.ManifestJson, JsonOpts)!;
        var findings = _drift.Compare(desired, observed);
        var state = DriftEngine.ReportState(findings);

        var report = new DriftReportEntity
        {
            OnboardingId = dsm.OnboardingId,
            DsmId = dsm.DsmId,
            OsmId = osm.OsmId,
            State = state,
            FindingsJson = JsonSerializer.Serialize(findings, JsonOpts),
            FindingCount = findings.Count,
            CriticalCount = findings.Count(f => f.Severity == "critical"),
            ResolvedAt = findings.Count == 0 ? DateTime.UtcNow : null
        };
        _db.DriftReports.Add(report);

        // Verification feedback into the DSM lifecycle: APPLIED + in-sync → VERIFIED → ACTIVE.
        if (findings.Count == 0 && dsm.State == "APPLIED")
        {
            await _dsm.TransitionDsmAsync(dsm, "VERIFIED", actor, "DSM↔OSM in sync", ct);
            await _dsm.TransitionDsmAsync(dsm, "ACTIVE", actor, "activated — verified desired state", ct);
            await _audit.LogAsync("ValidationPassed", actor, dsm.CorrelationId,
                dsm.OnboardingId, dsm.TenantId, dsmId: dsm.DsmId,
                dsmVersion: dsm.Version, dsmHash: dsm.Hash, osmId: osm.OsmId);
        }

        // §29 verification feedback continues into the onboarding lifecycle:
        // an in-sync OSM proves the desired state is live, so the application
        // walks its post-provisioning pipeline to ACTIVE. The §50 Academy gate
        // holds — outstanding training assignments stop the walk at TRAINING.
        if (findings.Count == 0)
        {
            var app = await _db.Applications
                .FirstOrDefaultAsync(a => a.OnboardingId == dsm.OnboardingId, ct);
            var pipeline = new Dictionary<string, string>
            {
                ["PROVISIONING"] = "CONFIGURING", ["CONFIGURING"] = "VALIDATING",
                ["VALIDATING"] = "TESTING", ["TESTING"] = "TRAINING",
                ["TRAINING"] = "CERTIFICATION", ["CERTIFICATION"] = "READY_FOR_ACTIVATION",
                ["READY_FOR_ACTIVATION"] = "ACTIVE"
            };
            while (app is not null && pipeline.TryGetValue(app.State, out var next))
            {
                if (app.State == "TRAINING" && await _db.Set<TrainingAssignmentEntity>()
                        .AnyAsync(t => t.OnboardingId == app.OnboardingId
                            && (t.State == "ASSIGNED" || t.State == "IN_PROGRESS"), ct))
                    break;
                await _onboarding.TransitionAsync(app, next, actor,
                    "verified observed state — control plane in sync", ct);
            }
        }

        await _audit.LogAsync(
            findings.Count == 0 ? "DriftResolved" : "DriftDetected",
            actor, dsm.CorrelationId, dsm.OnboardingId, dsm.TenantId,
            dsmId: dsm.DsmId, dsmVersion: dsm.Version, dsmHash: dsm.Hash, osmId: osm.OsmId,
            detailJson: JsonSerializer.Serialize(new { state, report.FindingCount, report.CriticalCount }));
        await _db.SaveChangesAsync(ct);
        return report;
    }

    /// <summary>Resource graph for the current DSM (§30).</summary>
    public async Task<JsonObject> GraphAsync(string onboardingId, CancellationToken ct = default)
    {
        var dsm = await _dsm.CurrentAsync(onboardingId, ct)
            ?? throw new KeyNotFoundException($"No DSM for '{onboardingId}'.");
        return _graph.Build(_engine.Deserialize(dsm.ManifestJson));
    }

    public Task<ObservedStateManifestEntity?> LatestOsmAsync(string onboardingId, CancellationToken ct = default)
        => _db.ObservedStateManifests
            .Where(o => o.OnboardingId == onboardingId || o.TenantId == onboardingId)
            .OrderByDescending(o => o.ObservedAt).FirstOrDefaultAsync(ct);

    public Task<List<DriftReportEntity>> DriftHistoryAsync(string onboardingId, CancellationToken ct = default)
        => _db.DriftReports
            .Where(d => d.OnboardingId == onboardingId)
            .OrderByDescending(d => d.CreatedAt).Take(50).ToListAsync(ct);
}
