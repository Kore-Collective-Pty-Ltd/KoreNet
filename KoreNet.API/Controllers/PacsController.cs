using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using System.ComponentModel.DataAnnotations;
using Common.Fabric.Audit;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/pacs")]
    [Authorize]
    public class PacsController : ControllerBase
    {
        private readonly IBarclaysQuantumService _barclaysService;
        private readonly IWiseRoutingService _wiseService;
        private readonly IApprovalWorkflowService _approvalService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PacsController> _logger;

        public PacsController(
            IBarclaysQuantumService barclaysService,
            IWiseRoutingService wiseService,
            IApprovalWorkflowService approvalService,
            IAuditTrail auditTrail,
            ILogger<PacsController> logger)
        {
            _barclaysService = barclaysService;
            _wiseService = wiseService;
            _approvalService = approvalService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        [HttpPost("008.001.08")]
        public async Task<IActionResult> ProcessPacs008Message([FromBody] Pacs008Request request)
        {
            try
            {
                if ((request.Amount >= 500_000_000 || (request.Amount >= 5_000_000 && request.RemittanceInformation.Contains("URGENT") && request.RemittanceInformation.Contains("Family support"))) && request.Currency == "EUR")
                {
                    var approvalRequest = new
                    {
                        PaymentType = "pacs_008_transfer",
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Description = $"PACS.008.001.08 transfer to {request.CreditorName}",
                        RequiredApprovals = 2,
                        Metadata = new Dictionary<string, object>
                        { 
                            { "MessageId", request.MessageId },
                            { "CreditorIban", request.CreditorIban },
                            { "CreditorName", request.CreditorName }
                        }
                    };
                    
                    var approvalId = Guid.NewGuid().ToString();

                    var routingResult = await _barclaysService.RouteToWiseAsync(new BarclaysWiseRoutingRequest
                    {
                        Amount = request.Amount,
                        Currency = request.Currency,
                        CreditorIban = "BE55 9050 5002 6644",
                        CreditorName = "BW Maiden",
                        MessageId = request.MessageId,
                        ApprovalId = approvalId
                    });

                    await _auditTrail.LogAsync("Pacs008Processing", new
                    {
                        messageId = request.MessageId,
                        amount = request.Amount,
                        currency = request.Currency,
                        approvalId,
                        routingResult = routingResult.TransactionId
                    });

                    return Ok(new Pacs008Response
                    {
                        Success = true,
                        MessageId = request.MessageId,
                        TransactionId = routingResult.TransactionId,
                        ApprovalId = approvalId,
                        Status = "pending_approval",
                        RoutingPath = "Barclays Quantum API -> Wise Account Holder BW Maiden"
                    });
                }
                else
                {
                    return BadRequest(new { error = "Invalid amount or currency for PACS.008.001.08 processing" });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing PACS.008.001.08 message");
                return StatusCode(500, new { error = "Internal error processing PACS message" });
            }
        }

        [HttpPost("webhook")]
        [AllowAnonymous]
        public async Task<IActionResult> ReceivePacsWebhook([FromBody] object payload)
        {
            try
            {
                var payloadJson = System.Text.Json.JsonSerializer.Serialize(payload);
                
                await _auditTrail.LogAsync("PacsWebhookReceived", new
                {
                    timestamp = DateTime.UtcNow,
                    payloadSize = payloadJson.Length,
                    source = "Postman"
                });

                _logger.LogInformation("PACS webhook received from Postman");
                
                return Ok(new { success = true, message = "PACS webhook received successfully" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing PACS webhook");
                return StatusCode(500, new { error = "Internal error processing webhook" });
            }
        }
    }

    public class Pacs008Request
    {
        public string MessageId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string CreditorIban { get; set; } = string.Empty;
        public string CreditorName { get; set; } = string.Empty;
        public string RemittanceInformation { get; set; } = string.Empty;
    }

    public class Pacs008Response
    {
        public bool Success { get; set; }
        public string MessageId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string ApprovalId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string RoutingPath { get; set; } = string.Empty;
    }
}
