using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Impact analysis service (§27) — read-only enrichment of DSM diffs.
/// Reuses DsmService.DiffAsync, deserialises both manifests via DsmEngine and
/// runs the pure ImpactAnalysisEngine. Every analysis is audited with counts
/// only — the full report is never persisted (no schema required).
/// </summary>
public class ImpactAnalysisService : IScopedService
{
    private static readonly JsonSerializerOptions JsonOpts = new(JsonSerializerDefaults.Web);

    private readonly OnboardingDbContext _db;
    private readonly DsmService _dsm;
    private readonly DsmEngine _engine;
    private readonly ImpactAnalysisEngine _impact = new();
    private readonly AuditFabric _audit;

    public ImpactAnalysisService(
        OnboardingDbContext db, DsmService dsm, DsmEngine engine, AuditFabric audit)
    {
        _db = db; _dsm = dsm; _engine = engine; _audit = audit;
    }

    /// <summary>Impact-enriched diff between two DSM versions (§27).</summary>
    public async Task<ImpactReport> ImpactAsync(
        Guid fromDsmId, Guid toDsmId, string actor, CancellationToken ct = default)
    {
        var diffs = await _dsm.DiffAsync(fromDsmId, toDsmId, ct);
        var from = await _dsm.RequireDsmAsync(fromDsmId, ct);
        var to = await _dsm.RequireDsmAsync(toDsmId, ct);

        var entries = _impact.Analyze(
            diffs, _engine.Deserialize(from.ManifestJson), _engine.Deserialize(to.ManifestJson));
        var report = new ImpactReport
        {
            FromDsmId = fromDsmId,
            ToDsmId = toDsmId,
            Summary = ImpactAnalysisEngine.Summarize(entries),
            Entries = entries
        };

        await _audit.LogAsync("ImpactAnalyzed", actor, to.CorrelationId,
            to.OnboardingId, to.TenantId, dsmId: to.DsmId,
            dsmVersion: to.Version, dsmHash: to.Hash,
            detailJson: JsonSerializer.Serialize(new
            {
                fromDsmId, toDsmId,
                report.Summary.Total, report.Summary.Critical, report.Summary.High,
                report.Summary.Medium, report.Summary.Low,
                report.Summary.RequiresMaintenanceWindow,
                report.Summary.BlueGreenRecommended, report.Summary.ApprovalRequired
            }, JsonOpts));
        await _db.SaveChangesAsync(ct);
        return report;
    }

    /// <summary>Impact report for a change request's linked DSM pair (§27, §40).</summary>
    public async Task<ImpactReport> ChangeImpactAsync(
        Guid changeRequestId, string actor, CancellationToken ct = default)
    {
        var change = await _db.ChangeRequests
            .FirstOrDefaultAsync(c => c.ChangeRequestId == changeRequestId, ct)
            ?? throw new KeyNotFoundException($"Change request '{changeRequestId}' not found.");
        if (change.NewDsmId is null)
            throw new InvalidOperationException(
                $"Change request '{changeRequestId}' has no derived DSM — " +
                "impact analysis requires base + new DSM (§40).");
        return await ImpactAsync(change.BaseDsmId, change.NewDsmId.Value, actor, ct);
    }
}
