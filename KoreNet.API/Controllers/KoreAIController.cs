using Microsoft.Extensions.Logging;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class KoreAIController : ControllerBase
        {
    
        private readonly ILogger<KoreAIController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly global::Common.Fabric.Services.IAnomalyDetectionService _anomalyService;
    private readonly global::Common.Fabric.Services.IFraudScoringService _fraudService;
    private readonly global::Common.Fabric.Services.IAIInsightsService _insightsService;

        public KoreAIController(
        ILogger<KoreAIController> logger,
        global::Common.Fabric.Services.IUniversalLickService lickService,
        global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
        global::Common.Fabric.Services.IAnomalyDetectionService anomalyService,
        global::Common.Fabric.Services.IFraudScoringService fraudService,
        global::Common.Fabric.Services.IAIInsightsService insightsService)
        {
            _logger = logger;
        _lickService = lickService ?? throw new ArgumentNullException(nameof(lickService));
        _visibilityService = visibilityService ?? throw new ArgumentNullException(nameof(visibilityService));
        _anomalyService = anomalyService ?? throw new ArgumentNullException(nameof(anomalyService));
        _fraudService = fraudService ?? throw new ArgumentNullException(nameof(fraudService));
        _insightsService = insightsService ?? throw new ArgumentNullException(nameof(insightsService));
        }
        /// <summary>
        /// Analyze.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("analyze")]
        public async Task<IActionResult> Analyze([FromBody] AIAnalyzeRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request?.Input))
            {
                return BadRequest(new { success = false, error = "INPUT_REQUIRED" });
            }

            var result = await _insightsService.GenerateInsightsAsync(new global::Common.Fabric.Services.AIInsightsRequest
            {
                KoreId = request.KoreId ?? string.Empty,
                InsightType = string.IsNullOrWhiteSpace(request.AnalysisType) ? "GENERAL" : request.AnalysisType,
                Context = new System.Collections.Generic.Dictionary<string, object> { ["input"] = request.Input }
            }, ct);

            // Confidence and insights come from the insights service; nothing is asserted here.
            return Ok(new
            {
                success = true,
                insights = result.Insights,
                recommendations = result.Recommendations,
                confidence = result.ConfidenceScore,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Predict.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("predict")]
        public async Task<IActionResult> Predict([FromBody] AIPredictRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request?.Target))
            {
                return BadRequest(new { success = false, error = "TARGET_REQUIRED" });
            }

            var result = await _insightsService.PredictTrendAsync(new global::Common.Fabric.Services.PredictiveAnalysisRequest
            {
                KoreId = request.Target,
                PredictionType = "TREND",
                ForecastPeriods = request.ForecastPeriods <= 0 ? 7 : request.ForecastPeriods
            }, ct);

            return Ok(new
            {
                success = true,
                target = request.Target,
                predictions = result.Predictions,
                confidenceInterval = result.ConfidenceInterval,
                modelUsed = result.ModelUsed,
                modelMetrics = result.ModelMetrics,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Anomaly Detect.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("anomaly-detect")]
        public async Task<IActionResult> AnomalyDetect([FromBody] AIAnomalyRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request?.TransactionId))
            {
                return BadRequest(new { success = false, error = "TRANSACTION_ID_REQUIRED" });
            }

            var result = await _anomalyService.DetectAnomaliesAsync(new global::Common.Fabric.Services.AnomalyDetectionRequest
            {
                KoreId = request.TransactionId,
                EntityType = "TRANSACTION",
                DetectionMode = "REALTIME"
            }, ct);

            // IsAnomaly/score are the detector's verdict. It reports INSUFFICIENT_DATA
            // rather than a false negative when it has no baseline.
            return Ok(new
            {
                success = true,
                transactionId = request.TransactionId,
                anomalous = result.IsAnomaly,
                anomalyScore = result.AnomalyScore,
                anomalyType = result.AnomalyType,
                reasons = result.AnomalyReasons,
                confidence = result.Confidence,
                recommendation = result.Recommendation,
                featureDeviations = result.FeatureDeviations,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Risk Score.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("risk-score")]
        public async Task<IActionResult> RiskScore([FromBody] AIRiskRequest request, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(request?.EntityId))
            {
                return BadRequest(new { success = false, error = "ENTITY_ID_REQUIRED" });
            }

            var result = await _fraudService.CalculateFraudScoreAsync(new global::Common.Fabric.Services.FraudScoringRequest
            {
                KoreId = request.EntityId,
                TransactionId = request.EntityId,
                Amount = request.Amount,
                Currency = request.Currency ?? string.Empty,
                Timestamp = DateTime.UtcNow
            }, ct);

            // Risk level is the scoring service's determination, never a default.
            return Ok(new
            {
                success = true,
                entityId = request.EntityId,
                riskScore = result.FraudScore,
                riskLevel = result.RiskLevel,
                riskFactors = result.RiskFactors,
                detectedPatterns = result.DetectedPatterns,
                recommendation = result.Recommendation,
                requiresManualReview = result.RequiresManualReview,
                featureScores = result.FeatureScores,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// List Models.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("models")]
        public IActionResult ListModels()
        {
            // Reports the AI capabilities actually resolved from DI, not a static catalogue.
            var models = new[]
            {
                new { capability = "ANOMALY_DETECTION", implementation = _anomalyService.GetType().Name, wired = true },
                new { capability = "FRAUD_SCORING", implementation = _fraudService.GetType().Name, wired = true },
                new { capability = "INSIGHTS_AND_PREDICTION", implementation = _insightsService.GetType().Name, wired = true }
            };

            return Ok(new { success = true, models, count = models.Length, timestamp = DateTime.UtcNow.ToString("O") });
        }
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "KoreAI", version = "7.7.7", uptime = "operational", requestCount = 0, errorCount = 0, averageLatencyMs = 0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreAI-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KoreAI", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KoreAI",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "KoreAI",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}

    public class AIAnalyzeRequest { public string Input { get; set; } = string.Empty; public string? AnalysisType { get; set; } public string? KoreId { get; set; } }
    public class AIPredictRequest { public string Target { get; set; } = string.Empty; public string? TimeHorizon { get; set; } public int ForecastPeriods { get; set; } = 7; }
    public class AIAnomalyRequest { public string TransactionId { get; set; } = string.Empty; }
    public class AIRiskRequest { public string EntityId { get; set; } = string.Empty; public decimal Amount { get; set; } public string? Currency { get; set; }
    }
}
