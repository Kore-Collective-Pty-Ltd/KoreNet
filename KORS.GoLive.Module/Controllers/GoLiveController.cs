using KORS.GoLive.Module.Models;
using KORS.GoLive.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KORS.GoLive.Module.Controllers;

[ApiController]
[Route("api/v1/golive")]
[Authorize]
public class GoLiveController : ControllerBase
{
    private readonly IGoLiveOrchestrator _orchestrator;
    private readonly IGoLiveReportService _reportService;
    private readonly ISystemValidationService _systemValidation;
    private readonly ICanonicalLedgerMergeService _ledgerMerge;
    private readonly IParityValidationService _parityValidation;
    private readonly ILedgerRemediationService _ledgerRemediation;
    private readonly ICorridorActivationService _corridorActivation;
    private readonly IGlobalPaymentRecoveryService _paymentRecovery;
    private readonly IPermanentMonitoringService _permanentMonitoring;
    private readonly IAutonomousControlHandoverService _controlHandover;
    private readonly IGlobalOrchestrationService _globalOrchestration;
    private readonly IGoLiveExecutionRegistry _executionRegistry;
    private readonly ILogger<GoLiveController> _logger;

    public GoLiveController(
        IGoLiveOrchestrator orchestrator,
        IGoLiveReportService reportService,
        IGoLiveExecutionRegistry executionRegistry,
        ISystemValidationService systemValidation,
        ICanonicalLedgerMergeService ledgerMerge,
        IParityValidationService parityValidation,
        ILedgerRemediationService ledgerRemediation,
        ICorridorActivationService corridorActivation,
        IGlobalPaymentRecoveryService paymentRecovery,
        IPermanentMonitoringService permanentMonitoring,
        IAutonomousControlHandoverService controlHandover,
        IGlobalOrchestrationService globalOrchestration,
        ILogger<GoLiveController> logger)
    {
        _orchestrator = orchestrator;
        _reportService = reportService;
        _executionRegistry = executionRegistry;
        _systemValidation = systemValidation;
        _ledgerMerge = ledgerMerge;
        _parityValidation = parityValidation;
        _ledgerRemediation = ledgerRemediation;
        _corridorActivation = corridorActivation;
        _paymentRecovery = paymentRecovery;
        _permanentMonitoring = permanentMonitoring;
        _controlHandover = controlHandover;
        _globalOrchestration = globalOrchestration;
        _logger = logger;
    }

    /// <summary>
    /// Execute the full KORS Global Autonomy Go-Live pipeline (all 16 sections).
    /// FAIL CLOSED on any validation failure. The pipeline runs detached from the
    /// request — a client disconnect or proxy timeout must never cancel a
    /// sovereign execution. Returns 202 immediately; poll GET execute/status
    /// for the terminal state and final report.
    /// </summary>
    [HttpPost("execute")]
    public IActionResult ExecuteGoLive()
    {
        if (!_executionRegistry.TryStart(out var run, out var runToken))
        {
            return Conflict(new
            {
                error = "A go-live execution is already running",
                runId = run.RunId,
                status = run.Status,
                startedUtc = run.StartedUtc,
                halted = false
            });
        }

        var runId = run.RunId;
        _ = Task.Run(async () =>
        {
            try
            {
                var report = await _orchestrator.ExecuteGoLiveAsync(runToken);
                var markdown = await _reportService.GenerateMarkdownReportAsync(report, CancellationToken.None);
                _executionRegistry.MarkSucceeded(runId, report, markdown);
            }
            catch (InvalidOperationException ex) when (ex.Message.StartsWith("GO-LIVE HALTED"))
            {
                _logger.LogError(ex, "GO-LIVE halted (detached run {RunId})", runId);
                _executionRegistry.MarkFailed(runId, ex.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GO-LIVE halted (detached run {RunId})", runId);
                _executionRegistry.MarkFailed(runId, ex.Message);
            }
        });

        return Accepted(new { runId = run.RunId, status = run.Status, startedUtc = run.StartedUtc });
    }

    /// <summary>
    /// Poll the detached go-live execution state. Returns the active or most
    /// recent run; when terminal, includes the final report and markdown.
    /// </summary>
    [HttpGet("execute/status")]
    public IActionResult GetExecutionStatus([FromQuery] string? runId)
    {
        var run = _executionRegistry.Get(runId);
        if (run is null)
            return NotFound(new { error = runId is null ? "No go-live execution recorded" : $"Unknown runId {runId}" });

        if (run.Status == "RUNNING")
            return Ok(new { run.RunId, run.Status, run.StartedUtc });

        return Ok(new
        {
            run.RunId,
            run.Status,
            run.StartedUtc,
            run.CompletedUtc,
            run.Error,
            report = run.Report,
            markdown = run.Markdown,
        });
    }

    /// <summary>
    /// Execute Section 1 only — System Validation.
    /// </summary>
    [HttpPost("validate")]
    public async Task<IActionResult> ValidateSystems(CancellationToken ct)
    {
        try
        {
            var result = await _systemValidation.ValidateAllSystemsAsync(ct);
            return result.AllHealthy ? Ok(result) : StatusCode(503, result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GO-LIVE HALTED: System validation failed");
            return StatusCode(500, new { error = ex.Message, halted = true, section = "SYSTEM_VALIDATION" });
        }
    }

    /// <summary>
    /// Execute Section 8 only — Ledger Merge for all corridors.
    /// </summary>
    [HttpPost("ledger-merge")]
    public async Task<IActionResult> MergeLedgers(CancellationToken ct)
    {
        var snapshots = await _ledgerMerge.MergeAllCorridorsAsync(ct);
        return Ok(snapshots);
    }

    /// <summary>
    /// Execute Section 12 only — Parity Validation for all corridors.
    /// </summary>
    [HttpPost("parity-validation")]
    public async Task<IActionResult> ValidateParity(CancellationToken ct)
    {
        var snapshots = await _ledgerMerge.MergeAllCorridorsAsync(ct);
        var results = await _parityValidation.ValidateAllParityAsync(snapshots, ct);
        return Ok(results);
    }

    /// <summary>
    /// Execute Section 9 — Ledger Remediation for all corridors.
    /// Resolves drift across all repair classes: rail/GL/nostro/suspense/vault/clearing.
    /// </summary>
    [HttpPost("ledger-remediation")]
    public async Task<IActionResult> RemediateLedgers(CancellationToken ct)
    {
        try
        {
            var snapshots = await _ledgerMerge.MergeAllCorridorsAsync(ct);
            var results = await _ledgerRemediation.RemediateAllAsync(snapshots, ct);
            return Ok(results);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 9] Ledger remediation failed");
            return StatusCode(500, new { error = ex.Message, section = "LEDGER_REMEDIATION" });
        }
    }

    /// <summary>
    /// Execute Section 9 for a single corridor — targeted ledger remediation.
    /// </summary>
    [HttpPost("ledger-remediation/{corridor}")]
    public async Task<IActionResult> RemediateCorridor(string corridor, [FromBody] DriftScore driftScore, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(corridor))
            return BadRequest(new { error = "corridor is required" });
        try
        {
            var result = await _ledgerRemediation.RemediateCorridorAsync(corridor, driftScore, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 9] Remediation failed for corridor {Corridor}", corridor);
            return StatusCode(500, new { error = ex.Message, corridor, section = "LEDGER_REMEDIATION" });
        }
    }

