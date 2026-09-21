using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Host.Controllers;

// Scoped under api/genesis/finalization: api/genesis is also owned by
// KoreOrchestrator.Module.GenesisOrchestrationController and
// KoreNet.API.Controllers.GenesisController, whose "execute"/"status"/"health"
// routes collided with this controller's (AmbiguousMatchException).
[ApiController]
[Route("api/genesis/finalization")]
public sealed class GenesisController : ControllerBase
{
    private readonly IGenesisOrchestrator _orchestrator;
    private readonly IGenesisRunRepository _runRepo;
    private readonly IGenesisSectionResultRepository _sectionResultRepo;
    private readonly IGenesisReportRepository _reportRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly IInstitutionRepository _institutionRepo;
    private readonly ISignatoryRepository _signatoryRepo;
    private readonly IAccountRepository _accountRepo;
    private readonly IVaultRepository _vaultRepo;
    private readonly ICorridorRepository _corridorRepo;
    private readonly IToggleRepository _toggleRepo;
    private readonly ILogger<GenesisController> _logger;

    public GenesisController(
        IGenesisOrchestrator orchestrator,
        IGenesisRunRepository runRepo,
        IGenesisSectionResultRepository sectionResultRepo,
        IGenesisReportRepository reportRepo,
        IGenesisAuditRepository auditRepo,
        IInstitutionRepository institutionRepo,
        ISignatoryRepository signatoryRepo,
        IAccountRepository accountRepo,
        IVaultRepository vaultRepo,
        ICorridorRepository corridorRepo,
        IToggleRepository toggleRepo,
        ILogger<GenesisController> logger)
    {
        _orchestrator = orchestrator;
        _runRepo = runRepo;
        _sectionResultRepo = sectionResultRepo;
        _reportRepo = reportRepo;
        _auditRepo = auditRepo;
        _institutionRepo = institutionRepo;
        _signatoryRepo = signatoryRepo;
        _accountRepo = accountRepo;
        _vaultRepo = vaultRepo;
        _corridorRepo = corridorRepo;
        _toggleRepo = toggleRepo;
        _logger = logger;
    }

    /// <summary>
    /// POST /api/genesis/finalization/execute
    /// </summary>
    [HttpPost("execute")]
    public async Task<IActionResult> ExecuteFullGenesis(
        [FromQuery] Guid? tenantId,
        [FromQuery] string? correlationId,
        CancellationToken ct)
    {
        var tid = tenantId ?? Guid.NewGuid();
        var cid = correlationId ?? $"Genesis-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8]}";

        _logger.LogInformation("Starting full Genesis execution: TenantId={TenantId}, CorrelationId={CorrelationId}", tid, cid);

        var run = await _orchestrator.ExecuteFullGenesisAsync(tid, cid, ct);

        return Ok(new
        {
            runId = run.Id,
            status = run.Status.ToString(),
            totalSections = run.TotalSections,
            completedSections = run.CompletedSections,
            failedSections = run.FailedSections,
            startedAt = run.StartedAt,
            completedAt = run.CompletedAt
        });
    }

    /// <summary>
    /// POST /api/genesis/finalization/execute/partial
    /// </summary>
    [HttpPost("execute/partial")]
    public async Task<IActionResult> ExecutePartialGenesis(
        [FromQuery] Guid? tenantId,
        [FromQuery] string? correlationId,
        [FromBody] int[] sectionIds,
        CancellationToken ct)
    {
        var tid = tenantId ?? Guid.NewGuid();
        var cid = correlationId ?? $"Genesis-Partial-{DateTime.UtcNow:yyyyMMddHHmmss}";
        var sections = sectionIds.Select(s => (GenesisSection)s).ToArray();

        var run = await _orchestrator.ExecuteSectionsAsync(tid, cid, sections, ct);

        return Ok(new
        {
            runId = run.Id,
            status = run.Status.ToString(),
            totalSections = run.TotalSections,
            completedSections = run.CompletedSections,
            failedSections = run.FailedSections,
            startedAt = run.StartedAt,
            completedAt = run.CompletedAt
        });
    }

    /// <summary>
    /// GET /api/genesis/finalization/status
    /// </summary>
    [HttpGet("status")]
    public async Task<IActionResult> GetStatus(CancellationToken ct)
    {
        var latestRun = await _runRepo.GetLatestAsync(ct);
        if (latestRun is null)
            return NotFound(new { message = "No Genesis execution has been performed yet." });

        var sectionResults = await _sectionResultRepo.GetByRunIdAsync(latestRun.Id, ct);

        return Ok(new
        {
            runId = latestRun.Id,
            status = latestRun.Status.ToString(),
            totalSections = latestRun.TotalSections,
            completedSections = latestRun.CompletedSections,
            failedSections = latestRun.FailedSections,
            startedAt = latestRun.StartedAt,
            completedAt = latestRun.CompletedAt,
            sections = sectionResults.Select(s => new
            {
                section = s.Section.ToString(),
                status = s.Status.ToString(),
                entitiesCreated = s.EntitiesCreated,
                entitiesUpdated = s.EntitiesUpdated,
                errorCount = s.ErrorCount
            })
        });
    }

