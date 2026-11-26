using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Command Centre query surfaces (§61). Read-only aggregation feeds for the
/// SuperAdmin estate view and the Tenant Admin scoped view. All queries run
/// against the MSSQL-backed DbContext with AsNoTracking; aggregate counts are
/// grouped server-side — no N+1. Mutations never happen here.
/// </summary>
public class CommandCentreService : IScopedService
{
    /// <summary>Drift report states that represent unresolved drift (§29).</summary>
    private static readonly string[] OpenDriftStates = { "DRIFT_DETECTED", "REQUIRES_APPROVAL" };

    /// <summary>Application states surfaced on the failure/remediation board.</summary>
    private static readonly string[] FailingStates = { "FAILED", "REMEDIATION", "ROLLBACK_REQUIRED" };

    private readonly OnboardingDbContext _db;

    public CommandCentreService(OnboardingDbContext db) => _db = db;

    // ---------- DTOs ----------

    public sealed record AuditTailItem(
        long Id, DateTime OccurredAt, string Actor, string ActorRole, string Action,
        string OnboardingId, string TenantId, string CorrelationId);

    public sealed record RegistryCounts(
        Dictionary<string, int> TemplatesByStatus,
        int Capabilities,
        Dictionary<string, int> ModulesByProductionStatus,
        int PoliciesEnabled,
        int Jurisdictions);

    public sealed record MssqlEstateSummary(
        int ManifestsScanned,
        Dictionary<string, int> DbTopologyDistribution);

    public sealed record SuperAdminSummary(
        Dictionary<string, int> ApplicationsByKind,
        Dictionary<string, int> ApplicationsByState,
        Dictionary<string, int> ApplicationsByRiskTier,
        int PendingApprovals,
        Dictionary<string, int> DsmsByState,
        int LatestOsmCount,
        int DriftOpen,
        int DriftCritical,
        Dictionary<string, int> PlansByState,
        int Failures,
        int Remediation,
        RegistryCounts Registry,
        MssqlEstateSummary MssqlEstate,
        List<AuditTailItem> RecentAudit);

    public sealed record TenantDsmSummary(
        Guid DsmId, string ManifestId, string OnboardingId, string Version,
        int Sequence, string State, string Environment, string Hash, DateTime CreatedAt);

    public sealed record ChangeRequestItem(
        Guid ChangeRequestId, string OnboardingId, string Ticket, string State,
        bool Major, string RequestedBy, DateTime CreatedAt, DateTime UpdatedAt);

    public sealed record TenantSummary(
        string TenantId,
        Dictionary<string, int> ApplicationsByKind,
        Dictionary<string, int> ApplicationsByState,
        int PendingApprovals,
        TenantDsmSummary? CurrentDsm,
        List<DriftBoardItem> OpenDrift,
        Dictionary<string, int> ChangeRequestsByState,
        List<ChangeRequestItem> RecentChangeRequests,
        List<AuditTailItem> RecentAudit);

    public sealed record FailingCaseItem(
        string OnboardingId, string Kind, string EntityName, string CandidateTenantId,
        string State, DateTime UpdatedAt,
        string? LastFromState, string? LastToState, string? LastReason,
        string? LastActor, DateTime? LastTransitionAt);

    public sealed record DriftBoardItem(
        Guid ReportId, string OnboardingId, string EntityName, string Kind,
        string CandidateTenantId, string State, int FindingCount, int CriticalCount,
        Guid DsmId, Guid OsmId, DateTime CreatedAt);

    // ---------- Queries ----------

