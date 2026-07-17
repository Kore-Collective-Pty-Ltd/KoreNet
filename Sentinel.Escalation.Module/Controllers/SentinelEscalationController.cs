using KoreNet.Sentinel.Contracts.DTOs;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Sentinel.Escalation.Module.Services;

namespace Sentinel.Escalation.Module.Controllers;

/// <summary>
/// API controller for Sentinel escalation workflow.
/// Implements POST /sentinel/escalation/v1/case/action
/// </summary>
[ApiController]
[Route("sentinel/escalation/v1")]
public class SentinelEscalationController : ControllerBase
{
    private readonly ILogger<SentinelEscalationController> _logger;
    private readonly SentinelWorkflowService _workflowService;

    public SentinelEscalationController(
        ILogger<SentinelEscalationController> logger,
        SentinelWorkflowService workflowService)
    {
        _logger = logger;
        _workflowService = workflowService;
    }

    /// <summary>
    /// Process a case action (escalation, closure, etc.).
    /// </summary>
    [HttpPost("case/action")]
    [ProducesResponseType(typeof(SentinelCaseActionResponseDto), 200)]
    [ProducesResponseType(typeof(ErrorResponseDto), 400)]
    public async Task<IActionResult> ProcessCaseAction(
        [FromBody] SentinelCaseActionRequestDto request,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation(
            "Processing case action: RequestId={RequestId}, KoreId={KoreId}, Action={Action}",
            request.RequestId, request.Case?.KoreId, request.Action?.Type);

        var response = await _workflowService.ProcessActionAsync(request, cancellationToken);

        if (!response.Ok)
        {
            return BadRequest(new ErrorResponseDto
            {
                Error = "Validation failed",
                Details = response.Errors
            });
        }

        return Ok(response);
    }
}
