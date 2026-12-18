using System.Text.Json;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 17 — Final Status Calculation.
/// Calculates final system state per domain.
/// </summary>
public sealed class V17_FinalStatusCalculationVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.FinalStatusCalculation;
    public int Order => 17;

    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly IVerificationAuditRepository _auditRepo;
    private readonly ILogger<V17_FinalStatusCalculationVerifier> _logger;

    public V17_FinalStatusCalculationVerifier(
        IVerificationCheckEntryRepository checkRepo,
        IVerificationAuditRepository auditRepo,
        ILogger<V17_FinalStatusCalculationVerifier> logger)
    {
        _checkRepo = checkRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V17: Calculating final verification status");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        // Gather all check entries from previous sections
        var allChecks = await _checkRepo.GetByRunIdAsync(context.RunId, ct);
        var totalChecks = allChecks.Count;
        var passedChecks = allChecks.Count(c => c.Result == CheckResult.Pass);
        var warningChecks = allChecks.Count(c => c.Result == CheckResult.Warning);
        var failedChecks = allChecks.Count(c => c.Result == CheckResult.Fail);

        // Domain-level aggregation
        var domains = allChecks.GroupBy(c => c.Section).Select(g => new
        {
            Section = g.Key,
            Passed = g.Count(c => c.Result == CheckResult.Pass),
            Warnings = g.Count(c => c.Result == CheckResult.Warning),
            Failed = g.Count(c => c.Result == CheckResult.Fail),
            Total = g.Count()
        }).OrderBy(d => (int)d.Section).ToList();

        // Check 1: Overall pass rate
        var passRate = totalChecks > 0 ? (double)passedChecks / totalChecks * 100 : 0;
        var passRateOk = passRate >= 70;
        checks.Add(Chk(context, "overall_pass_rate", $"Overall check pass rate: {passRate:F1}%",
            passRateOk ? (passRate >= 90 ? CheckResult.Pass : CheckResult.Warning) : CheckResult.Fail,
            ">=70%", $"{passRate:F1}%"));
        if (passRate >= 90) passed++; else if (passRateOk) warnings++; else failed++;

        // Check 2: No critical failures
        var criticalFailures = allChecks.Where(c => c.Result == CheckResult.Fail && c.Severity == FindingSeverity.Critical).ToList();
        var noCritical = criticalFailures.Count == 0;
        checks.Add(Chk(context, "no_critical_failures", "No critical failures detected",
            noCritical ? CheckResult.Pass : CheckResult.Fail,
            "0", criticalFailures.Count.ToString(),
            noCritical ? null : $"{criticalFailures.Count} critical failures found", noCritical ? null : FindingSeverity.Critical));
        if (noCritical) passed++; else failed++;

        // Check 3: Calculate final state classification
        FinalVerificationState finalState;
        if (failedChecks == 0 && warningChecks == 0)
            finalState = FinalVerificationState.GenesisSuccessful;
        else if (failedChecks == 0)
            finalState = FinalVerificationState.GenesisSuccessfulWithWarnings;
        else if (passedChecks > failedChecks)
            finalState = FinalVerificationState.GenesisPartialSuccess;
        else
            finalState = FinalVerificationState.GenesisFailed;

        checks.Add(Chk(context, "final_state_classification", $"Final state: {finalState}",
            finalState == FinalVerificationState.GenesisSuccessful ? CheckResult.Pass
            : finalState == FinalVerificationState.GenesisSuccessfulWithWarnings ? CheckResult.Warning
            : CheckResult.Fail,
            "GenesisSuccessful", finalState.ToString()));
        if (finalState == FinalVerificationState.GenesisSuccessful) passed++;
        else if (finalState == FinalVerificationState.GenesisSuccessfulWithWarnings) warnings++;
        else failed++;

        // Audit the final status
        await _auditRepo.AddAsync(VerificationAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "FinalStatusCalculated", "VerificationRun", context.RunId,
            finalState.ToString(), failedChecks == 0,
            JsonSerializer.Serialize(new { finalState = finalState.ToString(), totalChecks, passedChecks, warningChecks, failedChecks, passRate = $"{passRate:F1}%", criticalFailureCount = criticalFailures.Count }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct);
        return Res(passed, failed, warnings, checks.Count,
            JsonSerializer.Serialize(new
            {
                finalState = finalState.ToString(),
                totalChecks, passedChecks, warningChecks, failedChecks,
                passRate = $"{passRate:F1}%",
                criticalFailureCount = criticalFailures.Count,
                domains = domains.Select(d => new { section = d.Section.ToString(), passed = d.Passed, warnings = d.Warnings, failed = d.Failed, total = d.Total })
            }));
    }

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
