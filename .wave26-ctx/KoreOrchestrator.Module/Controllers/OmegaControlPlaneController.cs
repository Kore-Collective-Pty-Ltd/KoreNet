using System.Text.Json;
using KoreOrchestrator.Module.Models;
using KoreOrchestrator.Module.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreOrchestrator.Module.Controllers;

[ApiController]
[Route("api/omega-control-plane")]
[Authorize]
public sealed class OmegaControlPlaneController(
    IOmegaControlPlaneDecisionService decisionService,
    ILogger<OmegaControlPlaneController> logger) : ControllerBase
{
    [HttpPost("evaluate")]
    [ProducesResponseType<OmegaControlPlaneReceipt>(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status503ServiceUnavailable)]
    public async Task<ActionResult<OmegaControlPlaneReceipt>> EvaluateAsync(
        [FromBody] OmegaOperationRequest request,
        CancellationToken cancellationToken)
    {
        try
        {
            var receipt = await decisionService
                .EvaluateAndPublishAsync(request, cancellationToken)
                .ConfigureAwait(false);

            logger.LogInformation(
                "OMEGA control-plane decision published correlationId={CorrelationId} auditId={AuditId} decision={Decision}",
                request.CorrelationId,
                receipt.Result.AuditId,
                receipt.Result.Decision);
            return Ok(receipt);
        }
        catch (Exception exception) when (exception is ArgumentException or JsonException)
        {
            logger.LogWarning(
                exception,
                "OMEGA control-plane request rejected at ingress correlationId={CorrelationId}",
                request.CorrelationId);
            return BadRequest(new
            {
                code = "OMEGA_REQUEST_INVALID",
                correlationId = request.CorrelationId,
                detail = exception.Message
            });
        }
        catch (Exception exception)
        {
            logger.LogError(
                exception,
                "OMEGA control-plane decision could not be durably published correlationId={CorrelationId}",
                request.CorrelationId);
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                code = "OMEGA_DECISION_NOT_PUBLISHED",
                correlationId = request.CorrelationId
            });
        }
    }
}