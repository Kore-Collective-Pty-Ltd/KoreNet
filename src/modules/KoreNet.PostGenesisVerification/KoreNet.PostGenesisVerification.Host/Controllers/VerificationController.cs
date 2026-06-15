using KoreNet.PostGenesisVerification.Core.Interfaces;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.PostGenesisVerification.Host.Controllers;

[ApiController]
[Route("api/verification")]
public sealed class VerificationController : ControllerBase
{
    private readonly IVerificationOrchestrator _orchestrator;
    private readonly IVerificationRunRepository _runRepo;
    private readonly IVerificationSectionResultRepository _sectionResultRepo;
    private readonly IVerificationCheckEntryRepository _checkRepo;
    private readonly IVerificationReportRepository _reportRepo;
    private readonly IVerificationAuditRepository _auditRepo;
    private readonly ILogger<VerificationController> _logger;

    public VerificationController(
        IVerificationOrchestrator orchestrator,
        IVerificationRunRepository runRepo,
        IVerificationSectionResultRepository sectionResultRepo,
        IVerificationCheckEntryRepository checkRepo,
        IVerificationReportRepository reportRepo,
        IVerificationAuditRepository auditRepo,
        ILogger<VerificationController> logger)
    {
        _orchestrator = orchestrator;
        _runRepo = runRepo;
        _sectionResultRepo = sectionResultRepo;
        _checkRepo = checkRepo;
        _reportRepo = reportRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    /// <summary>
    /// POST /api/verification/execute
    /// Triggers full post-Genesis verification across all 18 sections.
    /// </summary>
    [HttpPost("execute")]
    public async Task<IActionResult> ExecuteVerification(
        [FromQuery] Guid? tenantId,
        [FromQuery] string? correlationId,
        [FromQuery] Guid? genesisRunId,
        CancellationToken ct)
    {
        var tid = tenantId ?? Guid.NewGuid();
        var cid = correlationId ?? $"Verification-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8]}";

        _logger.LogInformation("Starting post-Genesis verification: TenantId={TenantId}, CorrelationId={CorrelationId}", tid, cid);

        var run = await _orchestrator.ExecuteFullVerificationAsync(tid, cid, genesisRunId, ct);

        return Ok(new
        {
            runId = run.Id,
            status = run.Status.ToString(),
            finalState = run.FinalState?.ToString(),
            totalSections = run.TotalSections,
            passedSections = run.PassedSections,
            failedSections = run.FailedSections,
            warningSections = run.WarningSections,
            startedAt = run.StartedAt,
            completedAt = run.CompletedAt
        });
    }

    /// <summary>
    /// GET /api/verification/status
    /// Returns the latest verification run status.
    /// </summary>
    [HttpGet("status")]
    public async Task<IActionResult> GetStatus(CancellationToken ct)
    {
        var latestRun = await _runRepo.GetLatestAsync(ct);
        if (latestRun is null)
            return NotFound(new { message = "No verification run has been performed yet." });

        var sectionResults = await _sectionResultRepo.GetByRunIdAsync(latestRun.Id, ct);

        return Ok(new
        {
            runId = latestRun.Id,
            status = latestRun.Status.ToString(),
            finalState = latestRun.FinalState?.ToString(),
            totalSections = latestRun.TotalSections,
            passedSections = latestRun.PassedSections,
            failedSections = latestRun.FailedSections,
            warningSections = latestRun.WarningSections,
            startedAt = latestRun.StartedAt,
            completedAt = latestRun.CompletedAt,
            sections = sectionResults.Select(s => new
            {
                section = s.Section.ToString(),
                status = s.Status.ToString(),
                checksPassed = s.ChecksPassed,
                checksFailed = s.ChecksFailed,
                checksWarning = s.ChecksWarning,
                totalChecks = s.TotalChecks
            })
        });
    }

    /// <summary>
    /// GET /api/verification/status/{runId}
    /// </summary>
    [HttpGet("status/{runId:guid}")]
    public async Task<IActionResult> GetStatusByRunId(Guid runId, CancellationToken ct)
    {
        var run = await _runRepo.GetByIdAsync(runId, ct);
        if (run is null)
            return NotFound(new { message = $"Verification run {runId} not found." });

        var sectionResults = await _sectionResultRepo.GetByRunIdAsync(runId, ct);

        return Ok(new
        {
            runId = run.Id,
            status = run.Status.ToString(),
            finalState = run.FinalState?.ToString(),
            totalSections = run.TotalSections,
            passedSections = run.PassedSections,
            failedSections = run.FailedSections,
            warningSections = run.WarningSections,
            startedAt = run.StartedAt,
            completedAt = run.CompletedAt,
            sections = sectionResults.Select(s => new
            {
                section = s.Section.ToString(),
                status = s.Status.ToString(),
                checksPassed = s.ChecksPassed,
                checksFailed = s.ChecksFailed,
                checksWarning = s.ChecksWarning,
                totalChecks = s.TotalChecks,
                detail = s.DetailJson
            })
        });
    }

    /// <summary>
    /// GET /api/verification/results/{runId}
    /// Returns detailed check-level results.
    /// </summary>
    [HttpGet("results/{runId:guid}")]
    public async Task<IActionResult> GetResults(Guid runId, CancellationToken ct)
    {
        var checks = await _checkRepo.GetByRunIdAsync(runId, ct);
        if (checks.Count == 0)
            return NotFound(new { message = $"No verification results found for run {runId}." });

        return Ok(new
        {
            runId,
            totalChecks = checks.Count,
            passed = checks.Count(c => c.Result == Core.Enums.CheckResult.Pass),
            failed = checks.Count(c => c.Result == Core.Enums.CheckResult.Fail),
            warnings = checks.Count(c => c.Result == Core.Enums.CheckResult.Warning),
            checks = checks.Select(c => new
            {
                section = c.Section.ToString(),
                checkName = c.CheckName,
                description = c.CheckDescription,
                result = c.Result.ToString(),
                severity = c.Severity?.ToString(),
                expected = c.ExpectedValue,
                actual = c.ActualValue,
                finding = c.FindingMessage
            })
        });
    }

    /// <summary>
    /// GET /api/verification/report/{runId}
    /// </summary>
    [HttpGet("report/{runId:guid}")]
    public async Task<IActionResult> GetReport(Guid runId, CancellationToken ct)
    {
        var reports = await _reportRepo.GetByRunIdAsync(runId, ct);
        if (reports.Count == 0)
            return NotFound(new { message = $"No verification report found for run {runId}." });

        return Ok(new
        {
            runId,
            totalReports = reports.Count,
            reports = reports.Select(r => new
            {
                reportId = r.Id,
                reportType = r.ReportType,
                title = r.Title,
                verificationState = r.VerificationState.ToString(),
                generatedAt = r.GeneratedAt,
                content = r.ContentJson,
                csv = r.ContentCsv
            })
        });
    }

    /// <summary>
    /// GET /api/verification/audit/{runId}
    /// </summary>
    [HttpGet("audit/{runId:guid}")]
    public async Task<IActionResult> GetAuditTrail(Guid runId, CancellationToken ct)
    {
        var entries = await _auditRepo.GetByRunIdAsync(runId, ct);

        return Ok(new
        {
            runId,
            totalEntries = entries.Count,
            entries = entries.Select(e => new
            {
                id = e.Id,
                section = e.Section.ToString(),
                action = e.Action,
                entityType = e.EntityType,
                entityReference = e.EntityReference,
                isSuccessful = e.IsSuccessful,
                correlationId = e.CorrelationId,
                createdAt = e.CreatedAt
            })
        });
    }

    /// <summary>
    /// GET /api/verification/runs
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
                status = r.Status.ToString(),
                finalState = r.FinalState?.ToString(),
                totalSections = r.TotalSections,
                passedSections = r.PassedSections,
                failedSections = r.FailedSections,
                warningSections = r.WarningSections,
                startedAt = r.StartedAt,
                completedAt = r.CompletedAt
            })
        });
    }
}
