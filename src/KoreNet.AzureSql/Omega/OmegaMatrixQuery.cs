using KoreNet.AzureSql.Entities.Omega;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.AzureSql.Omega;

/// <summary>
/// The 20/20 matrix row set for the dashboard feed (directive §9).
/// </summary>
/// <remarks>
/// Rows report derived state only: the stored status, the scorecard, and counts
/// of open critical drift and open remediation items. A row shows
/// CERTIFIED_PRODUCTION only where the engine derived it — the count cannot
/// display 20/20 over unverified capabilities because the status it counts
/// cannot be asserted.
/// </remarks>
public static class OmegaMatrixQuery
{
    public sealed record Row(
        string CapabilityId,
        string Name,
        string Version,
        string CurrentStatus,
        decimal? QualityScore,
        int DimensionsPassing,
        int GatesPassing,
        int OpenCriticalDrift,
        int OpenWorkItems,
        DateTimeOffset? LastEvaluatedAt,
        string? LatestAuditVerdict,
        int OpenAuditBlockers);

    public static async Task<IReadOnlyList<Row>> BuildAsync(
        KoreNetSqlDbContext db, string scope, CancellationToken ct)
    {
        var capabilities = await db.OmegaCapabilities
            .Where(c => c.Scope == scope)
            .OrderBy(c => c.CapabilityId)
            .ToListAsync(ct);

        var pks = capabilities.Select(c => c.CapabilityPk).ToList();

        var criticalDrift = await db.OmegaDriftSignals
            .Where(d => pks.Contains(d.CapabilityPk)
                        && d.ResolvedAt == null && d.Severity == "CRITICAL")
            .GroupBy(d => d.CapabilityPk)
            .Select(g => new { Pk = g.Key, Count = g.Count() })
            .ToListAsync(ct);

        var openWork = await db.OmegaRemediationWorkItems
            .Where(w => pks.Contains(w.CapabilityPk)
                        && w.Status != OmegaWorkItemStatus.Closed
                        && w.Status != OmegaWorkItemStatus.Verified)
            .GroupBy(w => w.CapabilityPk)
            .Select(g => new { Pk = g.Key, Count = g.Count() })
            .ToListAsync(ct);

        var latestVerdicts = await db.MqsgaAttestations
            .Where(a => pks.Contains(a.CapabilityPk))
            .GroupBy(a => a.CapabilityPk)
            .Select(g => new
            {
                Pk = g.Key,
                Verdict = g.OrderByDescending(a => a.IssuedAt).First().Verdict,
            })
            .ToListAsync(ct);

        var auditBlockers = await db.MqsgaFindings
            .Where(f => pks.Contains(f.CapabilityPk)
                        && f.Status == Entities.Mqsga.MqsgaFindingStatus.Open
                        && f.Severity == Entities.Mqsga.MqsgaFindingSeverity.Blocker)
            .GroupBy(f => f.CapabilityPk)
            .Select(g => new { Pk = g.Key, Count = g.Count() })
            .ToListAsync(ct);

        return capabilities.Select(c => new Row(
            c.CapabilityId,
            c.Name,
            c.Version,
            c.CurrentStatus,
            c.QualityScore,
            c.DimensionsPassing,
            c.GatesPassing,
            criticalDrift.FirstOrDefault(d => d.Pk == c.CapabilityPk)?.Count ?? 0,
            openWork.FirstOrDefault(w => w.Pk == c.CapabilityPk)?.Count ?? 0,
            c.LastEvaluatedAt,
            latestVerdicts.FirstOrDefault(v => v.Pk == c.CapabilityPk)?.Verdict,
            auditBlockers.FirstOrDefault(f => f.Pk == c.CapabilityPk)?.Count ?? 0)).ToList();
    }
}
