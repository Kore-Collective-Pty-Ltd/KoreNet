using System.Text;
using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Services;

/// <summary>
/// Section 24 — Reporting.
/// Generates all 9 required readiness reports from a completed run.
/// </summary>
public sealed class ReadinessReportGenerator : IReadinessReportGenerator
{
    private readonly IReadinessRunRepository _runRepo;
    private readonly IReadinessCheckResultRepository _checkResultRepo;
    private readonly IDomainReadinessResultRepository _domainResultRepo;
    private readonly IRemediationRecordRepository _remediationRepo;
    private readonly IReadinessReportRepository _reportRepo;
    private readonly ILogger<ReadinessReportGenerator> _logger;

    public ReadinessReportGenerator(
        IReadinessRunRepository runRepo,
        IReadinessCheckResultRepository checkResultRepo,
        IDomainReadinessResultRepository domainResultRepo,
        IRemediationRecordRepository remediationRepo,
        IReadinessReportRepository reportRepo,
        ILogger<ReadinessReportGenerator> logger)
    {
        _runRepo = runRepo;
        _checkResultRepo = checkResultRepo;
        _domainResultRepo = domainResultRepo;
        _remediationRepo = remediationRepo;
        _reportRepo = reportRepo;
        _logger = logger;
    }

    public async Task<IReadOnlyList<ReadinessReport>> GenerateAllReportsAsync(
        Guid tenantId, Guid runId, CancellationToken ct = default)
    {
        _logger.LogInformation("Generating all readiness reports for RunId={RunId}", runId);

        var reports = new List<ReadinessReport>();

        foreach (var reportType in Enum.GetValues<ReadinessReportType>())
        {
            var report = await GenerateReportAsync(tenantId, runId, reportType, ct);
            reports.Add(report);
        }

        _logger.LogInformation("Generated {Count} reports for RunId={RunId}", reports.Count, runId);
        return reports;
    }

    public async Task<ReadinessReport> GenerateReportAsync(
        Guid tenantId, Guid runId, ReadinessReportType reportType, CancellationToken ct = default)
    {
        var run = await _runRepo.GetByIdAsync(runId, ct);
        var domainResults = await _domainResultRepo.GetByRunIdAsync(runId, ct);
        var allChecks = await _checkResultRepo.GetByRunIdAsync(runId, ct);
        var remediations = await _remediationRepo.GetByRunIdAsync(runId, ct);

        var (title, contentJson, contentCsv) = reportType switch
        {
            ReadinessReportType.ExecutiveSummary =>
                GenerateExecutiveSummary(run, domainResults, allChecks, remediations),
            ReadinessReportType.TechnicalReadiness =>
                GenerateTechnicalReadiness(run, domainResults, allChecks),
            ReadinessReportType.StanlibOnboarding =>
                GenerateStanlibOnboarding(run, domainResults, allChecks),
            ReadinessReportType.TreasuryAndVault =>
                GenerateTreasuryAndVault(run, domainResults, allChecks),
            ReadinessReportType.CorridorAndCorrespondent =>
                GenerateCorridorAndCorrespondent(run, domainResults, allChecks),
            ReadinessReportType.LedgerMergePrecondition =>
                GenerateLedgerMerge(run, domainResults, allChecks),
            ReadinessReportType.PostgreSqlAndAzure =>
                GeneratePostgreSqlAndAzure(run, domainResults, allChecks),
            ReadinessReportType.RemediationRegister =>
                GenerateRemediationRegister(run, remediations),
            ReadinessReportType.GenesisGoNoGo =>
                GenerateGenesisGoNoGo(run, domainResults, allChecks, remediations),
            _ => ("Unknown Report", "{}", null)
        };

        var report = ReadinessReport.Create(
            tenantId, runId, reportType, title,
            run?.OverallClassification ?? ReadinessClassification.NotReady,
            contentJson, contentCsv);

        await _reportRepo.AddAsync(report, ct);
        await _reportRepo.SaveChangesAsync(ct);

        return report;
    }

