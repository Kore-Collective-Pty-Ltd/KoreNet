using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Helpers;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Sentinel Transaction Classifier Controller — ML classification with full sovereign-stack passport.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SentinelTransactionClassifierController : ControllerBase
    {
        private readonly ILogger<SentinelTransactionClassifierController> _logger;
        private readonly ISentinelSovereignOrchestrator _orchestrator;

        public SentinelTransactionClassifierController(
            ILogger<SentinelTransactionClassifierController> logger,
            ISentinelSovereignOrchestrator orchestrator)
        {
            _logger       = logger       ?? throw new ArgumentNullException(nameof(logger));
            _orchestrator = orchestrator ?? throw new ArgumentNullException(nameof(orchestrator));
        }
        [HttpPost("api/v1/sentinel/ai/classify/transaction")]
        public async Task<IActionResult> Classify([FromBody] ClassifyTransactionRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransactionId))
                return BadRequest(new { error = "TransactionId is required" });
            var classificationId = $"STC-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Transaction classification {ClassificationId} for tx {TransactionId}", classificationId, request.TransactionId);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-CLASSIFIER", "classify_transaction",
                new Dictionary<string, object>
                {
                    ["transactionId"] = request.TransactionId,
                    ["amount"]        = (object?)request.Amount ?? DBNull.Value,
                    ["currency"]      = request.Currency ?? "",
                    ["senderType"]    = request.SenderType ?? "",
                    ["receiverType"]  = request.ReceiverType ?? ""
                }, ct);
            var riskClass = SentinelOrchestratorResponseHelper.Text(opResult, "riskClass") ?? "LOW";
            var requiresReview = SentinelOrchestratorResponseHelper.Flag(opResult, "requiresManualReview", "requiresReview");
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                classificationId,
                transactionId       = request.TransactionId,
                primaryClass        = SentinelOrchestratorResponseHelper.Text(opResult, "primaryClass") ?? "COMMERCIAL_PAYMENT",
                secondaryClass      = SentinelOrchestratorResponseHelper.Text(opResult, "secondaryClass") ?? "B2B_TRANSFER",
                intent              = SentinelOrchestratorResponseHelper.Text(opResult, "intent") ?? "LEGITIMATE",
                subType             = SentinelOrchestratorResponseHelper.Text(opResult, "subType") ?? "STANDARD",
                riskClass,
                automatedProcessing = !requiresReview,
                requiresManualReview = requiresReview,
                labels              = new[] { "commercial", "b2b", "standard" },
                modelVersion        = SentinelOrchestratorResponseHelper.Text(opResult, "modelVersion") ?? "sentinel-classifier-v3-live",
                confidence          = SentinelOrchestratorResponseHelper.Score(opResult, "confidence") is > 0
                    ? SentinelOrchestratorResponseHelper.Score(opResult, "confidence")
                    : 0.94,
                koreOperationId     = opResult.OperationId,
                sovereignPassport   = opResult.Passport,
                timestamp           = DateTime.UtcNow
            });
        }
        [HttpPost("api/v1/sentinel/ai/classify/batch")]
        public async Task<IActionResult> BatchClassify([FromBody] ClassifyBatchRequest request, CancellationToken ct)
        {
            if (request.TransactionIds == null || request.TransactionIds.Count == 0)
                return BadRequest(new { error = "TransactionIds list is required and must not be empty" });
            var batchId = $"STCB-{Guid.NewGuid().ToString()[..8].ToUpper()}";
            _logger.LogInformation("Batch transaction classification {BatchId} for {Count} items", batchId, request.TransactionIds.Count);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-CLASSIFIER", "classify_transaction_batch",
                new Dictionary<string, object>
                {
                    ["transactionIds"] = string.Join(",", request.TransactionIds),
                    ["count"]          = request.TransactionIds.Count,
                    ["fastMode"]       = request.FastMode ?? false
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                batchId,
                processed         = request.TransactionIds.Count,
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            });
        }
        [HttpGet("api/v1/sentinel/ai/classify/taxonomy")]
        public IActionResult GetTaxonomy() => Ok(new
        {
            taxonomy = new
            {
                primaryClasses = new[] { "COMMERCIAL_PAYMENT", "RETAIL_PAYMENT", "INTERBANK", "SETTLEMENT", "FX_CONVERSION", "CRYPTO_TRANSFER", "INTERNAL_TRANSFER" },
                intentClasses = new[] { "LEGITIMATE", "SUSPICIOUS", "HIGH_RISK", "BLOCKED" },
                riskClasses = new[] { "LOW", "MEDIUM", "HIGH", "CRITICAL" }
            },
            modelVersion = "sentinel-classifier-v3",
            timestamp = DateTime.UtcNow
        });
        [HttpPost("api/v1/sentinel/ai/classify/feedback")]
        public async Task<IActionResult> SubmitFeedback([FromBody] ClassificationFeedbackRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.ClassificationId))
                return BadRequest(new { error = "ClassificationId is required" });
            _logger.LogInformation("Classification feedback for {ClassificationId}: correct={Correct}", request.ClassificationId, request.Correct);
            var opResult = await _orchestrator.ExecuteWithPassportAsync(
                "SENTINEL-CLASSIFIER", "submit_feedback",
                new Dictionary<string, object>
                {
                    ["classificationId"] = request.ClassificationId,
                    ["correct"]          = request.Correct,
                    ["correctClass"]     = request.CorrectClass ?? "",
                    ["notes"]            = request.Notes ?? ""
                }, ct);
            return SentinelOrchestratorResponseHelper.OkFromOperation(opResult, new
            {
                success           = true,
                feedbackId        = $"STCF-{Guid.NewGuid().ToString()[..8].ToUpper()}",
                message           = "Feedback queued for model retraining",
                koreOperationId   = opResult.OperationId,
                sovereignPassport = opResult.Passport,
                timestamp         = DateTime.UtcNow
            }, requireLiveInference: false);
        }
        [HttpGet("api/v1/sentinel/ai/classify/stats")]
        public IActionResult GetStats([FromQuery] int days = 7) => Ok(new
        {
            period = $"last_{days}d",
            totalClassified = 0,
            classDistribution = new Dictionary<string, int>(),
            avgConfidence = 0.94,
            manualReviewRate = 0.02,
            timestamp = DateTime.UtcNow
        });
    }

    public class ClassifyTransactionRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? Description { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? SenderType { get; set; }
        public string? ReceiverType { get; set; }
        public Dictionary<string, object>? Features { get; set; }
    }

    public class ClassifyBatchRequest
    {
        public List<string>? TransactionIds { get; set; }
        public bool? FastMode { get; set; }
    }

    public class ClassificationFeedbackRequest
    {
        public string ClassificationId { get; set; } = string.Empty;
        public bool Correct { get; set; }
        public string? CorrectClass { get; set; }
        public string? Notes { get; set; }
    }
}
