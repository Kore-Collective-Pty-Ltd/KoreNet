using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Services;
using Sentinel.Core.Models;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class EmergencyPaymentController : ControllerBase
{
    private readonly ILogger<EmergencyPaymentController> _logger;
    private readonly IEmergencyPaymentService _emergencyPaymentService;

    public EmergencyPaymentController(
        ILogger<EmergencyPaymentController> logger,
        IEmergencyPaymentService emergencyPaymentService)
    {
        _logger = logger;
        _emergencyPaymentService = emergencyPaymentService;
    }

    [HttpPost("create")]
    public async Task<IActionResult> CreateEmergencyPayment([FromBody] Sentinel.Core.Models.EmergencyPaymentRequest request)
    {
        try
        {
            var coreRequest = new Sentinel.Core.Models.EmergencyPaymentRequest
            {
                Amount = request.Amount,
                Currency = request.Currency,
                Destination = request.Destination,
                DestinationAccount = request.DestinationAccount,
                EmergencyReason = request.EmergencyReason,
                RequestedBy = request.RequestedBy
            };
            var result = await _emergencyPaymentService.CreateEmergencyPayment(coreRequest);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating emergency payment");
            return StatusCode(500, new { error = "Failed to create emergency payment", details = ex.Message });
        }
    }

    [HttpPost("{paymentId}/approve")]
    public async Task<IActionResult> ApproveEmergencyPayment(Guid paymentId, [FromBody] ApprovalRequest request)
    {
        try
        {
            var result = await _emergencyPaymentService.ApproveEmergencyPayment(paymentId, request.Approver, request.Signature);
            return Ok(new { approved = result });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error approving emergency payment");
            return StatusCode(500, new { error = "Failed to approve emergency payment", details = ex.Message });
        }
    }

    [HttpPost("{paymentId}/execute")]
    public async Task<IActionResult> ExecuteEmergencyPayment(Guid paymentId)
    {
        try
        {
            var result = await _emergencyPaymentService.ExecuteEmergencyPayment(paymentId);
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing emergency payment");
            return StatusCode(500, new { error = "Failed to execute emergency payment", details = ex.Message });
        }
    }

    [HttpGet("pending")]
    public async Task<IActionResult> GetPendingEmergencyPayments()
    {
        try
        {
            var result = await _emergencyPaymentService.GetPendingEmergencyPayments();
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving pending emergency payments");
            return StatusCode(500, new { error = "Failed to retrieve pending emergency payments", details = ex.Message });
        }
    }

    [HttpGet("{paymentId}")]
    public async Task<IActionResult> GetEmergencyPayment(Guid paymentId)
    {
        try
        {
            var result = await _emergencyPaymentService.GetEmergencyPayment(paymentId);
            if (result == null)
            {
                return NotFound();
            }
            return Ok(result);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving emergency payment");
            return StatusCode(500, new { error = "Failed to retrieve emergency payment", details = ex.Message });
        }
    }

    [HttpGet("status")]
    public async Task<IActionResult> GetStatus()
    {
        try
        {
            var pending = await _emergencyPaymentService.GetPendingEmergencyPayments();
            return Ok(new { status = "operational", pendingPayments = pending.Count, systemReady = true });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving emergency payment status");
            return StatusCode(500, new { error = "Failed to retrieve status", details = ex.Message });
        }
    }

    public class ApprovalRequest
    {
        public string Approver { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
    }
}

public class EmergencyPaymentRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = "USD";
    public string Destination { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string EmergencyReason { get; set; } = string.Empty;
    public string RequestedBy { get; set; } = string.Empty;
    public string EmergencyCode { get; set; } = string.Empty;
}
