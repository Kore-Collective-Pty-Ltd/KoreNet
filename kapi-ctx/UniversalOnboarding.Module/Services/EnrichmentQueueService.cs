using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;

namespace UniversalOnboarding.Module.Services;

/// <summary>
/// Module Enrichment Queue service (§13) — scan, record and lifecycle
/// operations. Incomplete modules enter the queue; a capability resolving to
/// zero production-active modules is an orphan and is reported, never silently
/// dropped (no orphan modules in production resolutions). Every material
/// change is audit-fabric logged under an ENR- correlation id.
/// </summary>
public class EnrichmentQueueService : IScopedService
{
    private readonly OnboardingDbContext _db;
    private readonly AuditFabric _audit;

    public EnrichmentQueueService(OnboardingDbContext db, AuditFabric audit)
    {
        _db = db;
        _audit = audit;
    }

    /// <summary>Scan outcome: modules evaluated, items queued, items auto-resolved.</summary>
    public record ScanResult(int Scanned, int Queued, int Resolved, int Waived, int StillOpen);

    /// <summary>A capability that resolves to zero production-active modules.</summary>
    public record OrphanedCapability(
        string CapabilityKey,
        IReadOnlyList<string> DeclaredModules,
        IReadOnlyList<string> MissingModules,
        IReadOnlyList<string> InactiveModules);

    /// <summary>Orphan report — Ok=false means at least one capability cannot resolve to production.</summary>
    public record OrphanReport(bool Ok, IReadOnlyList<OrphanedCapability> Orphans);

    private static string Correlation() => $"ENR-{Guid.NewGuid():N}";

    /// <summary>
    /// Evaluate every non-deprecated module against the §13 spec. Incomplete
    /// modules get an open QUEUED item (upserted — the missing-field list is
    /// refreshed on repeat scans); modules that became complete since the last
    /// scan have their open items marked RESOLVED. Deprecated modules leave
    /// the queue (open items waived — enrichment is moot).
    /// </summary>
    public async Task<ScanResult> ScanAsync(string actor, CancellationToken ct = default)
    {
        var modules = await _db.ModuleCatalog.ToListAsync(ct);
        var open = await _db.Set<ModuleEnrichmentItemEntity>()
            .Where(i => i.State == EnrichmentItemState.Queued
                     || i.State == EnrichmentItemState.Enriching)
            .ToListAsync(ct);
        var openByModule = open
            .GroupBy(i => i.ModuleKey, StringComparer.OrdinalIgnoreCase)
            .ToDictionary(g => g.Key, g => g.ToList(), StringComparer.OrdinalIgnoreCase);

        var queued = 0;
        var resolved = 0;
        var waived = 0;
        var now = DateTime.UtcNow;

        foreach (var module in modules)
        {
            var hasOpen = openByModule.TryGetValue(module.ModuleKey, out var items);

            if (module.ProductionStatus == "deprecated")
            {
                if (hasOpen)
                    foreach (var item in items!)
                    {
                        item.State = EnrichmentItemState.Waived;
                        item.ResolvedAt = now;
                        item.ResolutionNotes = "module deprecated — enrichment moot";
                        waived++;
                    }
                continue;
            }

            var missing = ModuleCompletenessEngine.MissingFields(module);
            if (missing.Count > 0)
            {
                var missingJson = JsonSerializer.Serialize(missing);
                var reason = $"incomplete §13 module registry entry ({missing.Count} of " +
                             $"{ModuleCompletenessEngine.RequiredFields.Length} fields missing)";
                if (hasOpen)
                {
                    foreach (var item in items!)
                    {
                        item.MissingFieldsJson = missingJson;
                        item.Reason = reason;
                    }
                }
                else
                {
                    _db.Set<ModuleEnrichmentItemEntity>().Add(new ModuleEnrichmentItemEntity
                    {
                        ModuleKey = module.ModuleKey,
                        MissingFieldsJson = missingJson,
                        Reason = reason,
                        DetectedBy = "scan",
                        RequestedBy = actor
                    });
                    queued++;
                }
            }
            else if (hasOpen)
            {
                // Module metadata was completed since the last scan — close the loop.
                foreach (var item in items!)
                {
                    item.State = EnrichmentItemState.Resolved;
                    item.ResolvedAt = now;
                    item.ResolutionNotes = "completeness achieved — verified by scan";
                    resolved++;
                }
            }
        }

        await _audit.LogAsync("EnrichmentScanComplete", actor, Correlation(),
            entityRef: "registry.modules",
            detailJson: JsonSerializer.Serialize(new
            {
                scanned = modules.Count, queued, resolved, waived
            }),
            ct: ct);
        await _db.SaveChangesAsync(ct);

        return new ScanResult(modules.Count, queued, resolved, waived,
            open.Count(i => EnrichmentItemState.IsOpen(i.State)) + queued);
    }

