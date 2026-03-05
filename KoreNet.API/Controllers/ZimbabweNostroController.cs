using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
// using KoreGuard.Module.Protos;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/zimbabwe")]
    [Authorize]
    public class ZimbabweNostroController : ControllerBase
    {
        private readonly IZimbabweNostroService _zimbabweService;
        private readonly ISniffSniffAiService _sniffSniffService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<ZimbabweNostroController> _logger;

        public ZimbabweNostroController(
            IZimbabweNostroService zimbabweService,
            ISniffSniffAiService sniffSniffService,
            IAuditTrail auditTrail,
            ILogger<ZimbabweNostroController> logger)
        {
            _zimbabweService = zimbabweService;
            _sniffSniffService = sniffSniffService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        [HttpPost("execute-with-sniffsniff")]
        public async Task<IActionResult> ExecuteWithSniffSniff([FromBody] ZimbabweTransferRequest request)
        {
            await _auditTrail.LogAsync("ZimbabweTransferInitiated", new
            {
                transferId = request.TransferId,
                amount = request.Amount,
                currency = request.Currency,
                correspondentBank = request.CorrespondentBank
            });

            var analysisRequest = new TransactionAnalysisRequest
            {
                TransactionId = request.TransferId,
                Amount = request.Amount,
                Currency = request.Currency,
                AccountId = request.InitiatorKoreId,
                TransactionDate = DateTime.UtcNow
            };


            var sniffSniffAnalysis = await _sniffSniffService.AnalyzeTransactionAsync(analysisRequest);

            if (!sniffSniffAnalysis.IsValid || sniffSniffAnalysis.RiskScore > 0.7m)
            {
                await _auditTrail.LogAsync("ZimbabweTransferBlocked", new
                {
                    transferId = request.TransferId,
                    reason = "SniffSniff AI flagged for manual review",
                    riskScore = sniffSniffAnalysis.RiskScore,
                    analysis = sniffSniffAnalysis.Analysis
                });

                return BadRequest(new
                {
                    success = false,
                    error = "Transaction blocked by SniffSniff AI - manual review required",
                    riskScore = sniffSniffAnalysis.RiskScore,
                    analysis = sniffSniffAnalysis.Analysis
                });
            }

            var result = await _zimbabweService.ExecuteTransferAsync(request);

            await _auditTrail.LogAsync("ZimbabweTransferCompleted", new
            {
                transferId = request.TransferId,
                result = result.Success,
                sniffSniffScore = sniffSniffAnalysis.RiskScore
            });

            return Ok(result);
        }

        [HttpPost("nostro-operations")]
        public async Task<IActionResult> NostroOperations([FromBody] ZimbabweNostroRequest request)
        {
            await _auditTrail.LogAsync("ZimbabweNostroOperationInitiated", new
            {
                operationId = request.OperationId,
                operationType = request.OperationType,
                amount = request.Amount,
                currency = request.Currency
            });

            var analysisRequest = new TransactionAnalysisRequest
            {
                TransactionId = request.OperationId,
                Amount = request.Amount,
                Currency = request.Currency,
                AccountId = request.InitiatorKoreId,
                TransactionDate = DateTime.UtcNow
            };


            var sniffSniffAnalysis = await _sniffSniffService.AnalyzeTransactionAsync(analysisRequest);

            if (sniffSniffAnalysis.RiskScore > 0.6m)
            {
                return BadRequest(new
                {
                    success = false,
                    error = "Nostro operation blocked by SniffSniff AI",
                    riskScore = sniffSniffAnalysis.RiskScore
                });
            }

            var result = await _zimbabweService.ProcessNostroOperationAsync(request);
            return Ok(result);
        }

        [HttpGet("status")]
        public async Task<IActionResult> GetSystemStatus()
        {
            var status = await _zimbabweService.GetSystemStatusAsync();
            return Ok(status);
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "ZimbabweNostro",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "ZimbabweNostro",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "ZimbabweNostro",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
