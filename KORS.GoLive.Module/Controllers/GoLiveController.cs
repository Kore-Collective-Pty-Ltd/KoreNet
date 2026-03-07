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
    private readonly ILogger<GoLiveController> _logger;

    public GoLiveController(
        IGoLiveOrchestrator orchestrator,
        IGoLiveReportService reportService,
        ISystemValidationService systemValidation,
        ICanonicalLedgerMergeService ledgerMerge,
        IParityValidationService parityValidation,
        ILogger<GoLiveController> logger)
    {
        _orchestrator = orchestrator;
        _reportService = reportService;
        _systemValidation = systemValidation;
        _ledgerMerge = ledgerMerge;
        _parityValidation = parityValidation;
        _logger = logger;
    }

    /// <summary>
    /// Execute the full KORS Global Autonomy Go-Live pipeline (all 16 sections).
    /// FAIL CLOSED on any validation failure.
    /// </summary>
    [HttpPost("execute")]
    public async Task<IActionResult> ExecuteGoLive(CancellationToken ct)
    {
        try
        {
            var report = await _orchestrator.ExecuteGoLiveAsync(ct);
            var markdown = await _reportService.GenerateMarkdownReportAsync(report, ct);
            return Ok(new { report, markdown });
        }
        catch (InvalidOperationException ex) when (ex.Message.StartsWith("GO-LIVE HALTED"))
        {
            return StatusCode(503, new { error = ex.Message, halted = true });
        }
        catch (HttpRequestException ex)
        {
            _logger.LogError(ex, "GO-LIVE HALTED: Downstream service unreachable");
            return StatusCode(503, new { error = "GO-LIVE HALTED: Downstream service unreachable", halted = true, section = "DOWNSTREAM_FAILURE" });
        }
        catch (TaskCanceledException ex) when (!ct.IsCancellationRequested)
        {
            _logger.LogError(ex, "GO-LIVE HALTED: Downstream service timeout");
            return StatusCode(503, new { error = "GO-LIVE HALTED: Downstream service timeout", halted = true, section = "DOWNSTREAM_TIMEOUT" });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GO-LIVE HALTED: Unhandled exception");
            return StatusCode(500, new { error = "GO-LIVE HALTED: Unhandled exception", halted = true, section = "UNKNOWN" });
        }
    }

    /// <summary>
    /// Execute Section 1 only — System Validation.
    /// </summary>
    [HttpPost("validate")]
    public async Task<IActionResult> ValidateSystems(CancellationToken ct)
    {
        var result = await _systemValidation.ValidateAllSystemsAsync(ct);
        return result.AllHealthy ? Ok(result) : StatusCode(503, result);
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
}