    /// <summary>
    /// Called with the module keys a capability→module resolution flagged as
    /// still in production_status = 'enrichment_queue'
    /// (CapabilityResolver.ResolutionResult.EnrichmentQueue). Creates QUEUED
    /// items detected_by the onboarding id, deduplicated against existing open
    /// items for the same module.
    /// </summary>
    public async Task<List<ModuleEnrichmentItemEntity>> RecordFromResolutionAsync(
        string onboardingId,
        IEnumerable<string> moduleKeys,
        string actor = "system",
        CancellationToken ct = default)
    {
        var keys = moduleKeys.Distinct(StringComparer.OrdinalIgnoreCase).ToList();
        if (keys.Count == 0) return new List<ModuleEnrichmentItemEntity>();

        var modules = await _db.ModuleCatalog
            .Where(m => keys.Contains(m.ModuleKey))
            .ToListAsync(ct);
        var capabilities = await _db.Capabilities.ToListAsync(ct);
        var alreadyOpen = (await _db.Set<ModuleEnrichmentItemEntity>()
                .Where(i => keys.Contains(i.ModuleKey)
                         && (i.State == EnrichmentItemState.Queued
                          || i.State == EnrichmentItemState.Enriching))
                .Select(i => i.ModuleKey)
                .ToListAsync(ct))
            .ToHashSet(StringComparer.OrdinalIgnoreCase);

        var created = new List<ModuleEnrichmentItemEntity>();
        foreach (var module in modules.Where(m => !alreadyOpen.Contains(m.ModuleKey)))
        {
            var missing = ModuleCompletenessEngine.MissingFields(module);
            var capabilityKey = capabilities.FirstOrDefault(c =>
                    TemplateResolver.ParseStringList(c.ModuleKeysJson)
                        .Contains(module.ModuleKey, StringComparer.OrdinalIgnoreCase))
                ?.CapabilityKey;

            var item = new ModuleEnrichmentItemEntity
            {
                ModuleKey = module.ModuleKey,
                CapabilityKey = capabilityKey,
                MissingFieldsJson = JsonSerializer.Serialize(missing),
                Reason = $"module surfaced by resolution {onboardingId} " +
                         "while still in enrichment_queue",
                DetectedBy = onboardingId,
                RequestedBy = actor
            };
            _db.Set<ModuleEnrichmentItemEntity>().Add(item);
            created.Add(item);
        }

        await _audit.LogAsync("EnrichmentQueueRecorded", actor, Correlation(),
            onboardingId: onboardingId,
            entityRef: string.Join(',', created.Select(i => i.ModuleKey)),
            detailJson: JsonSerializer.Serialize(new
            {
                requested = keys.Count,
                created = created.Count,
                alreadyOpen = modules.Count(m => alreadyOpen.Contains(m.ModuleKey)),
                unknownModules = keys.Count(k => modules.All(m => m.ModuleKey != k))
            }),
            ct: ct);
        await _db.SaveChangesAsync(ct);
        return created;
    }

    /// <summary>Queue listing, optionally filtered by state (QUEUED|ENRICHING|RESOLVED|WAIVED).</summary>
    public Task<List<ModuleEnrichmentItemEntity>> QueueAsync(string? state = null, CancellationToken ct = default)
    {
        var query = _db.Set<ModuleEnrichmentItemEntity>().AsQueryable();
        if (!string.IsNullOrWhiteSpace(state))
        {
            var normalized = state.Trim().ToUpperInvariant();
            query = query.Where(i => i.State == normalized);
        }
        return query
            .OrderBy(i => i.State)
            .ThenByDescending(i => i.CreatedAt)
            .ToListAsync(ct);
    }

