using KoreNet.Payments.SA.Application.Remediation;
using KoreNet.Payments.SA.Application.Remediation.Models;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers.SA;

[ApiController]
[Route("sa/remediation")]
[Authorize]
public sealed class SaRemediationController : ControllerBase
{
    private readonly ISaRemediationPipeline _pipeline;
    private readonly ISaSweepExecutor _sweepExecutor;
    private readonly ILogger<SaRemediationController> _logger;

    public SaRemediationController(ISaRemediationPipeline pipeline, ISaSweepExecutor sweepExecutor, ILogger<SaRemediationController> logger)
    {
        _pipeline = pipeline;
        _sweepExecutor = sweepExecutor;
        _logger = logger;
    }

    /// <summary>
    /// Run Remediation.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("run")]
    [ProducesResponseType(typeof(RemediationResult), StatusCodes.Status200OK)]
    public async Task<IActionResult> RunRemediation([FromBody] RemediationRequest request, CancellationToken ct)
    {
        var correlationId = HttpContext.TraceIdentifier;
        _logger.LogInformation("SA remediation run requested for txn {TxnId}, correlation={CorrelationId}",
            request.TransactionId, correlationId);

        var req = request with { CorrelationId = correlationId };
        var result = await _pipeline.RunAsync(req, ct);
        return Ok(result);
    }

    /// <summary>
    /// Run Sweep.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("sweep")]
    [ProducesResponseType(typeof(SweepResult), StatusCodes.Status200OK)]
    public async Task<IActionResult> RunSweep([FromBody] SweepRequest request, CancellationToken ct)
    {
        _logger.LogInformation("SA sweep requested: scope={Scope}, mode={Mode}", request.Scope, request.Mode);
        var result = await _sweepExecutor.ExecuteAsync(request, ct);
        return Ok(result);
    }
}
