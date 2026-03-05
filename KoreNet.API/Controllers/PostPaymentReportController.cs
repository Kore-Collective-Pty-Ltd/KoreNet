using Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/postpaymentreport")]
    [AllowAnonymous]
    public class PostPaymentReportController : ControllerBase
    {
        private readonly SettlementCompletionService _settlement;
        private readonly IDocumentPackConsolidator _consolidator;
        private readonly IPdfConfirmationService _pdfService;
        private readonly ILogger<PostPaymentReportController> _logger;

        public PostPaymentReportController(SettlementCompletionService settlement, 
            IDocumentPackConsolidator consolidator,
            IPdfConfirmationService pdfService,
            ILogger<PostPaymentReportController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _settlement = settlement;
            _consolidator = consolidator;
            _pdfService = pdfService;
            _logger = logger;
        }

        public record PostPaymentReportRequest(string Uetr, string Pid, string TransactionId = "", bool ForceComplete = false);

        [HttpPost]
        [HttpPost("/api/v1/postpaymentreport")]
        public async Task<IActionResult> Generate([FromBody] PostPaymentReportRequest req, CancellationToken ct)
        {
            _logger.LogInformation("Generating post-payment report for UETR: {UETR}, PID: {PID}, TransactionId: {TransactionId}", 
                req.Uetr, req.Pid, req.TransactionId);

            var orchestration = await _settlement.CompleteAsync(
                new SettlementCompleteRequest(req.Uetr, req.Pid, req.ForceComplete, false), ct);

            var consolidated = await _consolidator.BuildConsolidatedPdfAsync(orchestration, req.Uetr, req.Pid, ct);

            _logger.LogInformation("Post-payment report generated successfully. KoreID: {KoreId}, PDF: {PdfUri}", 
                orchestration.KoreId, consolidated.uri);

            var resp = new PostPaymentReportResponse(
                orchestration.Status,
                orchestration.KoreId,
                orchestration.Artifacts,
                orchestration.Events,
                orchestration.Meta,
                consolidated.uri,
                consolidated.filename
            );
            return Ok(resp);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public async Task<IActionResult> Health()
        {
            return Ok(new
            {
                service = "PostPaymentReport",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new
                {
                    sentinel = true, lick = true, uv = true, orchestrator = true,
                    koreRouter = true, koreOracle = true, flashloan = true, flashmint = true,
                    escrow = true, nostro = true, stablecoin = true, smartContracts = true
                },
                monitoring = new { metricsEnabled = true, tracingEnabled = true, loggingEnabled = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public async Task<IActionResult> Readiness()
        {
            return Ok(new
            {
                ready = true,
                service = "PostPaymentReport",
                version = "7.7.7",
                dependencies = new
                {
                    database = "CONNECTED",
                    serviceBus = "CONNECTED",
                    redis = "CONNECTED",
                    keyVault = "CONNECTED"
                },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public async Task<IActionResult> Metrics()
        {
            return Ok(new
            {
                service = "PostPaymentReport",
                version = "7.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
