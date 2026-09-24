using Microsoft.AspNetCore.Mvc;
using SentinelWebApi.Services;
using System.Text.Json;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/v1/compliance")]
public class ComplianceWebhookController : ControllerBase
{
    private readonly ComplianceWebhookService _complianceService;
    private readonly ILogger<ComplianceWebhookController> _logger;
    private const int MAX_CONTENT_LENGTH = 16 * 1024 * 1024; // 16MB

    public ComplianceWebhookController(
        ComplianceWebhookService complianceService,
        ILogger<ComplianceWebhookController> logger)
    {
        _complianceService = complianceService;
        _logger = logger;
    }

    private IActionResult ValidateWebhookRequest()
    {
        if (Request.ContentLength > MAX_CONTENT_LENGTH)
        {
            return StatusCode(413, new { error = "Payload too large" });
        }

        var signature = Request.Headers["X-Signature-SHA256"].FirstOrDefault();
        if (string.IsNullOrEmpty(signature))
        {
            return Unauthorized(new { error = "Missing signature" });
        }

        return null!; // Production: null-forgiving return
    }

    private async Task<bool> VerifySignatureAsync()
    {
        var signature = Request.Headers["X-Signature-SHA256"].FirstOrDefault();
        if (string.IsNullOrEmpty(signature))
        {
            return false;
        }

        Request.EnableBuffering();
        Request.Body.Position = 0;
        
        using var reader = new StreamReader(Request.Body, leaveOpen: true);
        var body = await reader.ReadToEndAsync();
        
        Request.Body.Position = 0;

        return _complianceService.VerifyWebhookSignature(body, signature);
    }

    /// <summary>
    /// Approval Callback.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("approval/callback")]
    [ProducesResponseType(typeof(ApprovalCallbackResponse), 200)]
    [ProducesResponseType(400)]
    [ProducesResponseType(401)]
    public async Task<IActionResult> ApprovalCallback([FromBody] ApprovalCallbackRequest request)
    {
        try
        {
            var validationError = ValidateWebhookRequest();
            if (validationError != null)
            {
                return validationError;
            }

            if (!await VerifySignatureAsync())
            {
                return Unauthorized(new { error = "Invalid signature" });
            }

            if (string.IsNullOrEmpty(request.TransactionId) || 
                string.IsNullOrEmpty(request.Status) || 
                string.IsNullOrEmpty(request.ApprovedBy))
            {
                return BadRequest(new { error = "Missing required fields: transactionId, status, approvedBy" });
            }

            var result = await _complianceService.UpdateApprovalStateAsync(request);

            _logger.LogInformation("Approval callback processed: {TransactionId} -> {Status}", 
                request.TransactionId, request.Status);

            return Ok(new ApprovalCallbackResponse
            {
                Status = "success",
                Message = "Approval state updated",
                Data = result
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Approval callback error for transaction: {TransactionId}", 
                request?.TransactionId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Incident Notify.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("incident/notify")]
    [ProducesResponseType(typeof(IncidentNotifyResponse), 201)]
    [ProducesResponseType(400)]
    [ProducesResponseType(401)]
    public async Task<IActionResult> IncidentNotify([FromBody] ComplianceIncidentRequest request)
    {
        try
        {
            var validationError = ValidateWebhookRequest();
            if (validationError != null)
            {
                return validationError;
            }

            if (!await VerifySignatureAsync())
            {
                return Unauthorized(new { error = "Invalid signature" });
            }

            if (string.IsNullOrEmpty(request.Type) || 
                string.IsNullOrEmpty(request.Description))
            {
                return BadRequest(new { error = "Missing required fields: type, description" });
            }

            var incident = await _complianceService.LogIncidentAsync(request);

            _logger.LogWarning("Compliance incident logged: {IncidentId} - {Type}", 
                incident.IncidentId, request.Type);

            return StatusCode(201, new IncidentNotifyResponse
            {
                Status = "success",
                Message = "Incident logged",
                IncidentId = incident.IncidentId,
                Incident = incident
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Incident notification error: {Type}", request?.Type);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Health Check.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("health")]
    [ProducesResponseType(typeof(ComplianceHealthStatus), 200)]
    public async Task<IActionResult> HealthCheck()
    {
        try
        {
            var healthStatus = await _complianceService.GetHealthStatusAsync();
            return Ok(healthStatus);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Health check error");
            return StatusCode(500, new { 
                status = "unhealthy", 
                error = "Health check failed" 
            });
        }
    }

    /// <summary>
    /// Get Approval State.
    /// </summary>
    /// <param name="transactionId">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("approval/{transactionId}")]
    [ProducesResponseType(typeof(ApprovalState), 200)]
    [ProducesResponseType(404)]
    public IActionResult GetApprovalState(string transactionId)
    {
        try
        {
            var state = _complianceService.GetApprovalState(transactionId);

            if (state == null)
            {
                return NotFound(new { error = "Approval state not found" });
            }

            return Ok(state);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving approval state: {TransactionId}", transactionId);
            return StatusCode(500, new { error = "Internal server error" });
        }
    }

    /// <summary>
    /// Get Incidents.
    /// </summary>
    /// <param name="null">The null parameter.</param>
    /// <param name="null">The null parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("incidents")]
    [ProducesResponseType(typeof(IncidentsListResponse), 200)]
    public IActionResult GetIncidents([FromQuery] string? severity = null, [FromQuery] string? status = null)
    {
        try
        {
            var incidents = _complianceService.GetIncidents(severity, status);

            return Ok(new IncidentsListResponse
            {
                Count = incidents.Count,
                Severity = severity,
                Status = status,
                Incidents = incidents
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving incidents");
            return StatusCode(500, new { error = "Internal server error" });
        }
    }
}

public class ApprovalCallbackResponse
{
    public required string Status { get; set; }
    public required string Message { get; set; }
    public required ApprovalState Data { get; set; }
}

public class IncidentNotifyResponse
{
    public required string Status { get; set; }
    public required string Message { get; set; }
    public required string IncidentId { get; set; }
    public required ComplianceIncident Incident { get; set; }
}

public class IncidentsListResponse
{
    public int Count { get; set; }
    public string? Severity { get; set; }
    public string? Status { get; set; }
    public required List<ComplianceIncident> Incidents { get; set; }
}
