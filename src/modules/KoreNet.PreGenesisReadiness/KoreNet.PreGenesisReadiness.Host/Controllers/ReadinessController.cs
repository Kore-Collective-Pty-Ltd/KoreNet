using KoreNet.PreGenesisReadiness.Core.Enums;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.PreGenesisReadiness.Host.Controllers;

[ApiController]
[Route("api/readiness")]
public sealed class ReadinessController : ControllerBase
{
    private readonly IReadinessOrchestrator _orchestrator;
    private readonly IReadinessRunRepository _runRepo;
    private readonly IReadinessCheckResultRepository _checkResultRepo;
    private readonly IDomainReadinessResultRepository _domainResultRepo;
    private readonly IRemediationRecordRepository _remediationRepo;
    private readonly IReadinessReportRepository _reportRepo;
    private readonly IReadinessExceptionRepository _exceptionRepo;
    private readonly IRemediationEngine _remediationEngine;
    private readonly ILogger<ReadinessController> _logger;

    public ReadinessController(
        IReadinessOrchestrator orchestrator,
        IReadinessRunRepository runRepo,
        IReadinessCheckResultRepository checkResultRepo,
        IDomainReadinessResultRepository domainResultRepo,
        IRemediationRecordRepository remediationRepo,
        IReadinessReportRepository reportRepo,
        IReadinessExceptionRepository exceptionRepo,
        IRemediationEngine remediationEngine,
        ILogger<ReadinessController> logger)
    {
        _orchestrator = orchestrator;
        _runRepo = runRepo;
        _checkResultRepo = checkResultRepo;
        _domainResultRepo = domainResultRepo;
        _remediationRepo = remediationRepo;
        _reportRepo = reportRepo;
        _exceptionRepo = exceptionRepo;
        _remediationEngine = remediationEngine;
        _logger = logger;
    }

    /// <summary>
    /// POST /api/readiness/check — Run full readiness assessment across all 22 domains.
    /// </summary>
    [HttpPost("check")]
    public async Task<IActionResult> RunFullAssessment(
        [FromQuery] Guid? tenantId,
        [FromQuery] string? label,
        CancellationToken ct)
    {
        var tid = tenantId ?? Guid.NewGuid();
        var runLabel = label ?? $"PreGenesis-{DateTime.UtcNow:yyyyMMddHHmmss}";

        _logger.LogInformation("Starting full readiness assessment: {Label}, TenantId={TenantId}", runLabel, tid);

        var run = await _orchestrator.ExecuteFullAssessmentAsync(tid, runLabel, ct);

        return Ok(new
        {
            runId = run.Id,
            label = run.RunLabel,
            classification = run.OverallClassification.ToString(),
            readinessScore = run.ReadinessScore,
            totalChecks = run.TotalChecks,
            passedChecks = run.PassedChecks,
            warningChecks = run.WarningChecks,
            failedChecks = run.FailedChecks,
            blockerCount = run.BlockerCount,
            startedAt = run.StartedAt,
            completedAt = run.CompletedAt
        });
    }

    /// <summary>
    /// POST /api/readiness/check/partial — Run assessment for specific domains.
    /// </summary>
    [HttpPost("check/partial")]
    public async Task<IActionResult> RunPartialAssessment(
        [FromQuery] Guid? tenantId,
        [FromQuery] string? label,
        [FromBody] int[] domainIds,
        CancellationToken ct)
    {
        var tid = tenantId ?? Guid.NewGuid();
        var runLabel = label ?? $"PreGenesis-Partial-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var domains = domainIds.Select(d => (ReadinessDomain)d).ToArray();

        var run = await _orchestrator.ExecutePartialAssessmentAsync(tid, runLabel, domains, ct);

        return Ok(new
        {
            runId = run.Id,
            label = run.RunLabel,
            classification = run.OverallClassification.ToString(),
            readinessScore = run.ReadinessScore,
            totalChecks = run.TotalChecks,
            passedChecks = run.PassedChecks,
            failedChecks = run.FailedChecks,
            blockerCount = run.BlockerCount
        });
    }

