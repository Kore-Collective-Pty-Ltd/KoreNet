using System.Text.Json;
using KoreNet.PreGenesisReadiness.Core.Entities;
using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Application.Services;

/// <summary>
/// Orchestrates the full pre-genesis readiness assessment across all 22 domains.
/// </summary>
public sealed class ReadinessOrchestrator : IReadinessOrchestrator
{
    private readonly IEnumerable<IReadinessValidator> _validators;
    private readonly IReadinessScoringEngine _scoringEngine;
    private readonly IRemediationEngine _remediationEngine;
    private readonly IReadinessReportGenerator _reportGenerator;
    private readonly IReadinessRunRepository _runRepo;
    private readonly IReadinessCheckResultRepository _checkResultRepo;
    private readonly IDomainReadinessResultRepository _domainResultRepo;
    private readonly IReadinessAuditRepository _auditRepo;
    private readonly IReadinessExceptionRepository _exceptionRepo;
    private readonly ILogger<ReadinessOrchestrator> _logger;

    public ReadinessOrchestrator(
        IEnumerable<IReadinessValidator> validators,
        IReadinessScoringEngine scoringEngine,
        IRemediationEngine remediationEngine,
        IReadinessReportGenerator reportGenerator,
        IReadinessRunRepository runRepo,
        IReadinessCheckResultRepository checkResultRepo,
        IDomainReadinessResultRepository domainResultRepo,
        IReadinessAuditRepository auditRepo,
        IReadinessExceptionRepository exceptionRepo,
        ILogger<ReadinessOrchestrator> logger)
    {
        _validators = validators;
        _scoringEngine = scoringEngine;
        _remediationEngine = remediationEngine;
        _reportGenerator = reportGenerator;
        _runRepo = runRepo;
        _checkResultRepo = checkResultRepo;
        _domainResultRepo = domainResultRepo;
        _auditRepo = auditRepo;
        _exceptionRepo = exceptionRepo;
        _logger = logger;
    }

    public async Task<ReadinessRun> ExecuteFullAssessmentAsync(Guid tenantId, string runLabel, CancellationToken ct = default)
    {
        var allDomains = Enum.GetValues<ReadinessDomain>();
        return await ExecuteAssessmentInternalAsync(tenantId, runLabel, allDomains, ct);
    }

    public async Task<ReadinessRun> ExecutePartialAssessmentAsync(
        Guid tenantId, string runLabel, IEnumerable<ReadinessDomain> domains, CancellationToken ct = default)
    {
        return await ExecuteAssessmentInternalAsync(tenantId, runLabel, domains.ToArray(), ct);
    }

