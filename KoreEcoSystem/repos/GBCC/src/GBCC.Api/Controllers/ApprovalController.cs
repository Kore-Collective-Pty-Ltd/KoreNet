using GBCC.Core.Services;
using GBCC.Core.Models;
using Microsoft.AspNetCore.Mvc;

namespace GBCC.Api.Controllers;

[ApiController]
[Route("api/v1/gbcc/approvals")]
public class ApprovalController : ControllerBase
{
    private readonly ApprovalService _approvals;
    private readonly ILogger<ApprovalController> _logger;

    public ApprovalController(ApprovalService approvals, ILogger<ApprovalController> logger)
    {
        _approvals = approvals;
        _logger = logger;
    }

    /// <summary>Create a new quorum-based approval request.</summary>
    [HttpPost]
    public IActionResult CreateRequest([FromBody] CreateApprovalRequest request)
    {
        if (string.IsNullOrEmpty(request.RequestType))
            return BadRequest(new { error = "requestType is required" });
        if (string.IsNullOrEmpty(request.RequestedBy))
            return BadRequest(new { error = "requestedBy is required" });
        try
        {
            var result = _approvals.CreateRequest(
                request.RequestType,
                request.RequestedBy,
                request.Description ?? string.Empty,
                request.RequiredApprovals ?? 2);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to create approval request");
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Approve a pending request.</summary>
    [HttpPost("{requestId}/approve")]
    public IActionResult Approve(string requestId, [FromBody] ApproveRequest request)
    {
        if (string.IsNullOrEmpty(requestId))
            return BadRequest(new { error = "requestId is required" });
        if (string.IsNullOrEmpty(request.Approver))
            return BadRequest(new { error = "approver is required" });
        try
        {
            var result = _approvals.Approve(requestId, request.Approver);
            return Ok(result);
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "Approval rejected for {RequestId}", requestId);
            return BadRequest(new { error = ex.Message });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Approve failed for {RequestId}", requestId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Reject a pending request.</summary>
    [HttpPost("{requestId}/reject")]
    public IActionResult Reject(string requestId, [FromBody] RejectRequest request)
    {
        if (string.IsNullOrEmpty(requestId))
            return BadRequest(new { error = "requestId is required" });
        if (string.IsNullOrEmpty(request.RejectedBy))
            return BadRequest(new { error = "rejectedBy is required" });
        try
        {
            var result = _approvals.Reject(requestId, request.RejectedBy, request.Reason ?? string.Empty);
            return Ok(result);
        }
        catch (InvalidOperationException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Reject failed for {RequestId}", requestId);
            return StatusCode(500, new { error = ex.Message });
        }
    }

    /// <summary>Get all pending approval requests.</summary>
    [HttpGet("pending")]
    public IActionResult GetPending()
    {
        var pending = _approvals.GetPending();
        return Ok(pending);
    }

}

public class CreateApprovalRequest
{
    public string? RequestType { get; set; }
    public string? RequestedBy { get; set; }
    public string? Description { get; set; }
    public int? RequiredApprovals { get; set; }
}

public class ApproveRequest
{
    public string? Approver { get; set; }
}

public class RejectRequest
{
    public string? RejectedBy { get; set; }
    public string? Reason { get; set; }
}
