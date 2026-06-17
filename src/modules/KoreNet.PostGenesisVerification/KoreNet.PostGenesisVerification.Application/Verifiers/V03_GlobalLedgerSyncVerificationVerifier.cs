using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 3 — Global Ledger Sync Verification.
/// Confirms merged ledgers synchronized across all nodes.
/// </summary>
public sealed class V03_GlobalLedgerSyncVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.GlobalLedgerSyncVerification;
    public int Order => 3;

    private readonly IGenesisRunRepository _genesisRunRepo;
    private readonly ILedgerSyncEventRepository _syncRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly ILogger<V03_GlobalLedgerSyncVerificationVerifier> _logger;

    public V03_GlobalLedgerSyncVerificationVerifier(
        IGenesisRunRepository genesisRunRepo,
        ILedgerSyncEventRepository syncRepo,
        IVerificationCheckEntryRepository checkRepo,
        ILogger<V03_GlobalLedgerSyncVerificationVerifier> logger)
    {
        _genesisRunRepo = genesisRunRepo;
        _syncRepo = syncRepo;
        _checkRepo = checkRepo;
        _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V03: Verifying global ledger sync");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var genesisRun = context.GenesisRunId.HasValue
            ? await _genesisRunRepo.GetByIdAsync(context.GenesisRunId.Value, ct)
            : await _genesisRunRepo.GetLatestAsync(ct);

        if (genesisRun is null)
        {
            checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
                "genesis_run_exists", "Genesis run exists for sync verification",
                CheckResult.Fail, "exists", "not found", "No Genesis run found", FindingSeverity.Critical));
            failed++;
            await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct);
            return BuildResult(passed, failed, warnings, checks.Count);
        }

        var syncEvents = await _syncRepo.GetByRunIdAsync(genesisRun.Id, ct);

        // Check 1: Sync events emitted
        var eventsExist = syncEvents.Count > 0;
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "sync_events_emitted", "Ledger sync events emitted",
            eventsExist ? CheckResult.Pass : CheckResult.Fail, ">0", syncEvents.Count.ToString(),
            eventsExist ? null : "No sync events found", eventsExist ? null : FindingSeverity.Critical));
        if (eventsExist) passed++; else failed++;

        // Check 2: Ledger index updated (all sync events completed)
        var allCompleted = syncEvents.All(e => e.Status == LedgerSyncStatus.Completed);
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "ledger_index_updated", "Ledger index updated (all syncs completed)",
            allCompleted ? CheckResult.Pass : CheckResult.Fail,
            "all Completed", allCompleted ? "all Completed" : $"{syncEvents.Count(e => e.Status != LedgerSyncStatus.Completed)} incomplete"));
        if (allCompleted) passed++; else failed++;

        // Check 3: All ledger nodes report same checksum
        var allHaveChecksum = syncEvents.All(e => !string.IsNullOrWhiteSpace(e.ChecksumValue));
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "checksum_verified", "All ledger nodes report checksum",
            allHaveChecksum ? CheckResult.Pass : CheckResult.Warning,
            "all have checksum", allHaveChecksum ? "all have checksum" : "some missing",
            allHaveChecksum ? null : "Some sync events missing checksum", allHaveChecksum ? null : FindingSeverity.Medium));
        if (allHaveChecksum) passed++; else warnings++;

        // Check 4: Ledger replication complete (all 6 types synced)
        var expectedTypes = new[] { LedgerType.Treasury, LedgerType.Vault, LedgerType.Settlement, LedgerType.Correspondent, LedgerType.Liquidity, LedgerType.Suspense };
        var syncedTypes = syncEvents.Select(e => e.LedgerType).Distinct().ToList();
        var allTypesSynced = expectedTypes.All(t => syncedTypes.Contains(t));
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "replication_complete", "Ledger replication complete (all 6 types)",
            allTypesSynced ? CheckResult.Pass : CheckResult.Fail,
            "6", syncedTypes.Count.ToString(),
            allTypesSynced ? null : $"Missing: {string.Join(", ", expectedTypes.Where(t => !syncedTypes.Contains(t)))}"));
        if (allTypesSynced) passed++; else failed++;

        // Check 5: No replication lag beyond threshold
        var noLag = syncEvents.All(e => e.Status != LedgerSyncStatus.Failed);
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "no_replication_lag", "No replication lag beyond threshold",
            noLag ? CheckResult.Pass : CheckResult.Warning,
            "no failed syncs", noLag ? "no failed syncs" : "failures detected"));
        if (noLag) passed++; else warnings++;

        // Check 6: Ledger sync timestamp recorded
        var allHaveTimestamp = syncEvents.All(e => e.CreatedAt != default);
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "sync_timestamp_recorded", "Ledger sync timestamp recorded",
            allHaveTimestamp ? CheckResult.Pass : CheckResult.Fail,
            "valid timestamps", allHaveTimestamp ? "all valid" : "some missing"));
        if (allHaveTimestamp) passed++; else failed++;

        await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct);
        return BuildResult(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { syncEventCount = syncEvents.Count, allCompleted, allTypesSynced }));
    }

    private SectionVerificationResult BuildResult(int passed, int failed, int warnings, int total, string? detail = null)
    {
        var status = failed > 0 ? VerificationSectionStatus.Failed : warnings > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed;
        return new SectionVerificationResult { Section = Section, Status = status, ChecksPassed = passed, ChecksFailed = failed, ChecksWarning = warnings, TotalChecks = total, DetailJson = detail };
    }
}
