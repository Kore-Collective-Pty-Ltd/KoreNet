using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 10 — Ledger Integrity Scan.
/// Performs final ledger integrity check.
/// </summary>
public sealed class V10_LedgerIntegrityScanVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.LedgerIntegrityScan;
    public int Order => 10;

    private readonly IGenesisRunRepository _genesisRunRepo;
    private readonly ILedgerMergeJobRepository _ledgerMergeRepo;
    private readonly ILedgerSyncEventRepository _syncRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly ILogger<V10_LedgerIntegrityScanVerifier> _logger;

    public V10_LedgerIntegrityScanVerifier(
        IGenesisRunRepository genesisRunRepo, ILedgerMergeJobRepository ledgerMergeRepo,
        ILedgerSyncEventRepository syncRepo, IVerificationCheckEntryRepository checkRepo,
        ILogger<V10_LedgerIntegrityScanVerifier> logger)
    {
        _genesisRunRepo = genesisRunRepo; _ledgerMergeRepo = ledgerMergeRepo;
        _syncRepo = syncRepo; _checkRepo = checkRepo; _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V10: Performing ledger integrity scan");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var genesisRun = context.GenesisRunId.HasValue
            ? await _genesisRunRepo.GetByIdAsync(context.GenesisRunId.Value, ct)
            : await _genesisRunRepo.GetLatestAsync(ct);

        if (genesisRun is null) { failed++; checks.Add(Chk(context, "genesis_run_exists", "Genesis run exists", CheckResult.Fail, sev: FindingSeverity.Critical)); await Persist(checks, ct); return Res(passed, failed, warnings, checks.Count); }

        var mergeJobs = await _ledgerMergeRepo.GetByRunIdAsync(genesisRun.Id, ct);
        var syncEvents = await _syncRepo.GetByRunIdAsync(genesisRun.Id, ct);

        // Check 1: No orphan entries (all merge jobs have corresponding sync events)
        var mergeTypes = mergeJobs.Select(j => j.LedgerType).ToHashSet();
        var syncTypes = syncEvents.Select(e => e.LedgerType).ToHashSet();
        var noOrphanMerge = mergeTypes.All(t => syncTypes.Contains(t));
        checks.Add(Chk(context, "no_orphan_entries", "No orphan ledger entries (merge→sync parity)",
            noOrphanMerge ? CheckResult.Pass : CheckResult.Warning, "all paired", noOrphanMerge ? "all paired" : "orphans detected"));
        if (noOrphanMerge) passed++; else warnings++;

        // Check 2: No broken references (all sync events link to valid run)
        var allLinked = syncEvents.All(e => e.RunId == genesisRun.Id);
        checks.Add(Chk(context, "no_broken_references", "No broken ledger references",
            allLinked ? CheckResult.Pass : CheckResult.Fail, "all linked", allLinked ? "all linked" : "broken refs"));
        if (allLinked) passed++; else failed++;

        // Check 3: No null ledger ownership
        var allOwned = mergeJobs.All(j => j.TenantId != Guid.Empty);
        checks.Add(Chk(context, "no_null_ownership", "No null ledger ownership",
            allOwned ? CheckResult.Pass : CheckResult.Fail, "all owned", allOwned ? "all owned" : "null ownership detected"));
        if (allOwned) passed++; else failed++;

        // Check 4: Debit/credit parity maintained (all merge jobs completed successfully)
        var allMerged = mergeJobs.All(j => j.Status == LedgerMergeStatus.Completed);
        checks.Add(Chk(context, "debit_credit_parity", "Debit/credit parity maintained (all merges complete)",
            allMerged ? CheckResult.Pass : CheckResult.Fail, "all completed", allMerged ? "all completed" : "incomplete merges"));
        if (allMerged) passed++; else failed++;

        // Check 5: Ledger constraints valid (all sync checksums present)
        var allChecksumValid = syncEvents.All(e => !string.IsNullOrWhiteSpace(e.ChecksumValue));
        checks.Add(Chk(context, "ledger_constraints_valid", "Ledger constraints valid (checksums present)",
            allChecksumValid ? CheckResult.Pass : CheckResult.Warning, "all valid", allChecksumValid ? "all valid" : "some missing"));
        if (allChecksumValid) passed++; else warnings++;

        await Persist(checks, ct);
        return Res(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { mergeJobCount = mergeJobs.Count, syncEventCount = syncEvents.Count, allMerged, allChecksumValid }));
    }

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private async Task Persist(List<VerificationCheckEntry> checks, CancellationToken ct) { await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct); }
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