    private async Task<ReadinessRun> ExecuteAssessmentInternalAsync(
        Guid tenantId, string runLabel, ReadinessDomain[] domains, CancellationToken ct)
    {
        _logger.LogInformation("Starting readiness assessment: {Label}, Domains={DomainCount}", runLabel, domains.Length);

        // Create the run record
        var run = ReadinessRun.Create(tenantId, runLabel);
        await _runRepo.AddAsync(run, ct);
        await _runRepo.SaveChangesAsync(ct);

        var correlationId = run.Id.ToString();
        var domainResults = new List<DomainValidationResult>();
        var allCheckResults = new List<ReadinessCheckResult>();
        var allAuditEntries = new List<ReadinessAuditEntry>();

        // Execute each validator in order
        var orderedValidators = _validators
            .Where(v => domains.Contains(v.Domain))
            .OrderBy(v => v.Order);

        foreach (var validator in orderedValidators)
        {
            _logger.LogInformation("Executing validator: {Domain} (Order={Order})", validator.Domain, validator.Order);

            DomainValidationResult domainResult;
            try
            {
                domainResult = await validator.ValidateAsync(tenantId, run.Id, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Validator failed for domain {Domain}", validator.Domain);

                // Record the exception
                var readinessException = ReadinessException.Create(
                    tenantId, run.Id, validator.Domain,
                    ex.GetType().Name, ex.Message,
                    attributedTo: validator.GetType().Name,
                    attributedModule: validator.Domain.ToString(),
                    isBlocker: true,
                    stackTrace: ex.StackTrace,
                    contextJson: JsonSerializer.Serialize(new { runLabel, domain = validator.Domain.ToString() }));

                await _exceptionRepo.AddAsync(readinessException, ct);
                await _exceptionRepo.SaveChangesAsync(ct);

                // Create a failed domain result
                domainResult = new DomainValidationResult(
                    validator.Domain,
                    ReadinessClassification.NotReady,
                    new List<CheckResult>
                    {
                        new("validator_execution_failed", validator.Domain.ToString(),
                            CheckStatus.Error, $"Validator threw exception: {ex.Message}", true)
                    },
                    0);
            }

            domainResults.Add(domainResult);

            // Persist individual check results and audit entries
            foreach (var check in domainResult.Checks)
            {
                var checkEntity = ReadinessCheckResult.Create(
                    tenantId, run.Id, validator.Domain,
                    check.CheckName, check.EntityReference,
                    check.Status, check.StatusDetail,
                    check.IsGenesisBlocker, check.EvidenceJson);
                allCheckResults.Add(checkEntity);

                var auditEntry = ReadinessAuditEntry.Create(
                    tenantId, run.Id, validator.Domain,
                    check.CheckName, check.EntityReference,
                    check.Status, check.StatusDetail,
                    check.IsGenesisBlocker,
                    executedBy: "readiness-engine",
                    correlationId: correlationId,
                    evidenceJson: check.EvidenceJson);
                allAuditEntries.Add(auditEntry);
            }

            // Create remediations for failed/warning checks
            var failedChecks = domainResult.Checks
                .Where(c => c.Status != CheckStatus.Passed && c.Status != CheckStatus.Skipped)
                .ToList();

            if (failedChecks.Count > 0)
            {
                await _remediationEngine.CreateRemediationsFromChecksAsync(
                    tenantId, run.Id, failedChecks, validator.Domain, ct);
            }

            // Persist domain-level result
            var (domainClassification, domainScore) = _scoringEngine.CalculateDomainScore(domainResult.Checks);
            var domainEntity = DomainReadinessResult.Create(
                tenantId, run.Id, validator.Domain,
                domainClassification,
                domainResult.Checks.Count,
                domainResult.Checks.Count(c => c.Status == CheckStatus.Passed),
                domainResult.Checks.Count(c => c.Status == CheckStatus.Warning),
                domainResult.Checks.Count(c => c.Status == CheckStatus.Failed),
                domainResult.Checks.Count(c => c.IsGenesisBlocker && (c.Status == CheckStatus.Failed || c.Status == CheckStatus.Error)),
                domainScore,
                JsonSerializer.Serialize(new { domain = validator.Domain.ToString(), classification = domainClassification.ToString() }));

            await _domainResultRepo.AddAsync(domainEntity, ct);
        }

        // Persist all check results and audit entries in batch
        if (allCheckResults.Count > 0)
        {
            await _checkResultRepo.AddRangeAsync(allCheckResults, ct);
            await _checkResultRepo.SaveChangesAsync(ct);
        }

        if (allAuditEntries.Count > 0)
        {
            await _auditRepo.AddRangeAsync(allAuditEntries, ct);
            await _auditRepo.SaveChangesAsync(ct);
        }

        await _domainResultRepo.SaveChangesAsync(ct);

        // Calculate overall score
        var (overallClassification, overallScore) = _scoringEngine.CalculateOverallScore(domainResults);

        var totalChecks = domainResults.Sum(d => d.Checks.Count);
        var passedChecks = domainResults.Sum(d => d.Checks.Count(c => c.Status == CheckStatus.Passed));
        var warningChecks = domainResults.Sum(d => d.Checks.Count(c => c.Status == CheckStatus.Warning));
        var failedChecksTotal = domainResults.Sum(d => d.Checks.Count(c => c.Status == CheckStatus.Failed));
        var blockerCount = domainResults.Sum(d => d.Checks.Count(c => c.IsGenesisBlocker && (c.Status == CheckStatus.Failed || c.Status == CheckStatus.Error)));

        var summaryJson = JsonSerializer.Serialize(new
        {
            classification = overallClassification.ToString(),
            score = overallScore,
            totalChecks,
            passedChecks,
            warningChecks,
            failedChecks = failedChecksTotal,
            blockerCount,
            domains = domainResults.Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.Score,
                checks = d.Checks.Count
            })
        });

        run.Complete(overallClassification, totalChecks, passedChecks, warningChecks,
            failedChecksTotal, blockerCount, overallScore, summaryJson);

        await _runRepo.UpdateAsync(run, ct);
        await _runRepo.SaveChangesAsync(ct);

        // Generate all reports
        try
        {
            await _reportGenerator.GenerateAllReportsAsync(tenantId, run.Id, ct);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Report generation failed for run {RunId}", run.Id);
        }

        _logger.LogInformation(
            "Readiness assessment complete: {Label}, Classification={Classification}, Score={Score}, " +
            "Total={Total}, Passed={Passed}, Warnings={Warnings}, Failed={Failed}, Blockers={Blockers}",
            runLabel, overallClassification, overallScore,
            totalChecks, passedChecks, warningChecks, failedChecksTotal, blockerCount);

        return run;
    }
}