    /// <summary>QUEUED → ENRICHING — an actor has taken the work-item.</summary>
    public async Task<ModuleEnrichmentItemEntity> EnrichingAsync(
        Guid itemId, string actor, CancellationToken ct = default)
    {
        var item = await RequireAsync(itemId, ct);
        if (item.State != EnrichmentItemState.Queued)
            throw new InvalidOperationException(
                $"enrichment item {itemId} cannot transition {item.State} → ENRICHING");
        item.State = EnrichmentItemState.Enriching;
        await _audit.LogAsync("EnrichmentItemEnriching", actor, Correlation(),
            entityRef: item.ModuleKey,
            previousState: EnrichmentItemState.Queued,
            newState: EnrichmentItemState.Enriching,
            ct: ct);
        await _db.SaveChangesAsync(ct);
        return item;
    }

    /// <summary>QUEUED|ENRICHING → RESOLVED — enrichment verified complete.</summary>
    public async Task<ModuleEnrichmentItemEntity> ResolveAsync(
        Guid itemId, string? notes, string actor, CancellationToken ct = default)
        => await TransitionAsync(itemId, EnrichmentItemState.Resolved, notes, actor,
            "EnrichmentItemResolved", ct);

    /// <summary>QUEUED|ENRICHING → WAIVED — enrichment consciously waived with notes.</summary>
    public async Task<ModuleEnrichmentItemEntity> WaiveAsync(
        Guid itemId, string? notes, string actor, CancellationToken ct = default)
        => await TransitionAsync(itemId, EnrichmentItemState.Waived, notes, actor,
            "EnrichmentItemWaived", ct);

    /// <summary>
    /// Fail-closed orphan detection: every capability must resolve to at least
    /// one production-active module (production_status IN ('validated','production')).
    /// A capability resolving to zero active modules cannot serve a production
    /// resolution — it is reported (and audited), never silently dropped.
    /// </summary>
    public async Task<OrphanReport> OrphansAsync(string actor = "system", CancellationToken ct = default)
    {
        var modules = await _db.ModuleCatalog.ToListAsync(ct);
        var known = modules.Select(m => m.ModuleKey)
            .ToHashSet(StringComparer.OrdinalIgnoreCase);
        var active = modules
            .Where(m => m.ProductionStatus is "validated" or "production")
            .Select(m => m.ModuleKey)
            .ToHashSet(StringComparer.OrdinalIgnoreCase);

        var orphans = new List<OrphanedCapability>();
        foreach (var capability in await _db.Capabilities.OrderBy(c => c.CapabilityKey).ToListAsync(ct))
        {
            var declared = TemplateResolver.ParseStringList(capability.ModuleKeysJson);
            if (declared.Any(active.Contains))
                continue;
            orphans.Add(new OrphanedCapability(
                capability.CapabilityKey,
                declared,
                declared.Where(k => !known.Contains(k)).ToList(),
                declared.Where(k => known.Contains(k) && !active.Contains(k)).ToList()));
        }

        if (orphans.Count > 0)
        {
            await _audit.LogAsync("EnrichmentOrphansDetected", actor, Correlation(),
                entityRef: "registry.capabilities",
                detailJson: JsonSerializer.Serialize(new
                {
                    count = orphans.Count,
                    capabilities = orphans.Select(o => o.CapabilityKey)
                }),
                ct: ct);
            await _db.SaveChangesAsync(ct);
        }

        return new OrphanReport(orphans.Count == 0, orphans);
    }

    private async Task<ModuleEnrichmentItemEntity> TransitionAsync(
        Guid itemId, string target, string? notes, string actor,
        string auditAction, CancellationToken ct)
    {
        var item = await RequireAsync(itemId, ct);
        if (!EnrichmentItemState.IsOpen(item.State))
            throw new InvalidOperationException(
                $"enrichment item {itemId} is already {item.State} — terminal states cannot change");
        var previous = item.State;
        item.State = target;
        item.ResolvedAt = DateTime.UtcNow;
        item.ResolutionNotes = notes;
        await _audit.LogAsync(auditAction, actor, Correlation(),
            entityRef: item.ModuleKey,
            previousState: previous,
            newState: target,
            detailJson: JsonSerializer.Serialize(new { notes }),
            ct: ct);
        await _db.SaveChangesAsync(ct);
        return item;
    }

    private async Task<ModuleEnrichmentItemEntity> RequireAsync(Guid itemId, CancellationToken ct)
        => await _db.Set<ModuleEnrichmentItemEntity>().FirstOrDefaultAsync(i => i.ItemId == itemId, ct)
           ?? throw new InvalidOperationException($"enrichment item {itemId} not found");
}
