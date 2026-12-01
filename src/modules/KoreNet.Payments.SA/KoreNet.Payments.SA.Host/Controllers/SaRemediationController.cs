using KoreNet.Payments.SA.Application.Remediation;
using KoreNet.Payments.SA.Application.Remediation.Models;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Payments.SA.Host.Controllers;

[ApiController]
[Route("sa/remediation")]
public sealed class SaRemediationController : ControllerBase
{
    private readonly ISaRemediationPipeline _pipeline;
    private readonly ISaSweepExecutor _sweepExecutor;
    private readonly IGlobalRepairPlaybookExecutor _repairExecutor;

    public SaRemediationController(
        ISaRemediationPipeline pipeline,
        ISaSweepExecutor sweepExecutor,
        IGlobalRepairPlaybookExecutor repairExecutor)
    {
        _pipeline = pipeline;
        _sweepExecutor = sweepExecutor;
        _repairExecutor = repairExecutor;
    }

    /// <summary>
    /// Run.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [Authorize]
    [HttpPost("run")]
    public async Task<IActionResult> Run([FromBody] RemediationRequest request, CancellationToken ct)
    {
        var result = await _pipeline.RunAsync(request, ct);
        return Ok(result);
    }

    /// <summary>
    /// Sweep.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [Authorize]
    [HttpPost("sweep")]
    public async Task<IActionResult> Sweep([FromBody] SweepRequest request, CancellationToken ct)
    {
        var result = await _sweepExecutor.ExecuteAsync(request, ct);
        return Ok(result);
    }

    [Authorize]
    /// <summary>
    /// Global Repair.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("global-repair")]
    public async Task<IActionResult> GlobalRepair([FromBody] GlobalRepairRequest request, CancellationToken ct)
    {
        var result = await _repairExecutor.ExecuteAsync(request, ct);
        return Ok(result);
    }
}
