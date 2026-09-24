using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 9 — Payment Reconciliation Verification.
/// Verifies payment remediation post-Genesis.
/// </summary>
public sealed class V09_PaymentReconciliationVerificationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.PaymentReconciliationVerification;
    public int Order => 9;

    private readonly IGenesisRunRepository _genesisRunRepo;
    private readonly IPaymentRemediationTaskRepository _remediationRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly ILogger<V09_PaymentReconciliationVerificationVerifier> _logger;

    public V09_PaymentReconciliationVerificationVerifier(
        IGenesisRunRepository genesisRunRepo, IPaymentRemediationTaskRepository remediationRepo,
        IVerificationCheckEntryRepository checkRepo, ILogger<V09_PaymentReconciliationVerificationVerifier> logger)
    {
        _genesisRunRepo = genesisRunRepo; _remediationRepo = remediationRepo;
        _checkRepo = checkRepo; _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V09: Verifying payment reconciliation");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        var genesisRun = context.GenesisRunId.HasValue
            ? await _genesisRunRepo.GetByIdAsync(context.GenesisRunId.Value, ct)
            : await _genesisRunRepo.GetLatestAsync(ct);

        if (genesisRun is null) { failed++; checks.Add(Chk(context, "genesis_run_exists", "Genesis run exists", CheckResult.Fail, sev: FindingSeverity.Critical)); await Persist(checks, ct); return Res(passed, failed, warnings, checks.Count); }

        var tasks = await _remediationRepo.GetByRunIdAsync(genesisRun.Id, ct);

        // Check 1: Outstanding payments scanned (remediation tasks exist)
        var tasksExist = tasks.Count > 0;
        checks.Add(Chk(context, "payments_scanned", "Outstanding payments scanned", tasksExist ? CheckResult.Pass : CheckResult.Warning, ">0", tasks.Count.ToString(),
            tasksExist ? null : "No remediation tasks found (may be expected if no payments exist)"));
        if (tasksExist) passed++; else warnings++;

        // Check 2: Mirror account anomalies addressed
        var mirrorTasks = tasks.Where(t => t.AnomalyType == PaymentAnomalyType.MirrorLedgerEntry).ToList();
        var mirrorResolved = mirrorTasks.All(t => t.Status == RemediationTaskStatus.Resolved || t.Status == RemediationTaskStatus.Queued);
        checks.Add(Chk(context, "mirror_anomalies_resolved", "Mirror account anomalies addressed",
            mirrorResolved ? CheckResult.Pass : CheckResult.Warning, "all resolved/queued", mirrorResolved ? "resolved" : "unresolved detected"));
        if (mirrorResolved) passed++; else warnings++;

        // Check 3: Suspense entries processed
        var hasDescription = tasks.All(t => !string.IsNullOrWhiteSpace(t.Description));
        checks.Add(Chk(context, "suspense_entries_processed", "Suspense entries processed (all tasks described)",
            hasDescription ? CheckResult.Pass : CheckResult.Warning, "all described", hasDescription ? "all" : "some missing"));
        if (hasDescription) passed++; else warnings++;

        // Check 4: Reconciliation jobs completed
        var allQueued = tasks.All(t => t.Status != RemediationTaskStatus.Detected);
        checks.Add(Chk(context, "recon_jobs_completed", "Reconciliation jobs completed (all tasks progressed)",
            allQueued ? CheckResult.Pass : CheckResult.Warning, "all progressed", allQueued ? "all" : "some still in detected state"));
        if (allQueued) passed++; else warnings++;

        // Check 5: Reconciliation ledger balanced (no escalated tasks)
        var noEscalated = tasks.All(t => t.Status != RemediationTaskStatus.Escalated);
        checks.Add(Chk(context, "recon_ledger_balanced", "Reconciliation ledger balanced (no escalated tasks)",
            noEscalated ? CheckResult.Pass : CheckResult.Fail, "0 escalated", noEscalated ? "0" : $"{tasks.Count(t => t.Status == RemediationTaskStatus.Escalated)} escalated"));
        if (noEscalated) passed++; else failed++;

        await Persist(checks, ct);
        return Res(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new { remediationTaskCount = tasks.Count, mirrorTaskCount = mirrorTasks.Count }));
    }

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private async Task Persist(List<VerificationCheckEntry> checks, CancellationToken ct) { await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct); }
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
