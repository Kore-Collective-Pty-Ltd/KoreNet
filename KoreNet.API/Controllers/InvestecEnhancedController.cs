using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Common.Fabric.Audit;
using KoreGuard.Module.Protos;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/investec")]
    [Authorize]
    public class InvestecEnhancedController : ControllerBase
    {
        private readonly IInvestecNostroService _investecService;
        private readonly ISniffSniffAiService _sniffSniffService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<InvestecEnhancedController> _logger;

        public InvestecEnhancedController(
            IInvestecNostroService investecService,
            ISniffSniffAiService sniffSniffService,
            IAuditTrail auditTrail,
            ILogger<InvestecEnhancedController> logger)
        {
            _investecService = investecService;
            _sniffSniffService = sniffSniffService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        [HttpPost("execute-with-sniffsniff")]
        public async Task<IActionResult> ExecuteWithSniffSniff([FromBody] InvestecTransferRequest request)
        {
            await _auditTrail.LogAsync("InvestecSniffSniffTransferInitiated", new
            {
                transferId = request.TransferId,
                amount = request.Amount,
                priority = request.Priority,
                settlementMode = request.SettlementMode
            });

            var analysisRequest = new TransactionAnalysisRequest
            {
                TransactionKoreId = request.TransferId,
                Amount = request.Amount,
                Currency = "ZAR",
                UserKoreId = request.InitiatorKoreId,
                CountryCode = "ZA",
                Timestamp = DateTime.UtcNow.ToString("O")
            };

            analysisRequest.TransactionPatterns.Add("INVESTEC_NOSTRO");
            analysisRequest.TransactionPatterns.Add(request.Priority);
            analysisRequest.TransactionPatterns.Add(request.SettlementMode);

            var sniffSniffAnalysis = await _sniffSniffService.AnalyzeTransactionAsync(analysisRequest);

            if (sniffSniffAnalysis.RequiresManualReview)
            {
                await _auditTrail.LogAsync("InvestecTransferBlocked", new
                {
                    transferId = request.TransferId,
                    reason = "SniffSniff AI flagged for manual review",
                    fraudScore = sniffSniffAnalysis.FraudScore,
                    riskLevel = sniffSniffAnalysis.RiskLevel
                });

                return BadRequest(new
                {
                    success = false,
                    error = "Transaction blocked by SniffSniff AI - manual review required",
                    fraudScore = sniffSniffAnalysis.FraudScore,
                    riskLevel = sniffSniffAnalysis.RiskLevel,
                    detectedPatterns = sniffSniffAnalysis.DetectedPatterns
                });
            }

            var result = await _investecService.ExecuteTransferAsync(request);

            await _auditTrail.LogAsync("InvestecSniffSniffTransferCompleted", new
            {
                transferId = request.TransferId,
                result = result.Success,
                sniffSniffScore = sniffSniffAnalysis.FraudScore,
                executionReference = result.ExecutionReference
            });

            return Ok(result);
        }
    }

    public class InvestecTransferRequest
    {
        public string TransferId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Priority { get; set; } = string.Empty;
        public string SettlementMode { get; set; } = string.Empty;
        public string InitiatorKoreId { get; set; } = string.Empty;
    }

    public class InvestecTransferResult
    {
        public bool Success { get; set; }
        public string? Error { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string Priority { get; set; } = string.Empty;
        public string SettlementMode { get; set; } = string.Empty;
        public string ExecutionReference { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
    }
}
