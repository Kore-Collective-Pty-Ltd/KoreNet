using System.Text.Json;
using KoreNet.PostGenesisVerification.Core.Entities;
using KoreNet.PostGenesisVerification.Core.Enums;
using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Application.Verifiers;

/// <summary>
/// Section 18 — Final Output Report.
/// Generates consolidated verification report.
/// </summary>
public sealed class V18_FinalOutputReportVerifier : ISectionVerifier
{
    public VerificationSection Section => VerificationSection.FinalOutputReport;
    public int Order => 18;

    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly IVerificationReportRepository _reportRepo;
    private readonly IVerificationAuditRepository _auditRepo;
    private readonly ILogger<V18_FinalOutputReportVerifier> _logger;

    public V18_FinalOutputReportVerifier(
        IVerificationCheckEntryRepository checkRepo,
        IVerificationReportRepository reportRepo,
        IVerificationAuditRepository auditRepo,
        ILogger<V18_FinalOutputReportVerifier> logger)
    {
        _checkRepo = checkRepo;
        _reportRepo = reportRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionVerificationResult> VerifyAsync(VerificationContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("V18: Generating final output report");
        var checks = new List<VerificationCheckEntry>();
        int passed = 0, failed = 0, warnings = 0;

        // Gather all check entries from all sections
        var allChecks = await _checkRepo.GetByRunIdAsync(context.RunId, ct);
        var totalChecks = allChecks.Count;
        var passedChecks = allChecks.Count(c => c.Result == CheckResult.Pass);
        var warningChecks = allChecks.Count(c => c.Result == CheckResult.Warning);
        var failedChecks = allChecks.Count(c => c.Result == CheckResult.Fail);

        // Determine final state
        FinalVerificationState finalState;
        if (failedChecks == 0 && warningChecks == 0)
            finalState = FinalVerificationState.GenesisSuccessful;
        else if (failedChecks == 0)
            finalState = FinalVerificationState.GenesisSuccessfulWithWarnings;
        else if (passedChecks > failedChecks)
            finalState = FinalVerificationState.GenesisPartialSuccess;
        else
            finalState = FinalVerificationState.GenesisFailed;

        // Build domain summaries
        var domainSummaries = allChecks
            .GroupBy(c => c.Section)
            .OrderBy(g => (int)g.Key)
            .Select(g => new
            {
                section = g.Key.ToString(),
                sectionId = (int)g.Key,
                passed = g.Count(c => c.Result == CheckResult.Pass),
                warnings = g.Count(c => c.Result == CheckResult.Warning),
                failed = g.Count(c => c.Result == CheckResult.Fail),
                total = g.Count(),
                status = g.Any(c => c.Result == CheckResult.Fail) ? "FAILED"
                    : g.Any(c => c.Result == CheckResult.Warning) ? "PASSED_WITH_WARNINGS"
                    : "PASSED"
            }).ToList();

        // Build findings list
        var findings = allChecks
            .Where(c => c.Result != CheckResult.Pass)
            .Select(c => new
            {
                section = c.Section.ToString(),
                check = c.CheckName,
                result = c.Result.ToString(),
                severity = c.Severity?.ToString(),
                expected = c.ExpectedValue,
                actual = c.ActualValue,
                finding = c.FindingMessage
            }).ToList();

        // Generate consolidated report
        var reportContent = new
        {
            runId = context.RunId,
            tenantId = context.TenantId,
            correlationId = context.CorrelationId,
            genesisRunId = context.GenesisRunId,
            generatedAt = DateTime.UtcNow,
            finalState = finalState.ToString(),
            summary = new
            {
                totalChecks,
                passedChecks,
                warningChecks,
                failedChecks,
                passRate = totalChecks > 0 ? $"{(double)passedChecks / totalChecks * 100:F1}%" : "N/A"
            },
            domains = domainSummaries,
            findings,
            sections = new
            {
                genesisExecution = domainSummaries.FirstOrDefault(d => d.sectionId == 1),
                ledgerMerge = domainSummaries.FirstOrDefault(d => d.sectionId == 2),
                ledgerSync = domainSummaries.FirstOrDefault(d => d.sectionId == 3),
                treasury = domainSummaries.FirstOrDefault(d => d.sectionId == 4),
                vaultHydration = domainSummaries.FirstOrDefault(d => d.sectionId == 5),
                corridorActivation = domainSummaries.FirstOrDefault(d => d.sectionId == 6),
                accountStructure = domainSummaries.FirstOrDefault(d => d.sectionId == 7),
                signatoryAuthority = domainSummaries.FirstOrDefault(d => d.sectionId == 8),
                paymentReconciliation = domainSummaries.FirstOrDefault(d => d.sectionId == 9),
                ledgerIntegrity = domainSummaries.FirstOrDefault(d => d.sectionId == 10),
                postgresqlHealth = domainSummaries.FirstOrDefault(d => d.sectionId == 11),
                azureServices = domainSummaries.FirstOrDefault(d => d.sectionId == 12),
                apiHealth = domainSummaries.FirstOrDefault(d => d.sectionId == 13),
                workerSystem = domainSummaries.FirstOrDefault(d => d.sectionId == 14),
                observability = domainSummaries.FirstOrDefault(d => d.sectionId == 15),
                globalTopology = domainSummaries.FirstOrDefault(d => d.sectionId == 16),
                finalStatus = domainSummaries.FirstOrDefault(d => d.sectionId == 17)
            }
        };

        var reportJson = JsonSerializer.Serialize(reportContent, new JsonSerializerOptions { WriteIndented = true });

        // Generate CSV
        var csvLines = new List<string> { "Section,Check,Result,Severity,Expected,Actual,Finding" };
        foreach (var c in allChecks.OrderBy(c => (int)c.Section).ThenBy(c => c.CheckName))
        {
            csvLines.Add($"{c.Section},{c.CheckName},{c.Result},{c.Severity?.ToString() ?? "N/A"},{Escape(c.ExpectedValue)},{Escape(c.ActualValue)},{Escape(c.FindingMessage)}");
        }
        var csv = string.Join("\n", csvLines);

        // Idempotent: check if report already exists
        var existingReport = await _reportRepo.GetByRunAndTypeAsync(context.RunId, "ConsolidatedVerificationReport", ct);
        if (existingReport is null)
        {
            var report = VerificationReport.Create(
                context.TenantId, context.RunId,
                "ConsolidatedVerificationReport",
                "KORENET Post-Genesis Verification — Consolidated Report",
                finalState, reportJson, csv);
            await _reportRepo.AddAsync(report, ct);
            await _reportRepo.SaveChangesAsync(ct);
        }

        checks.Add(Chk(context, "report_generated", "Consolidated verification report generated", CheckResult.Pass, "generated", "generated"));
        passed++;

        checks.Add(Chk(context, "report_persisted", "Report persisted to PostgreSQL", CheckResult.Pass, "persisted", "persisted"));
        passed++;

        checks.Add(Chk(context, "csv_generated", "CSV export generated", CheckResult.Pass, "generated", "generated"));
        passed++;

        await _auditRepo.AddAsync(VerificationAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "FinalReportGenerated", "VerificationReport", context.RunId,
            finalState.ToString(), true,
            JsonSerializer.Serialize(new { finalState = finalState.ToString(), totalChecks, domainCount = domainSummaries.Count, findingCount = findings.Count }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        await _checkRepo.AddRangeAsync(checks, ct); await _checkRepo.SaveChangesAsync(ct);
        return Res(passed, failed, warnings, checks.Count, reportJson);
    }

    private static string Escape(string? val) => val is null ? "" : $"\"{val.Replace("\"", "\"\"")}\"";

    private VerificationCheckEntry Chk(VerificationContext ctx, string name, string desc, CheckResult result, string? expected = null, string? actual = null, string? msg = null, FindingSeverity? sev = null)
        => VerificationCheckEntry.Create(ctx.TenantId, ctx.RunId, Section, name, desc, result, expected, actual, msg, sev);
    private SectionVerificationResult Res(int p, int f, int w, int t, string? d = null) => new() { Section = Section, Status = f > 0 ? VerificationSectionStatus.Failed : w > 0 ? VerificationSectionStatus.PassedWithWarnings : VerificationSectionStatus.Passed, ChecksPassed = p, ChecksFailed = f, ChecksWarning = w, TotalChecks = t, DetailJson = d };
}
