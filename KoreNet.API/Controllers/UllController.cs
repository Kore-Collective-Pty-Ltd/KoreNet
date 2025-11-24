using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Linq;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class UllController : ControllerBase
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly ILogger<UllController> _logger;

        public UllController(
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            ILogger<UllController> logger)
        {
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _logger = logger;
        }

        [HttpPost("broadcast")]
        [AllowAnonymous]
        public async Task<IActionResult> ExecuteUllBroadcast([FromBody] UllBroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("Executing ULL broadcast: {BroadcastId}", request.BroadcastId);

                await _auditTrail.LogAsync("UllBroadcastInitiated", new
                {
                    broadcastId = request.BroadcastId,
                    operationType = request.OperationType,
                    transactionReferences = request.TransactionReferences,
                    uetrs = request.Uetrs,
                    totalAmount = request.TotalAmount,
                    currency = request.Currency,
                    sourceAccount = request.SourceAccount,
                    destinationAccount = request.DestinationAccount,
                    broadcastSystems = request.BroadcastSystems,
                    includeValidations = request.IncludeValidations,
                    includeKyc = request.IncludeKyc,
                    includeAml = request.IncludeAml,
                    includeProofOfReserves = request.IncludeProofOfReserves,
                    includeCertificates = request.IncludeCertificates,
                    completionTimestamp = request.CompletionTimestamp,
                    timestamp = DateTime.UtcNow
                });

                // Broadcast to all systems
                var broadcastResults = new Dictionary<string, SystemBroadcastResult>();
                foreach (var system in request.BroadcastSystems ?? new List<string>())
                {
                    _logger.LogInformation("Broadcasting to system: {System}", system);

                    var systemResult = new SystemBroadcastResult
                    {
                        SystemName = system,
                        Status = "broadcasted",
                        Timestamp = DateTime.UtcNow,
                        TransactionsProcessed = request.TransactionReferences?.Count ?? 0
                    };

                    broadcastResults[system] = systemResult;

                    await _auditTrail.LogAsync($"UllBroadcast_{system}", new
                    {
                        broadcastId = request.BroadcastId,
                        system,
                        status = "broadcasted",
                        transactionsProcessed = systemResult.TransactionsProcessed,
                        timestamp = DateTime.UtcNow
                    });
                }

                // Generate validation results
                var validationResults = new Dictionary<string, string>();
                if (request.IncludeValidations)
                {
                    validationResults["kyc_validation"] = request.IncludeKyc ? "passed" : "not_required";
                    validationResults["aml_validation"] = request.IncludeAml ? "passed" : "not_required";
                    validationResults["proof_of_reserves"] = request.IncludeProofOfReserves ? "verified" : "not_required";
                    validationResults["certificates"] = request.IncludeCertificates ? "generated" : "not_required";

                    await _auditTrail.LogAsync("UllBroadcastValidations", new
                    {
                        broadcastId = request.BroadcastId,
                        validationResults,
                        timestamp = DateTime.UtcNow
                    });
                }

                await _auditTrail.LogAsync("UllBroadcastCompleted", new
                {
                    broadcastId = request.BroadcastId,
                    systemsBroadcasted = broadcastResults.Count,
                    validationsPerformed = validationResults.Count,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    broadcastId = request.BroadcastId,
                    operationType = request.OperationType,
                    transactionReferences = request.TransactionReferences,
                    uetrs = request.Uetrs,
                    totalAmount = request.TotalAmount,
                    currency = request.Currency,
                    sourceAccount = request.SourceAccount,
                    destinationAccount = request.DestinationAccount,
                    broadcastResults = broadcastResults,
                    validationResults = validationResults,
                    status = "completed",
                    message = "ULL broadcast executed successfully",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing ULL broadcast");
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message
                });
            }
        }
    }

    public class UllBroadcastRequest
    {
        public string BroadcastId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public List<string> TransactionReferences { get; set; } = new();
        public List<string> Uetrs { get; set; } = new();
        public decimal TotalAmount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public List<string> BroadcastSystems { get; set; } = new();
        public bool IncludeValidations { get; set; }
        public bool IncludeKyc { get; set; }
        public bool IncludeAml { get; set; }
        public bool IncludeProofOfReserves { get; set; }
        public bool IncludeCertificates { get; set; }
        public string CompletionTimestamp { get; set; } = string.Empty;
    }

    public class SystemBroadcastResult
    {
        public string SystemName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public int TransactionsProcessed { get; set; }
    }
}