    /// <summary>
    /// Execute Section 10 — Global Payment Recovery Sweep.
    /// Locates all unresolved transactions, gathers evidence, retries posting.
    /// </summary>
    [HttpPost("recovery-sweep")]
    public async Task<IActionResult> ExecuteRecoverySweep(CancellationToken ct)
    {
        try
        {
            var result = await _paymentRecovery.ExecuteRecoverySweepAsync(ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 10] Recovery sweep failed");
            return StatusCode(500, new { error = ex.Message, section = "PAYMENT_RECOVERY" });
        }
    }

    /// <summary>
    /// Execute Section 13 — Corridor Re-Activation.
    /// Activates corridors after parity is validated and Sentinel approves.
    /// </summary>
    [HttpPost("corridor-activation")]
    public async Task<IActionResult> ActivateCorridors(CancellationToken ct)
    {
        try
        {
            var snapshots = await _ledgerMerge.MergeAllCorridorsAsync(ct);
            var parityResults = await _parityValidation.ValidateAllParityAsync(snapshots, ct);
            var results = await _corridorActivation.ActivateCorridorsAsync(snapshots, parityResults, ct);
            return Ok(results);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 13] Corridor activation failed");
            return StatusCode(503, new { error = ex.Message, section = "CORRIDOR_ACTIVATION" });
        }
    }

    /// <summary>
    /// Execute Section 14 — Permanent Monitoring Activation.
    /// Activates continuous monitoring loops: settlement, parity, nostro drift, suspense, vault sync.
    /// </summary>
    [HttpPost("monitoring/activate")]
    public async Task<IActionResult> ActivatePermanentMonitoring(CancellationToken ct)
    {
        try
        {
            var loops = await _permanentMonitoring.ActivateAllMonitoringLoopsAsync(ct);
            return Ok(loops);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 14] Monitoring activation failed");
            return StatusCode(500, new { error = ex.Message, section = "PERMANENT_MONITORING" });
        }
    }

    /// <summary>
    /// Get current state of a specific monitoring loop.
    /// </summary>
    [HttpGet("monitoring/{monitorType}")]
    public async Task<IActionResult> GetMonitorLoopState(string monitorType, CancellationToken ct)
    {
        if (string.IsNullOrEmpty(monitorType))
            return BadRequest(new { error = "monitorType is required" });
        try
        {
            var state = await _permanentMonitoring.GetLoopStateAsync(monitorType, ct);
            return Ok(state);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get monitoring loop state for {MonitorType}", monitorType);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Execute Section 15 — Autonomous Control Handover.
    /// Transfers runtime supervision to Sentinel and GBCC.
    /// </summary>
    [HttpPost("handover")]
    public async Task<IActionResult> ExecuteControlHandover(CancellationToken ct)
    {
        try
        {
            var result = await _controlHandover.ExecuteHandoverAsync(ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[SECTION 15] Control handover failed");
            return StatusCode(500, new { error = ex.Message, section = "CONTROL_HANDOVER" });
        }
    }

    /// <summary>
    /// Run all global orchestrations — vault pairing, account lifecycle, corridor activation,
    /// ledger reconciliation, rail sync, treasury, KYC, connector integration, and more.
    /// </summary>
    [HttpPost("orchestration/run-all")]
    public async Task<IActionResult> RunAllOrchestrations([FromBody] GlobalOrchestrationRequest request, CancellationToken ct)
    {
        if (request?.Deployment == null)
            return BadRequest(new { error = "Deployment result is required" });
        if (request.Merge == null)
            return BadRequest(new { error = "Merge result is required" });
        try
        {
            var result = await _globalOrchestration.RunAllOrchestrationsAsync(request.Deployment, request.Merge, ct);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "[ORCHESTRATION] Global orchestration failed");
            return StatusCode(500, new { error = ex.Message, section = "GLOBAL_ORCHESTRATION" });
        }
    }
}

public class GlobalOrchestrationRequest
{
    public GlobalBankDeploymentResult? Deployment { get; set; }
    public GlobalEntityMergeResult? Merge { get; set; }
}