    /// <summary>
    /// SuperAdmin estate-wide aggregate (§61): applications, approvals, DSMs,
    /// OSMs, drift, plans, failures, remediation, registries, MSSQL topology
    /// distribution, and the audit tail.
    /// </summary>
    public async Task<SuperAdminSummary> SuperAdminSummaryAsync(CancellationToken ct = default)
    {
        var apps = _db.Set<OnboardingApplicationEntity>().AsNoTracking();

        var byKind = await GroupCountAsync(apps.GroupBy(a => a.Kind), ct);
        var byState = await GroupCountAsync(apps.GroupBy(a => a.State), ct);
        var byRisk = await GroupCountAsync(apps.GroupBy(a => a.RiskTier), ct);

        var pendingApprovals = await _db.Set<OnboardingApprovalEntity>().AsNoTracking()
            .CountAsync(a => a.Decision == "PENDING", ct);

        var dsmsByState = await GroupCountAsync(
            _db.Set<DesiredStateManifestEntity>().AsNoTracking().GroupBy(d => d.State), ct);

        // Latest OSM per onboarding — the estate count is the number of
        // onboardings that currently have any observed state.
        var latestOsmCount = await _db.Set<ObservedStateManifestEntity>().AsNoTracking()
            .Select(o => o.OnboardingId).Distinct().CountAsync(ct);

        var drift = _db.Set<DriftReportEntity>().AsNoTracking();
        var driftOpen = await drift.CountAsync(d => OpenDriftStates.Contains(d.State), ct);
        var driftCritical = await drift.CountAsync(
            d => OpenDriftStates.Contains(d.State) && d.CriticalCount > 0, ct);

        var plansByState = await GroupCountAsync(
            _db.Set<ProvisioningPlanEntity>().AsNoTracking().GroupBy(p => p.State), ct);

        var failures = await apps.CountAsync(a => a.State == "FAILED", ct);
        var remediation = await apps.CountAsync(a => a.State == "REMEDIATION", ct);

        var registry = new RegistryCounts(
            await GroupCountAsync(_db.Set<TemplateEntity>().AsNoTracking().GroupBy(t => t.Status), ct),
            await _db.Set<CapabilityEntity>().AsNoTracking().CountAsync(ct),
            await GroupCountAsync(_db.Set<ModuleCatalogEntity>().AsNoTracking().GroupBy(m => m.ProductionStatus), ct),
            await _db.Set<PolicyEntity>().AsNoTracking().CountAsync(p => p.Enabled, ct),
            await _db.Set<JurisdictionPackEntity>().AsNoTracking().CountAsync(ct));

        var mssqlEstate = await MssqlEstateAsync(ct);

        var recentAudit = await AuditTailAsync(
            _db.Set<AuditEventEntity>().AsNoTracking(), ct);

        return new SuperAdminSummary(
            byKind, byState, byRisk, pendingApprovals, dsmsByState, latestOsmCount,
            driftOpen, driftCritical, plansByState, failures, remediation,
            registry, mssqlEstate, recentAudit);
    }

    /// <summary>
    /// Tenant Admin scoped aggregate (§61): only records attached to the
    /// candidate tenant — applications, pending approvals, current DSM, open
    /// drift, change requests, and the tenant's audit tail.
    /// </summary>
    public async Task<TenantSummary> TenantSummaryAsync(string tenantId, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(tenantId))
            throw new ArgumentException("tenantId is required — tenant queries fail closed.", nameof(tenantId));

        var tenantApps = _db.Set<OnboardingApplicationEntity>().AsNoTracking()
            .Where(a => a.CandidateTenantId == tenantId);

        var byKind = await GroupCountAsync(tenantApps.GroupBy(a => a.Kind), ct);
        var byState = await GroupCountAsync(tenantApps.GroupBy(a => a.State), ct);

        var pendingApprovals = await _db.Set<OnboardingApprovalEntity>().AsNoTracking()
            .Where(ap => ap.Decision == "PENDING")
            .Join(tenantApps, ap => ap.OnboardingId, a => a.OnboardingId, (ap, _) => ap)
            .CountAsync(ct);

        var currentDsm = await _db.Set<DesiredStateManifestEntity>().AsNoTracking()
            .Where(d => d.TenantId == tenantId)
            .OrderByDescending(d => d.CreatedAt)
            .Select(d => new TenantDsmSummary(d.DsmId, d.ManifestId, d.OnboardingId,
                d.Version, d.Sequence, d.State, d.Environment, d.Hash, d.CreatedAt))
            .FirstOrDefaultAsync(ct);

        var openDrift = await OpenDriftJoin(tenantApps)
            .OrderByDescending(x => x.CriticalCount).ThenByDescending(x => x.CreatedAt)
            .ToListAsync(ct);

        var tenantChanges = _db.Set<ChangeRequestEntity>().AsNoTracking()
            .Join(tenantApps, c => c.OnboardingId, a => a.OnboardingId, (c, _) => c);
        var changesByState = await GroupCountAsync(tenantChanges.GroupBy(c => c.State), ct);
        var recentChanges = await tenantChanges
            .OrderByDescending(c => c.UpdatedAt).Take(10)
            .Select(c => new ChangeRequestItem(c.ChangeRequestId, c.OnboardingId,
                c.Ticket, c.State, c.Major, c.RequestedBy, c.CreatedAt, c.UpdatedAt))
            .ToListAsync(ct);

        var recentAudit = await AuditTailAsync(
            _db.Set<AuditEventEntity>().AsNoTracking().Where(e => e.TenantId == tenantId), ct);

