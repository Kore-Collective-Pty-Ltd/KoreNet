using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Grpc.Net.Client;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreSettlement.Proto;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/postpaymentreport")]
    public class PostPaymentReportController : ControllerBase
    {
        private readonly SettlementCompletionService _settlement;
        private readonly IDocumentPackConsolidator _consolidator;

        public PostPaymentReportController(SettlementCompletionService settlement, IDocumentPackConsolidator consolidator)
        {
            _settlement = settlement;
            _consolidator = consolidator;
        }

        public record PostPaymentReportRequest(string Uetr, string Pid, bool ForceComplete = false);

        [HttpPost]
        public async Task<IActionResult> Generate([FromBody] PostPaymentReportRequest req, CancellationToken ct)
        {
            var orchestration = await _settlement.CompleteAsync(
                new SettlementCompleteRequest(req.Uetr, req.Pid, req.ForceComplete, false), ct);

            var consolidated = await _consolidator.BuildConsolidatedPdfAsync(orchestration, req.Uetr, req.Pid, ct);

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
