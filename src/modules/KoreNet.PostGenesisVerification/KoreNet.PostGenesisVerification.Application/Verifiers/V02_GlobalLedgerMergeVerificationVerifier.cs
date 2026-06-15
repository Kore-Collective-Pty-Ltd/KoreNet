using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 2 — Global Ledger Merge Verification.
/// Validates the ledger merge completed successfully.
/// </summary>
public sealed class V02_GlobalLedgerMergeVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.GlobalLedgerMergeVerification;
    public int Order => 2;

    private readonly IGenesisRunRepository _genesisRunRepo;
    private readonly ILedgerMergeJobRepository _ledgerMergeRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly IVerificationAuditRepository _auditRepo;
    private readonly ILogger<V02_GlobalLedgerMergeVerificationVerifier> _logger;

    public V02_GlobalLedgerMergeVerificationVerifier(
        IGenesisRunRepository genesisRunRepo,
        ILedgerMergeJobRepository ledgerMergeRepo,
        IVerificationCheckEntryRepository checkRepo,
        IVerificationAuditRepository auditRepo,
        ILogger<V02_GlobalLedgerMergeVerificationVerifier> logger)
    {
        _genesisRunRepo = genesisRunRepo;
        _ledgerMergeRepo = ledgerMergeRepo;
        _checkRepo = checkRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V02: Verifying global ledger merge");

        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var genesisRun = context.GenesisRunId.HasValue
            ? await _genesisRunRepo.GetByIdAsync(context.GenesisRunId.Value, ct)
            : await _genesisRunRepo.GetLatestAsync(ct);

        if (genesisRun is null)
        {
            checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
                "genesis_run_exists", "Genesis run exists for merge verification",
                CheckResult.Fail, "exists", "not found", "No Genesis run found", FindingSeverity.Critical));
            failed++;
            await PersistChecks(checks, ct);
            return BuildResult(passed, failed, warnings, checks.Count, "No Genesis run found");
        }

        var mergeJobs = await _ledgerMergeRepo.GetByRunIdAsync(genesisRun.Id, ct);

        // Check 1: ledger_merge_job exists
        var jobsExist = mergeJobs.Count > 0;
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "ledger_merge_job_exists", "Ledger merge jobs exist",
            jobsExist ? CheckResult.Pass : CheckResult.Fail,
            ">0", mergeJobs.Count.ToString(),
            jobsExist ? null : "No ledger merge jobs found", jobsExist ? null : FindingSeverity.Critical));
        if (jobsExist) passed++; else failed++;

        // Check 2: All ledger_merge_job status = COMPLETE
        var allComplete = mergeJobs.All(j => j.Status == LedgerMergeStatus.Completed);
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "all_merge_jobs_complete", "All ledger merge jobs completed",
            allComplete ? CheckResult.Pass : CheckResult.Fail,
            "all Completed", allComplete ? "all Completed" : $"{mergeJobs.Count(j => j.Status != LedgerMergeStatus.Completed)} incomplete",
            allComplete ? null : "Some merge jobs are not completed", allComplete ? null : FindingSeverity.High));
        if (allComplete) passed++; else failed++;

        // Check 3: ledger_merge_results stored (ResultJson present)
        var allHaveResults = mergeJobs.All(j => !string.IsNullOrWhiteSpace(j.ResultJson));
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "merge_results_stored", "Ledger merge results stored",
            allHaveResults ? CheckResult.Pass : CheckResult.Warning,
            "all have results", allHaveResults ? "all have results" : $"{mergeJobs.Count(j => string.IsNullOrWhiteSpace(j.ResultJson))} missing results",
            allHaveResults ? null : "Some merge jobs missing result data", allHaveResults ? null : FindingSeverity.Low));
        if (allHaveResults) passed++; else warnings++;

        // Check 4: No merge conflicts unresolved (status != Failed)
        var noConflicts = mergeJobs.All(j => j.Status != LedgerMergeStatus.Failed);
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "no_merge_conflicts_unresolved", "No merge conflicts unresolved",
            noConflicts ? CheckResult.Pass : CheckResult.Fail,
            "no failures", noConflicts ? "no failures" : $"{mergeJobs.Count(j => j.Status == LedgerMergeStatus.Failed)} failed",
            noConflicts ? null : "Unresolved merge conflicts detected", noConflicts ? null : FindingSeverity.Critical));
        if (noConflicts) passed++; else failed++;

        // Check 5: All 6 ledger types merged
        var expectedTypes = new[] { LedgerType.Treasury, LedgerType.Vault, LedgerType.Settlement, LedgerType.Correspondent, LedgerType.Liquidity, LedgerType.Suspense };
        var mergedTypes = mergeJobs.Select(j => j.LedgerType).Distinct().ToList();
        var allTypesMerged = expectedTypes.All(t => mergedTypes.Contains(t));
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "all_ledger_types_merged", "All 6 ledger types merged",
            allTypesMerged ? CheckResult.Pass : CheckResult.Fail,
            "6", mergedTypes.Count.ToString(),
            allTypesMerged ? null : $"Missing: {string.Join(", ", expectedTypes.Where(t => !mergedTypes.Contains(t)))}",
            allTypesMerged ? null : FindingSeverity.High));
        if (allTypesMerged) passed++; else failed++;

        // Check 6: Ledger naming normalized (all have MergeStrategyJson)
        var allNormalized = mergeJobs.All(j => !string.IsNullOrWhiteSpace(j.MergeStrategyJson));
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "ledger_naming_normalized", "Ledger naming normalized (merge strategy present)",
            allNormalized ? CheckResult.Pass : CheckResult.Warning,
            "all have strategy", allNormalized ? "all have strategy" : "some missing",
            allNormalized ? null : "Some merge jobs missing merge strategy", allNormalized ? null : FindingSeverity.Low));
        if (allNormalized) passed++; else warnings++;

        // Check 7: Ledger ownership assigned (RunId links to valid Genesis run)
        var ownershipAssigned = mergeJobs.All(j => j.RunId == genesisRun.Id);
        checks.Add(VerificationCheckEntry.Create(context.TenantId, context.RunId, Section,
            "ledger_ownership_assigned", "Ledger ownership assigned to Genesis run",
            ownershipAssigned ? CheckResult.Pass : CheckResult.Fail,
            genesisRun.Id.ToString(), ownershipAssigned ? "all assigned" : "mismatch"));
        if (ownershipAssigned) passed++; else failed++;

        await PersistChecks(checks, ct);
        return BuildResult(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { genesisRunId = genesisRun.Id, mergeJobCount = mergeJobs.Count, allComplete, allTypesMerged }));
    }

    private async Task PersistChecks(List<VerificationCheckEntry> checks, CancellationToken ct)
    {
        await _checkRepo.AddRangeAsync(checks, ct);
        await _checkRepo.SaveChangesAsync(ct);
    }

    private SectionVerificationResult BuildResult(int passed, int failed, int warnings, int total, string? detail)
    {
        var status = failed > 0 ? VerificationSectionStatus.Failed
            : warnings > 0 ? VerificationSectionStatus.PassedWithWarnings
            : VerificationSectionStatus.Passed;
        return new SectionVerificationResult { Section = Section, Status = status, ChecksPassed = passed, ChecksFailed = failed, ChecksWarning = warnings, TotalChecks = total, DetailJson = detail };
    }
}
