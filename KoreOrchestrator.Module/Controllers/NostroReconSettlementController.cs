using KoreOrchestrator.Module.Configuration;
using KoreOrchestrator.Module.Models;
using KoreOrchestrator.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreOrchestrator.Module.Controllers;

/// <summary>
/// Nostro Reconciliation Settlement Orchestrator API
/// 
/// Honours all payments subject to nostro reconciliation.
/// Corrects all historical payments to date and produces a unified view
/// marrying payment state, nostro recon status, and settlement status.
/// </summary>
[ApiController]
[Route("api/v1/nostro-recon-settlement")]
[Authorize]
public class NostroReconSettlementController : ControllerBase
{
    private readonly INostroReconSettlementOrchestrator _orchestrator;
    private readonly ILogger<NostroReconSettlementController> _logger;

    public NostroReconSettlementController(
        INostroReconSettlementOrchestrator orchestrator,
        ILogger<NostroReconSettlementController> logger)
    {
        _orchestrator = orchestrator;
        _logger = logger;
    }

    /// <summary>
    /// Honour all payments subject to nostro reconciliation.
    /// Reconciles all nostro accounts, corrects historical payments to date,
    /// settles all payments that pass reconciliation, and produces a unified view.
    /// </summary>
    [HttpPost("honour-all")]
    [AllowAnonymous]
    [ValidateLickSignature]
    public async Task<IActionResult> HonourAllPayments(
        [FromBody] HonourAllPaymentsRequest request, CancellationToken ct)
    {
        _logger.LogInformation(
            "NostroReconSettlement API: honour-all-payments requested, Bank={BankId}, Currency={Currency}, DryRun={DryRun}",
            request.BankId ?? "ALL", request.Currency ?? "ALL", request.DryRun);

        var result = await _orchestrator.HonourAllPaymentsAsync(request, ct);
        return Ok(result);
    }

    /// <summary>
    /// Get the unified view of all payments married to their nostro recon and settlement status.
    /// Provides total visibility across payment lifecycle, nostro positions, and settlement state.
    /// </summary>
    [HttpGet("unified-view")]
    public async Task<IActionResult> GetUnifiedView(
        [FromQuery] string? bankId,
        [FromQuery] string? currency,
        [FromQuery] string? status,
        [FromQuery] string? nostroReconStatus,
        [FromQuery] string? settlementStatus,
        [FromQuery] DateTime? fromDate,
        [FromQuery] DateTime? toDate,
        [FromQuery] int limit = 500,
        CancellationToken ct = default)
    {
        var request = new UnifiedViewRequest
        {
            BankId = bankId,
            Currency = currency,
            Status = status,
            NostroReconStatus = nostroReconStatus,
            SettlementStatus = settlementStatus,
            FromDate = fromDate,
            ToDate = toDate,
            Limit = limit
        };

        var result = await _orchestrator.GetUnifiedViewAsync(request, ct);
        return Ok(result);
    }

    /// <summary>
    /// Get the status of a specific honour-all-payments run.
    /// </summary>
    [HttpGet("runs/{runId}")]
    public async Task<IActionResult> GetRunStatus(string runId, CancellationToken ct)
    {
        var result = await _orchestrator.GetRunStatusAsync(runId, ct);
        return result == null ? NotFound(new { error = "Run not found", runId }) : Ok(result);
    }

    /// <summary>
    /// Honour all payments with default settings (correct all historical, all banks, all currencies).
    /// Convenience endpoint for quick execution.
    /// </summary>
    [HttpPost("honour-all/execute")]
    [AllowAnonymous]
    [ValidateLickSignature]
    public async Task<IActionResult> ExecuteHonourAll(
        [FromQuery] string? bankId = null,
        [FromQuery] string? currency = null,
        CancellationToken ct = default)
    {
        var request = new HonourAllPaymentsRequest
        {
            BankId = bankId,
            Currency = currency,
            CorrectHistorical = true,
            SettlementRail = "Auto"
        };

        var result = await _orchestrator.HonourAllPaymentsAsync(request, ct);
        return Ok(result);
    }

    /// <summary>
    /// Dry run — reconcile and report without executing settlement.
    /// Shows what would happen if honour-all was executed.
    /// </summary>
    [HttpPost("honour-all/dry-run")]
    [AllowAnonymous]
    [ValidateLickSignature]
    public async Task<IActionResult> DryRunHonourAll(
        [FromBody] HonourAllPaymentsRequest request, CancellationToken ct)
    {
        request.DryRun = true;
        var result = await _orchestrator.HonourAllPaymentsAsync(request, ct);
        return Ok(result);
    }

    /// <summary>
    /// Health check for the nostro recon settlement orchestrator.
    /// </summary>
    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> Health()
    {
        var healthy = await _orchestrator.GetHealthAsync();
        return Ok(new
        {
            healthy,
            module = "NostroReconSettlementOrchestrator",
            version = "7.7.8",
            capabilities = new
            {
                honourAllPayments = true,
                correctHistorical = true,
                unifiedView = true,
                nostroReconciliation = true,
                batchSettlement = true,
                lickAuthentication = true,
                dryRunSupport = true
            }
        });
    }
}