        return new TenantSummary(tenantId, byKind, byState, pendingApprovals,
            currentDsm, openDrift, changesByState, recentChanges, recentAudit);
    }

    /// <summary>
    /// Failing/remediation board (§61): applications in FAILED | REMEDIATION |
    /// ROLLBACK_REQUIRED, each decorated with its most recent state event.
    /// Two round-trips — no per-row N+1.
    /// </summary>
    public async Task<List<FailingCaseItem>> FailingCasesAsync(CancellationToken ct = default)
    {
        var failing = await _db.Set<OnboardingApplicationEntity>().AsNoTracking()
            .Where(a => FailingStates.Contains(a.State))
            .OrderByDescending(a => a.UpdatedAt)
            .Select(a => new
            {
                a.OnboardingId, a.Kind, a.EntityName, a.CandidateTenantId,
                a.State, a.UpdatedAt
            })
            .ToListAsync(ct);

        if (failing.Count == 0)
            return new List<FailingCaseItem>();

        var ids = failing.Select(f => f.OnboardingId).ToList();
        var events = await _db.Set<OnboardingStateEventEntity>().AsNoTracking()
            .Where(e => ids.Contains(e.OnboardingId))
            .Select(e => new
            {
                e.OnboardingId, e.FromState, e.ToState, e.Reason, e.Actor, e.TransitionedAt
            })
            .ToListAsync(ct);

        var lastByApp = events
            .GroupBy(e => e.OnboardingId)
            .ToDictionary(g => g.Key, g => g.MaxBy(e => e.TransitionedAt));

        return failing.Select(f =>
        {
            lastByApp.TryGetValue(f.OnboardingId, out var last);
            return new FailingCaseItem(
                f.OnboardingId, f.Kind, f.EntityName, f.CandidateTenantId,
                f.State, f.UpdatedAt,
                last?.FromState, last?.ToState, last?.Reason,
                last?.Actor, last?.TransitionedAt);
        }).ToList();
    }

    /// <summary>
    /// Drift board (§29/§61): open drift reports (DRIFT_DETECTED |
    /// REQUIRES_APPROVAL) joined to the owning application for name/kind.
    /// Single query via server-side join.
    /// </summary>
    public Task<List<DriftBoardItem>> DriftBoardAsync(CancellationToken ct = default)
        => OpenDriftJoin(_db.Set<OnboardingApplicationEntity>().AsNoTracking())
            .OrderByDescending(x => x.CriticalCount).ThenByDescending(x => x.CreatedAt)
            .ToListAsync(ct);

    // ---------- Internals ----------

    private IQueryable<DriftBoardItem> OpenDriftJoin(IQueryable<OnboardingApplicationEntity> apps)
        => _db.Set<DriftReportEntity>().AsNoTracking()
            .Where(d => OpenDriftStates.Contains(d.State))
            .Join(apps, d => d.OnboardingId, a => a.OnboardingId,
                (d, a) => new DriftBoardItem(
                    d.ReportId, d.OnboardingId, a.EntityName, a.Kind,
                    a.CandidateTenantId, d.State, d.FindingCount, d.CriticalCount,
                    d.DsmId, d.OsmId, d.CreatedAt));

    /// <summary>Server-side GROUP BY → dictionary projection (single round-trip).</summary>
    private static async Task<Dictionary<string, int>> GroupCountAsync<T>(
        IQueryable<IGrouping<string, T>> group, CancellationToken ct)
    {
        var rows = await group.Select(g => new { g.Key, Count = g.Count() }).ToListAsync(ct);
        return rows.ToDictionary(r => r.Key, r => r.Count);
    }

    private static Task<List<AuditTailItem>> AuditTailAsync(
        IQueryable<AuditEventEntity> query, CancellationToken ct)
        => query.OrderByDescending(e => e.OccurredAt)
            .Take(20)
            .Select(e => new AuditTailItem(e.Id, e.OccurredAt, e.Actor, e.ActorRole,
                e.Action, e.OnboardingId, e.TenantId, e.CorrelationId))
            .ToListAsync(ct);

    /// <summary>
    /// MSSQL estate: distribution of databases.topology across the latest DSM
    /// per onboarding. Manifest bodies are projected narrowly and parsed in
    /// memory (the JSON column cannot be grouped server-side); malformed or
    /// missing topology fails closed into the "unknown" bucket.
    /// </summary>
    private async Task<MssqlEstateSummary> MssqlEstateAsync(CancellationToken ct)
    {
        var rows = await _db.Set<DesiredStateManifestEntity>().AsNoTracking()
            .Select(d => new { d.OnboardingId, d.Sequence, d.ManifestJson })
            .ToListAsync(ct);

        var latest = rows
            .GroupBy(r => r.OnboardingId)
            .Select(g => g.MaxBy(r => r.Sequence)!);

        var distribution = latest
            .Select(r => ReadTopology(r.ManifestJson))
            .GroupBy(t => t)
            .ToDictionary(g => g.Key, g => g.Count());

        return new MssqlEstateSummary(rows.Count, distribution);
    }

    private static string ReadTopology(string manifestJson)
    {
        try
        {
            using var doc = JsonDocument.Parse(manifestJson);
            if (doc.RootElement.TryGetProperty("databases", out var dbs) &&
                dbs.TryGetProperty("topology", out var topo) &&
                topo.ValueKind == JsonValueKind.String)
            {
                var value = topo.GetString();
                return string.IsNullOrWhiteSpace(value) ? "unknown" : value;
            }
            return "unknown";
        }
        catch (JsonException)
        {
            return "unknown";
        }
    }
}
