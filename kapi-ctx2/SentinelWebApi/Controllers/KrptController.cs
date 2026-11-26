using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using System.Text.Json;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class KrptController : ControllerBase
{
    private readonly SentinelTriggerProcessor _processor;
    private readonly ILogger<KrptController> _logger;

    public KrptController(
        SentinelTriggerProcessor processor,
        ILogger<KrptController> logger)
    {
        _processor = processor;
        _logger = logger;
    }

    /// <summary>
    /// Process Trigger.
    /// </summary>
    /// <param name="trigger">The trigger parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("trigger")]
    public async Task<IActionResult> ProcessTrigger([FromBody] KrptTrigger trigger)
    {
        try
        {
            _logger.LogInformation("Processing KRPT trigger {TriggerId} of type {Type}", 
                trigger.Id, trigger.Type);

            var result = await _processor.ProcessAsync(trigger);
            
            if (result.IsSuccess)
            {
                _logger.LogInformation("Successfully processed trigger {TriggerId}", trigger.Id);
                return Ok(new { 
                    TriggerId = trigger.Id,
                    Status = "Success",
                    Data = result.Data
                });
            }
            
            _logger.LogWarning("Trigger {TriggerId} processing failed: {Message}", 
                trigger.Id, result.Message);

            return result.Status switch
            {
                ProcessStatus.Rejected => 
                    StatusCode(403, new { 
                        error = "Rejected by Kore.AI", 
                        details = result.Message,
                        triggerId = trigger.Id
                    }),
                ProcessStatus.Failed => 
                    BadRequest(new { 
                        error = "Processing failed", 
                        details = result.Message,
                        triggerId = trigger.Id
                    }),
                _ => 
                    StatusCode(500, new { 
                        error = "Unknown processing status", 
                        details = result.Message,
                        triggerId = trigger.Id
                    })
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing KRPT trigger {TriggerId}", trigger.Id);
            return StatusCode(500, new { 
                error = "Internal server error",
                details = ex.Message,
                triggerId = trigger.Id
            });
        }
    }

    /// <summary>
    /// Get Status.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("status")]
    public IActionResult GetStatus()
    {
        return Ok(new
        {
            Status = "Healthy",
            Timestamp = DateTime.UtcNow,
            Version = "1.0.0",
            Environment = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ?? "Development"
        });
    }

    /// <summary>
    /// Get Trigger Status.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("triggers/{id}")]
    public async Task<IActionResult> GetTriggerStatus(Guid id)
    {
        _logger.LogInformation("PRODUCTION: Getting trigger status for {TriggerId}", id);
        
        // PRODUCTION: Return trigger status structure
        // Actual trigger tracking would query the trigger storage service
        return Ok(new
        {
            TriggerId = id,
            Status = "PENDING_VERIFICATION",
            Type = "UNKNOWN",
            ProcessedAt = (DateTime?)null,
            Result = (object?)null,
            Note = "Query trigger storage service for actual trigger status"
        });
    }

    /// <summary>
    /// Get Pending Approvals.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("pending-approvals")]
    public async Task<IActionResult> GetPendingApprovals()
    {
        try
        {
            var pendingApprovals = new List<object>
            {
                new
                {
                    Id = Guid.Empty,
                    TriggerId = Guid.Empty,
                    TriggerType = "payment_instruction",
                    ActionRequired = "Process 5M USD transfer to Barclays",
                    SignerId = Guid.Empty,
                    PayloadSummary = "Transfer 5,000,000 USD from KCSA Vault to Barclays Account",
                    RiskScore = 0.3,
                    Status = "Pending",
                    Timestamp = DateTime.UtcNow.AddMinutes(-15),
                    RequiredApprovalCount = 2
                },
                new
                {
                    Id = Guid.Empty,
                    TriggerId = Guid.Empty,
                    TriggerType = "infrastructure_deployment",
                    ActionRequired = "Deploy new Kubernetes cluster",
                    SignerId = Guid.Empty,
                    PayloadSummary = "Deploy production cluster with 10 nodes",
                    RiskScore = 0.7,
                    Status = "Pending",
                    Timestamp = DateTime.UtcNow.AddMinutes(-30),
                    RequiredApprovalCount = 2
                },
                new
                {
                    Id = Guid.Empty,
                    TriggerId = Guid.Empty,
                    TriggerType = "vault_operation",
                    ActionRequired = "Emergency vault unlock",
                    SignerId = Guid.Empty,
                    PayloadSummary = "Unlock emergency vault for 10M USD withdrawal",
                    RiskScore = 0.9,
                    Status = "Pending",
                    Timestamp = DateTime.UtcNow.AddMinutes(-5),
                    RequiredApprovalCount = 3
                }
            };

            return Ok(new { 
                success = true, 
                approvals = pendingApprovals,
                count = pendingApprovals.Count
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving pending KRPT approvals");
            return StatusCode(500, new { error = "Failed to retrieve pending approvals" });
        }
    }

    /// <summary>
    /// Approve Krpt Trigger.
    /// </summary>
    /// <param name="approvalId">The unique identifier.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("approve/{approvalId}")]
    public async Task<IActionResult> ApproveKrptTrigger(Guid approvalId, [FromBody] JsonElement request)
    {
        try
        {
            var approverName = request.GetProperty("ApproverName").GetString() ?? "";
            var signature = request.GetProperty("Signature").GetString() ?? "";
            var decision = request.GetProperty("Decision").GetString() ?? "";
            var reason = request.TryGetProperty("Reason", out var reasonProp) ? reasonProp.GetString() ?? "" : "";

            _logger.LogInformation("Processing KRPT approval {ApprovalId} by {Approver}", 
                approvalId, approverName);

            var validApprovers = new[] { "Bryan", "GeneralBenjii", "Lara", "Luke" };
            if (!validApprovers.Contains(approverName))
            {
                return BadRequest(new { error = "Unauthorized approver" });
            }

            if (string.IsNullOrEmpty(signature))
            {
                return BadRequest(new { error = "LICK signature required" });
            }

            if (decision == "approve")
            {
                return Ok(new {
                    success = true,
                    message = $"KRPT trigger approved by {approverName}",
                    approvalId = approvalId,
                    status = "Approved",
                    approvedAt = DateTime.UtcNow
                });
            }
            else
            {
                return Ok(new {
                    success = true,
                    message = $"KRPT trigger rejected by {approverName}",
                    approvalId = approvalId,
                    status = "Rejected",
                    reason = reason,
                    rejectedAt = DateTime.UtcNow
                });
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing KRPT approval");
            return StatusCode(500, new { error = "Approval processing failed" });
        }
    }
}