    private static (string Title, string Json, string? Csv) GenerateExecutiveSummary(
        ReadinessRun? run, IReadOnlyList<DomainReadinessResult> domains,
        IReadOnlyList<ReadinessCheckResult> checks, IReadOnlyList<RemediationRecord> remediations)
    {
        var json = JsonSerializer.Serialize(new
        {
            reportTitle = "Executive Readiness Summary",
            generatedAt = DateTime.UtcNow,
            overallClassification = run?.OverallClassification.ToString() ?? "NOT_READY",
            readinessScore = run?.ReadinessScore ?? 0,
            totalChecks = run?.TotalChecks ?? 0,
            passedChecks = run?.PassedChecks ?? 0,
            warningChecks = run?.WarningChecks ?? 0,
            failedChecks = run?.FailedChecks ?? 0,
            blockerCount = run?.BlockerCount ?? 0,
            remediationCount = remediations.Count,
            unresolvedBlockers = remediations.Count(r => r.BlockerFlag && !r.IsResolved),
            domainSummary = domains.Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore,
                blockers = d.BlockerCount
            }),
            genesisDecision = run?.OverallClassification switch
            {
                ReadinessClassification.ReadyForGenesis => "PROCEED — All critical checks passed",
                ReadinessClassification.ReadyWithControlledExceptions => "PROCEED WITH CAUTION — Non-critical exceptions exist with controls",
                ReadinessClassification.ReadyWithMajorExceptions => "HOLD — Major exceptions require resolution",
                _ => "BLOCK — Critical failures prevent Genesis execution"
            }
        }, new JsonSerializerOptions { WriteIndented = true });

        return ("Executive Readiness Summary", json, null);
    }

    private static (string Title, string Json, string? Csv) GenerateTechnicalReadiness(
        ReadinessRun? run, IReadOnlyList<DomainReadinessResult> domains, IReadOnlyList<ReadinessCheckResult> checks)
    {
        var json = JsonSerializer.Serialize(new
        {
            reportTitle = "Technical Readiness Report",
            generatedAt = DateTime.UtcNow,
            runId = run?.Id,
            classification = run?.OverallClassification.ToString(),
            score = run?.ReadinessScore,
            domains = domains.Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore,
                total = d.TotalChecks,
                passed = d.PassedChecks,
                warnings = d.WarningChecks,
                failed = d.FailedChecks,
                blockers = d.BlockerCount
            }),
            failedChecks = checks.Where(c => c.Status == CheckStatus.Failed).Select(c => new
            {
                domain = c.Domain.ToString(),
                check = c.CheckName,
                entity = c.EntityReference,
                detail = c.StatusDetail,
                blocker = c.IsGenesisBlocker
            })
        }, new JsonSerializerOptions { WriteIndented = true });

        return ("Technical Readiness Report", json, null);
    }

    private static (string Title, string Json, string? Csv) GenerateStanlibOnboarding(
        ReadinessRun? run, IReadOnlyList<DomainReadinessResult> domains, IReadOnlyList<ReadinessCheckResult> checks)
    {
        var relevantDomains = new[] { ReadinessDomain.InstitutionOnboarding, ReadinessDomain.SignatoryAuthority,
            ReadinessDomain.AccountIssuance, ReadinessDomain.AccountNumberRegistration };

        var json = JsonSerializer.Serialize(new
        {
            reportTitle = "Stanlib Onboarding Readiness Report",
            generatedAt = DateTime.UtcNow,
            institution = "STANLIB",
            signatory = "Bryan Wayne Maiden",
            domains = domains.Where(d => relevantDomains.Contains(d.Domain)).Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore
            }),
            checks = checks.Where(c => relevantDomains.Contains(c.Domain)).Select(c => new
            {
                domain = c.Domain.ToString(),
                check = c.CheckName,
                status = c.Status.ToString(),
                detail = c.StatusDetail
            })
        }, new JsonSerializerOptions { WriteIndented = true });

        return ("Stanlib Onboarding Readiness Report", json, null);
    }

    private static (string Title, string Json, string? Csv) GenerateTreasuryAndVault(
        ReadinessRun? run, IReadOnlyList<DomainReadinessResult> domains, IReadOnlyList<ReadinessCheckResult> checks)
    {
        var relevantDomains = new[] { ReadinessDomain.TreasuryTopology, ReadinessDomain.VaultTopology, ReadinessDomain.VaultHydration };

        var json = JsonSerializer.Serialize(new
        {
            reportTitle = "Treasury and Vault Readiness Report",
            generatedAt = DateTime.UtcNow,
            domains = domains.Where(d => relevantDomains.Contains(d.Domain)).Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore
            }),
            checks = checks.Where(c => relevantDomains.Contains(c.Domain)).Select(c => new
            {
                domain = c.Domain.ToString(),
                check = c.CheckName,
                status = c.Status.ToString(),
                entity = c.EntityReference
            })
        }, new JsonSerializerOptions { WriteIndented = true });

        return ("Treasury and Vault Readiness Report", json, null);
    }

    private static (string Title, string Json, string? Csv) GenerateCorridorAndCorrespondent(
        ReadinessRun? run, IReadOnlyList<DomainReadinessResult> domains, IReadOnlyList<ReadinessCheckResult> checks)
    {
        var relevantDomains = new[] { ReadinessDomain.CorridorReadiness, ReadinessDomain.CorrespondentLinkage };

        var json = JsonSerializer.Serialize(new
        {
            reportTitle = "Corridor and Correspondent Readiness Report",
            generatedAt = DateTime.UtcNow,
            corridors = new[] { "STANLIB<->FNB", "STANLIB<->ABSA", "STANLIB<->Standard Bank",
                "STANLIB<->Deutsche Bank", "STANLIB<->Barclays", "STANLIB<->HSBC" },
            domains = domains.Where(d => relevantDomains.Contains(d.Domain)).Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore
            }),
            checks = checks.Where(c => relevantDomains.Contains(c.Domain)).Select(c => new
            {
                domain = c.Domain.ToString(),
                check = c.CheckName,
                status = c.Status.ToString(),
                entity = c.EntityReference
            })
        }, new JsonSerializerOptions { WriteIndented = true });

        return ("Corridor and Correspondent Readiness Report", json, null);
    }

    private static (string Title, string Json, string? Csv) GenerateLedgerMerge(
        ReadinessRun? run, IReadOnlyList<DomainReadinessResult> domains, IReadOnlyList<ReadinessCheckResult> checks)
    {
        var relevantDomains = new[] { ReadinessDomain.LedgerIntegrity, ReadinessDomain.LedgerMergePrecondition };

        var json = JsonSerializer.Serialize(new
        {
            reportTitle = "Ledger Merge Precondition Report",
            generatedAt = DateTime.UtcNow,
            domains = domains.Where(d => relevantDomains.Contains(d.Domain)).Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore
            }),
            checks = checks.Where(c => relevantDomains.Contains(c.Domain)).Select(c => new
            {
                domain = c.Domain.ToString(),
                check = c.CheckName,
                status = c.Status.ToString(),
                entity = c.EntityReference,
                blocker = c.IsGenesisBlocker
            })
        }, new JsonSerializerOptions { WriteIndented = true });

        return ("Ledger Merge Precondition Report", json, null);
    }

    private static (string Title, string Json, string? Csv) GeneratePostgreSqlAndAzure(
        ReadinessRun? run, IReadOnlyList<DomainReadinessResult> domains, IReadOnlyList<ReadinessCheckResult> checks)
    {
        var relevantDomains = new[] { ReadinessDomain.PostgreSqlReadiness, ReadinessDomain.AzureInfrastructure,
            ReadinessDomain.KeyVaultSecretReadiness };

        var json = JsonSerializer.Serialize(new
        {
            reportTitle = "PostgreSQL and Azure Services Readiness Report",
            generatedAt = DateTime.UtcNow,
            domains = domains.Where(d => relevantDomains.Contains(d.Domain)).Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore
            }),
            checks = checks.Where(c => relevantDomains.Contains(c.Domain)).Select(c => new
            {
                domain = c.Domain.ToString(),
                check = c.CheckName,
                status = c.Status.ToString(),
                entity = c.EntityReference
            })
        }, new JsonSerializerOptions { WriteIndented = true });

        return ("PostgreSQL and Azure Services Readiness Report", json, null);
    }

    private static (string Title, string Json, string? Csv) GenerateRemediationRegister(
        ReadinessRun? run, IReadOnlyList<RemediationRecord> remediations)
    {
        var json = JsonSerializer.Serialize(new
        {
            reportTitle = "Remediation Register",
            generatedAt = DateTime.UtcNow,
            totalRemediations = remediations.Count,
            blockers = remediations.Count(r => r.BlockerFlag),
            resolved = remediations.Count(r => r.IsResolved),
            unresolved = remediations.Count(r => !r.IsResolved),
            items = remediations.Select(r => new
            {
                id = r.Id,
                domain = r.Domain.ToString(),
                entity = r.EntityReference,
                issueType = r.IssueType,
                severity = r.Severity.ToString(),
                blocker = r.BlockerFlag,
                recommendedAction = r.RecommendedAction,
                ownerModule = r.OwnerModule,
                resolved = r.IsResolved,
                resolvedAt = r.ResolvedAt,
                resolvedBy = r.ResolvedBy
            })
        }, new JsonSerializerOptions { WriteIndented = true });

        // Generate CSV
        var csv = new StringBuilder();
        csv.AppendLine("Id,Domain,Entity,IssueType,Severity,Blocker,RecommendedAction,OwnerModule,Resolved");
        foreach (var r in remediations)
        {
            csv.AppendLine($"{r.Id},{r.Domain},{r.EntityReference},{r.IssueType},{r.Severity},{r.BlockerFlag}," +
                $"\"{r.RecommendedAction}\",{r.OwnerModule},{r.IsResolved}");
        }

        return ("Remediation Register", json, csv.ToString());
    }

    private static (string Title, string Json, string? Csv) GenerateGenesisGoNoGo(
        ReadinessRun? run, IReadOnlyList<DomainReadinessResult> domains,
        IReadOnlyList<ReadinessCheckResult> checks, IReadOnlyList<RemediationRecord> remediations)
    {
        var unresolvedBlockers = remediations.Where(r => r.BlockerFlag && !r.IsResolved).ToList();

        var decision = run?.OverallClassification switch
        {
            ReadinessClassification.ReadyForGenesis => "GO",
            ReadinessClassification.ReadyWithControlledExceptions => "CONDITIONAL_GO",
            _ => "NO_GO"
        };

        var json = JsonSerializer.Serialize(new
        {
            reportTitle = "Genesis Go / No-Go Recommendation",
            generatedAt = DateTime.UtcNow,
            decision,
            classification = run?.OverallClassification.ToString(),
            readinessScore = run?.ReadinessScore,
            totalChecks = run?.TotalChecks,
            passedChecks = run?.PassedChecks,
            failedChecks = run?.FailedChecks,
            blockerCount = run?.BlockerCount,
            unresolvedBlockerCount = unresolvedBlockers.Count,
            unresolvedBlockers = unresolvedBlockers.Select(b => new
            {
                domain = b.Domain.ToString(),
                entity = b.EntityReference,
                issue = b.IssueType,
                severity = b.Severity.ToString(),
                action = b.RecommendedAction
            }),
            domainReadiness = domains.Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore,
                blockers = d.BlockerCount
            }),
            recommendation = decision switch
            {
                "GO" => "All critical readiness checks have passed. Genesis execution may proceed.",
                "CONDITIONAL_GO" => "Non-critical exceptions exist with controls in place. Genesis may proceed with monitoring.",
                _ => "Critical blockers remain unresolved. Genesis execution MUST NOT proceed until all blockers are remediated."
            }
        }, new JsonSerializerOptions { WriteIndented = true });

        return ("Genesis Go / No-Go Recommendation", json, null);
    }
}