    /// <summary>
    /// GET /api/genesis/finalization/status/{runId}
    /// </summary>
    [HttpGet("status/{runId:guid}")]
    public async Task<IActionResult> GetStatusByRunId(Guid runId, CancellationToken ct)
    {
        var run = await _runRepo.GetByIdAsync(runId, ct);
        if (run is null)
            return NotFound(new { message = $"Genesis run {runId} not found." });

        var sectionResults = await _sectionResultRepo.GetByRunIdAsync(runId, ct);

        return Ok(new
        {
            runId = run.Id,
            status = run.Status.ToString(),
            totalSections = run.TotalSections,
            completedSections = run.CompletedSections,
            failedSections = run.FailedSections,
            startedAt = run.StartedAt,
            completedAt = run.CompletedAt,
            sections = sectionResults.Select(s => new
            {
                section = s.Section.ToString(),
                status = s.Status.ToString(),
                entitiesCreated = s.EntitiesCreated,
                entitiesUpdated = s.EntitiesUpdated,
                errorCount = s.ErrorCount,
                detail = s.DetailJson
            })
        });
    }

    /// <summary>
    /// GET /api/genesis/finalization/report/{runId}
    /// </summary>
    [HttpGet("report/{runId:guid}")]
    public async Task<IActionResult> GetReport(Guid runId, CancellationToken ct)
    {
        var reports = await _reportRepo.GetByRunIdAsync(runId, ct);
        if (reports.Count == 0)
            return NotFound(new { message = $"Genesis report not found for run {runId}." });

        return Ok(new
        {
            runId,
            totalReports = reports.Count,
            reports = reports.Select(r => new
            {
                reportId = r.Id,
                reportType = r.ReportType,
                title = r.Title,
                readinessState = r.ReadinessState.ToString(),
                generatedAt = r.GeneratedAt,
                content = r.ContentJson,
                csv = r.ContentCsv
            })
        });
    }

    /// <summary>
    /// GET /api/genesis/finalization/audit/{runId}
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
    /// GET /api/genesis/finalization/runs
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
                totalSections = r.TotalSections,
                completedSections = r.CompletedSections,
                failedSections = r.FailedSections,
                startedAt = r.StartedAt,
                completedAt = r.CompletedAt
            })
        });
    }

    /// <summary>
    /// GET /api/genesis/finalization/institution
    /// </summary>
    [HttpGet("institution")]
    public async Task<IActionResult> GetInstitution(CancellationToken ct)
    {
        var institution = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (institution is null)
            return NotFound(new { message = "STANLIB institution not yet registered." });

        return Ok(new
        {
            id = institution.Id,
            name = institution.InstitutionName,
            country = institution.Country,
            type = institution.Type.ToString(),
            registeredInGovernance = institution.RegisteredInGovernance,
            registeredInTreasury = institution.RegisteredInTreasury,
            registeredInVault = institution.RegisteredInVault,
            registeredInRouter = institution.RegisteredInRouter,
            registeredInLedger = institution.RegisteredInLedger,
            registeredInCompliance = institution.RegisteredInCompliance,
            registeredInPulse = institution.RegisteredInPulse,
            metadata = institution.MetadataJson
        });
    }

    /// <summary>
    /// GET /api/genesis/finalization/topology
    /// </summary>
    [HttpGet("topology")]
    public async Task<IActionResult> GetTopology(CancellationToken ct)
    {
        var institution = await _institutionRepo.GetByNameAsync("STANLIB", ct);
        if (institution is null)
            return NotFound(new { message = "STANLIB institution not yet registered." });

        var signatory = await _signatoryRepo.GetByInstitutionIdAsync(institution.Id, ct);
        var accounts = await _accountRepo.GetByInstitutionIdAsync(institution.Id, ct);
        var vaults = await _vaultRepo.GetByInstitutionIdAsync(institution.Id, ct);
        var corridors = await _corridorRepo.GetByInstitutionIdAsync(institution.Id, ct);
        var toggles = await _toggleRepo.GetByInstitutionIdAsync(institution.Id, ct);

        return Ok(new
        {
            institution = new { id = institution.Id, name = institution.InstitutionName },
            signatory = signatory is null ? null : new
            {
                id = signatory.Id,
                name = signatory.FullName,
                role = signatory.Role,
                isSoleSignatory = signatory.IsSoleSignatory
            },
            accountCount = accounts.Count,
            vaultCount = vaults.Count,
            corridorCount = corridors.Count,
            toggleCount = toggles.Count,
            vaults = vaults.Select(v => new { id = v.Id, name = v.VaultName, type = v.VaultType.ToString() }),
            corridors = corridors.Select(c => new { id = c.Id, name = c.CorridorName, correspondent = c.Correspondent.ToString(), active = c.IsActive }),
            toggles = toggles.Select(t => new { id = t.Id, name = t.ToggleName, enabled = t.IsEnabled })
        });
    }
}