    /// <summary>
    /// GET /api/readiness/status — Get current readiness state (latest run).
    /// </summary>
    [HttpGet("status")]
    public async Task<IActionResult> GetStatus(CancellationToken ct)
    {
        var latestRun = await _runRepo.GetLatestAsync(ct);
        if (latestRun is null)
            return NotFound(new { message = "No readiness assessment has been executed yet." });

        var domainResults = await _domainResultRepo.GetByRunIdAsync(latestRun.Id, ct);

        return Ok(new
        {
            runId = latestRun.Id,
            label = latestRun.RunLabel,
            classification = latestRun.OverallClassification.ToString(),
            readinessScore = latestRun.ReadinessScore,
            totalChecks = latestRun.TotalChecks,
            passedChecks = latestRun.PassedChecks,
            warningChecks = latestRun.WarningChecks,
            failedChecks = latestRun.FailedChecks,
            blockerCount = latestRun.BlockerCount,
            startedAt = latestRun.StartedAt,
            completedAt = latestRun.CompletedAt,
            domains = domainResults.Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore,
                total = d.TotalChecks,
                passed = d.PassedChecks,
                warnings = d.WarningChecks,
                failed = d.FailedChecks,
                blockers = d.BlockerCount
            })
        });
    }

    /// <summary>
    /// GET /api/readiness/status/{runId} — Get readiness state for a specific run.
    /// </summary>
    [HttpGet("status/{runId:guid}")]
    public async Task<IActionResult> GetStatusByRunId(Guid runId, CancellationToken ct)
    {
        var run = await _runRepo.GetByIdAsync(runId, ct);
        if (run is null)
            return NotFound(new { message = $"Run {runId} not found." });

        var domainResults = await _domainResultRepo.GetByRunIdAsync(runId, ct);
        var checks = await _checkResultRepo.GetByRunIdAsync(runId, ct);

        return Ok(new
        {
            runId = run.Id,
            label = run.RunLabel,
            classification = run.OverallClassification.ToString(),
            readinessScore = run.ReadinessScore,
            totalChecks = run.TotalChecks,
            passedChecks = run.PassedChecks,
            warningChecks = run.WarningChecks,
            failedChecks = run.FailedChecks,
            blockerCount = run.BlockerCount,
            startedAt = run.StartedAt,
            completedAt = run.CompletedAt,
            domains = domainResults.Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore
            }),
            failedCheckDetails = checks.Where(c => c.Status == CheckStatus.Failed).Select(c => new
            {
                domain = c.Domain.ToString(),
                check = c.CheckName,
                entity = c.EntityReference,
                detail = c.StatusDetail,
                blocker = c.IsGenesisBlocker
            })
        });
    }

    /// <summary>
    /// GET /api/readiness/remediations — List all remediation items.
    /// </summary>
    [HttpGet("remediations")]
    public async Task<IActionResult> GetRemediations(
        [FromQuery] Guid? runId,
        [FromQuery] bool? unresolvedOnly,
        CancellationToken ct)
    {
        IReadOnlyList<Core.Entities.RemediationRecord> remediations;

        if (unresolvedOnly == true)
        {
            remediations = await _remediationEngine.GetUnresolvedRemediationsAsync(ct);
        }
        else if (runId.HasValue)
        {
            remediations = await _remediationRepo.GetByRunIdAsync(runId.Value, ct);
        }
        else
        {
            remediations = await _remediationEngine.GetUnresolvedRemediationsAsync(ct);
        }

        return Ok(new
        {
            total = remediations.Count,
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
        });
    }

    /// <summary>
    /// POST /api/readiness/remediations/{id}/resolve — Mark remediation as resolved.
    /// </summary>
    [HttpPost("remediations/{id:guid}/resolve")]
    public async Task<IActionResult> ResolveRemediation(
        Guid id,
        [FromQuery] string resolvedBy,
        [FromQuery] string? notes,
        CancellationToken ct)
    {
        await _remediationEngine.ResolveRemediationAsync(id, resolvedBy, notes, ct);
        return Ok(new { message = $"Remediation {id} marked as resolved." });
    }

    /// <summary>
    /// GET /api/readiness/reports/{reportType} — Fetch specific report.
    /// </summary>
    [HttpGet("reports/{reportType}")]
    public async Task<IActionResult> GetReport(
        string reportType,
        [FromQuery] Guid? runId,
        CancellationToken ct)
    {
        if (!Enum.TryParse<ReadinessReportType>(reportType, true, out var parsedType))
            return BadRequest(new { message = $"Invalid report type: {reportType}", validTypes = Enum.GetNames<ReadinessReportType>() });

        Guid targetRunId;
        if (runId.HasValue)
        {
            targetRunId = runId.Value;
        }
        else
        {
            var latest = await _runRepo.GetLatestAsync(ct);
            if (latest is null)
                return NotFound(new { message = "No readiness assessment has been executed yet." });
            targetRunId = latest.Id;
        }

        var report = await _reportRepo.GetByRunAndTypeAsync(targetRunId, parsedType, ct);
        if (report is null)
            return NotFound(new { message = $"Report type {reportType} not found for run {targetRunId}" });

        return Ok(new
        {
            reportId = report.Id,
            runId = report.RunId,
            reportType = report.ReportType.ToString(),
            title = report.Title,
            classification = report.OverallClassification.ToString(),
            generatedAt = report.GeneratedAt,
            content = System.Text.Json.JsonSerializer.Deserialize<object>(report.ContentJson),
            csvAvailable = report.ContentCsv is not null
        });
    }

    /// <summary>
    /// GET /api/readiness/reports/{reportType}/csv — Download CSV version of report.
    /// </summary>
    [HttpGet("reports/{reportType}/csv")]
    public async Task<IActionResult> GetReportCsv(
        string reportType,
        [FromQuery] Guid? runId,
        CancellationToken ct)
    {
        if (!Enum.TryParse<ReadinessReportType>(reportType, true, out var parsedType))
            return BadRequest(new { message = $"Invalid report type: {reportType}" });

        Guid targetRunId;
        if (runId.HasValue)
        {
            targetRunId = runId.Value;
        }
        else
        {
            var latest = await _runRepo.GetLatestAsync(ct);
            if (latest is null)
                return NotFound(new { message = "No readiness assessment has been executed yet." });
            targetRunId = latest.Id;
        }

        var report = await _reportRepo.GetByRunAndTypeAsync(targetRunId, parsedType, ct);
        if (report?.ContentCsv is null)
            return NotFound(new { message = $"CSV not available for report type {reportType}" });

        return File(System.Text.Encoding.UTF8.GetBytes(report.ContentCsv), "text/csv",
            $"{reportType}_{targetRunId:N}.csv");
    }

    /// <summary>
    /// GET /api/readiness/go-nogo — Final go/no-go decision.
    /// </summary>
    [HttpGet("go-nogo")]
    public async Task<IActionResult> GetGoNoGo(CancellationToken ct)
    {
        var latest = await _runRepo.GetLatestAsync(ct);
        if (latest is null)
            return NotFound(new { message = "No readiness assessment has been executed yet. Run POST /api/readiness/check first." });

        var domainResults = await _domainResultRepo.GetByRunIdAsync(latest.Id, ct);
        var blockers = await _checkResultRepo.GetBlockersByRunIdAsync(latest.Id, ct);
        var unresolvedRemediations = await _remediationRepo.GetBlockersByRunIdAsync(latest.Id, ct);

        var decision = latest.OverallClassification switch
        {
            ReadinessClassification.ReadyForGenesis => "GO",
            ReadinessClassification.ReadyWithControlledExceptions => "CONDITIONAL_GO",
            _ => "NO_GO"
        };

        return Ok(new
        {
            decision,
            classification = latest.OverallClassification.ToString(),
            readinessScore = latest.ReadinessScore,
            runId = latest.Id,
            runLabel = latest.RunLabel,
            completedAt = latest.CompletedAt,
            totalChecks = latest.TotalChecks,
            passedChecks = latest.PassedChecks,
            failedChecks = latest.FailedChecks,
            blockerCount = latest.BlockerCount,
            unresolvedBlockers = unresolvedRemediations.Count(r => !r.IsResolved),
            domainReadiness = domainResults.Select(d => new
            {
                domain = d.Domain.ToString(),
                classification = d.Classification.ToString(),
                score = d.DomainScore,
                blockers = d.BlockerCount
            }),
            activeBlockers = blockers.Select(b => new
            {
                domain = b.Domain.ToString(),
                check = b.CheckName,
                entity = b.EntityReference,
                detail = b.StatusDetail
            }),
            recommendation = decision switch
            {
                "GO" => "All critical readiness checks have passed. Genesis execution may proceed.",
                "CONDITIONAL_GO" => "Non-critical exceptions exist with controls. Genesis may proceed with monitoring.",
                _ => "Critical blockers remain. Genesis execution MUST NOT proceed until all blockers are remediated."
            }
        });
    }

    /// <summary>
    /// GET /api/readiness/runs — List all assessment runs.
    /// </summary>
    [HttpGet("runs")]
    public async Task<IActionResult> GetRuns([FromQuery] int limit = 50, CancellationToken ct = default)
    {
        var runs = await _runRepo.GetAllAsync(limit, ct);

        return Ok(new
        {
            total = runs.Count,
            runs = runs.Select(r => new
            {
                runId = r.Id,
                label = r.RunLabel,
                classification = r.OverallClassification.ToString(),
                score = r.ReadinessScore,
                total = r.TotalChecks,
                passed = r.PassedChecks,
                failed = r.FailedChecks,
                blockers = r.BlockerCount,
                startedAt = r.StartedAt,
                completedAt = r.CompletedAt
            })
        });
    }

    /// <summary>
    /// GET /api/readiness/exceptions — Get recorded exceptions.
    /// </summary>
    [HttpGet("exceptions")]
    public async Task<IActionResult> GetExceptions([FromQuery] Guid? runId, CancellationToken ct)
    {
        if (!runId.HasValue)
        {
            var latest = await _runRepo.GetLatestAsync(ct);
            if (latest is null)
                return NotFound(new { message = "No readiness assessment has been executed yet." });
            runId = latest.Id;
        }

        var exceptions = await _exceptionRepo.GetByRunIdAsync(runId.Value, ct);

        return Ok(new
        {
            runId = runId.Value,
            total = exceptions.Count,
            blockers = exceptions.Count(e => e.IsBlocker),
            items = exceptions.Select(e => new
            {
                id = e.Id,
                domain = e.Domain.ToString(),
                exceptionType = e.ExceptionType,
                message = e.Message,
                attributedTo = e.AttributedTo,
                attributedModule = e.AttributedModule,
                blocker = e.IsBlocker
            })
        });
    }
}
