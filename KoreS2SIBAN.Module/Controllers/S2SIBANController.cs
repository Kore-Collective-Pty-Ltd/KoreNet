using KoreS2SIBAN.Module.Models;
using KoreS2SIBAN.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreS2SIBAN.Module.Controllers;

[ApiController]
[Route("api/s2s-iban")]
[Authorize]
public class S2SIBANController : ControllerBase
{
    private readonly ILogger<S2SIBANController> _logger;
    private readonly IS2SIBANOrchestrationService _orchestration;
    private readonly ISLAMonitoringService _slaMonitoring;

    public S2SIBANController(
        ILogger<S2SIBANController> logger,
        IS2SIBANOrchestrationService orchestration,
        ISLAMonitoringService slaMonitoring)
    {
        _logger = logger;
        _orchestration = orchestration;
        _slaMonitoring = slaMonitoring;
    }

    /// <summary>
    /// Process Transfer.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("transfer")]
    [ProducesResponseType(typeof(IBANTransferResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status500InternalServerError)]
    public async Task<ActionResult<IBANTransferResponse>> ProcessTransfer([FromBody] IBANTransferRequest request)
    {
        try
        {
            _logger.LogInformation("Processing IBAN transfer: {Amount} {Currency}", request.Amount, request.Currency);

            var response = await _orchestration.ProcessIBANTransferAsync(request);

            if (!response.Success)
            {
                return BadRequest(response);
            }

            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing IBAN transfer");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Onboard Sovereign Entity.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("onboard")]
    [ProducesResponseType(typeof(SovereignOnboardingResponse), StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status500InternalServerError)]
    public async Task<ActionResult<SovereignOnboardingResponse>> OnboardSovereignEntity([FromBody] SovereignOnboardingRequest request)
    {
        try
        {
            _logger.LogInformation("Onboarding sovereign entity: {EntityName}", request.EntityName);

            var response = await _orchestration.ProcessSovereignOnboardingAsync(request);

            if (!response.Success)
            {
                return BadRequest(response);
            }

            return Ok(response);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error onboarding sovereign entity");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Get SLA Metrics.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("sla/metrics")]
    [ProducesResponseType(typeof(SLAMetrics), StatusCodes.Status200OK)]
    public async Task<ActionResult<SLAMetrics>> GetSLAMetrics()
    {
        try
        {
            var metrics = await _slaMonitoring.GetCurrentMetricsAsync();
            return Ok(metrics);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting SLA metrics");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>
    /// Health.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    [AllowAnonymous]
    public IActionResult Health()
    {
        return Ok(new
        {
            service = "KoreS2SIBAN.Module",
            version = "77.7.7",
            status = "healthy",
            timestamp = DateTime.UtcNow
        });
    }
}
