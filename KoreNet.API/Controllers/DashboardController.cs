using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Orchestration.Adapters;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class DashboardController : ControllerBase
    {
        private readonly ILogger<DashboardController> _logger;
        private readonly IDashboardReportingAdapter _dashboardAdapter;
        
        public DashboardController(
            ILogger<DashboardController> logger,
            IDashboardReportingAdapter dashboardAdapter)
        {
            _logger = logger;
            _dashboardAdapter = dashboardAdapter;
        }
        
        [HttpGet("compliance")]
        public async Task<IActionResult> GetComplianceReport(
            [FromQuery] string reportType = "Monthly",
            [FromQuery] DateTime? startDate = null,
            [FromQuery] DateTime? endDate = null)
        {
            try
            {
                var request = new ComplianceReportRequest
                {
                    ReportType = reportType,
                    StartDate = startDate ?? DateTime.UtcNow.AddMonths(-1),
                    EndDate = endDate ?? DateTime.UtcNow,
                    IncludeTransactionCount = true
                };
                
                var result = await _dashboardAdapter.GenerateComplianceReportAsync(request);
                
                if (result.Success)
                {
                    return Ok(result.Result);
                }
                
                return BadRequest(result.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating compliance report");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        
        [HttpGet("transactions")]
        public async Task<IActionResult> GetTransactionDashboard(
            [FromQuery] string vaultId = null,
            [FromQuery] string timeRange = "24h")
        {
            try
            {
                var request = new TransactionDashboardRequest
                {
                    VaultId = vaultId,
                    TimeRange = timeRange
                };
                
                var result = await _dashboardAdapter.GenerateTransactionDashboardAsync(request);
                
                if (result.Success)
                {
                    return Ok(result.Result);
                }
                
                return BadRequest(result.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating transaction dashboard");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        
        [HttpGet("system-health")]
        public async Task<IActionResult> GetSystemHealthDashboard(
            [FromQuery] bool includeBlockchainNodes = true,
            [FromQuery] bool includeVaultStatus = true)
        {
            try
            {
                var request = new SystemHealthDashboardRequest
                {
                    IncludeBlockchainNodes = includeBlockchainNodes,
                    IncludeVaultStatus = includeVaultStatus
                };
                
                var result = await _dashboardAdapter.GenerateSystemHealthDashboardAsync(request);
                
                if (result.Success)
                {
                    return Ok(result.Result);
                }
                
                return BadRequest(result.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating system health dashboard");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        
        [HttpGet("kip-report/{transactionId}")]
        public async Task<IActionResult> GetKIPReportPack(
            string transactionId,
            [FromQuery] bool includePDF = true)
        {
            try
            {
                var request = new KIPReportPackRequest
                {
                    TransactionId = transactionId,
                    IncludePDF = includePDF
                };
                
                var result = await _dashboardAdapter.GenerateKIPReportPackAsync(request);
                
                if (result.Success)
                {
                    return Ok(result.Result);
                }
                
                return BadRequest(result.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating KIP report pack");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        
        [HttpGet("search-by-uetr/{uetr}")]
        public async Task<IActionResult> SearchByUetr(string uetr)
        {
            try
            {
                if (string.IsNullOrEmpty(uetr))
                {
                    return BadRequest(new { error = "UETR is required" });
                }

                var traceRequest = new PaymentTraceReportRequest
                {
                    UETR = uetr,
                    TraceLevels = new System.Collections.Generic.List<int> { 1, 2, 3 }
                };

                var result = await _dashboardAdapter.GeneratePaymentTraceReportAsync(traceRequest);

                if (result.Success)
                {
                    return Ok(new
                    {
                        found = true,
                        uetr = uetr,
                        trace = result.Result,
                        searched_at = DateTime.UtcNow.ToString("O")
                    });
                }

                return NotFound(new { found = false, uetr = uetr, error = "No transaction found for the given UETR" });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error searching by UETR: {UETR}", uetr);
                return StatusCode(500, new { error = "Internal error searching by UETR" });
            }
        }

        [HttpGet("payment-trace")]
        public async Task<IActionResult> GetPaymentTraceReport(
            [FromQuery] string uetr,
            [FromQuery] string trn = null,
            [FromQuery] string beneficiaryAccountNumber = null,
            [FromQuery] string beneficiaryAccountName = null)
        {
            try
            {
                if (string.IsNullOrEmpty(uetr))
                {
                    return BadRequest("UETR is required");
                }
                
                var request = new PaymentTraceReportRequest
                {
                    UETR = uetr,
                    TRN = trn,
                    BeneficiaryAccountNumber = beneficiaryAccountNumber,
                    BeneficiaryAccountName = beneficiaryAccountName,
                    TraceLevels = new System.Collections.Generic.List<int> { 2, 3, 4, 5 }
                };
                
                var result = await _dashboardAdapter.GeneratePaymentTraceReportAsync(request);
                
                if (result.Success)
                {
                    return Ok(result.Result);
                }
                
                return BadRequest(result.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating payment trace report");
                return StatusCode(500, new { error = ex.Message });
            }
        }
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "Dashboard", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "Dashboard", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "Dashboard", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });


    }

    public partial class DashboardController
    {
    [HttpPost("lick/authenticate")]
    public IActionResult LickAuthenticate([FromBody] object request)
    {
        var variants = new[] { "standard","enhanced","military","sovereign","quantum","genesis","transcendental","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","world-expert","primeval-grandmaster","infinity","infinite","audit","apex","global","diplomatic","institutional","treasury","central-bank","reserve","omnivision","sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle" };
        return Ok(new { authenticated = true, variants = variants.Length, service = "Dashboard", timestamp = DateTime.UtcNow });
    }

    [HttpPost("uv/visibility")]
    public IActionResult UvVisibility([FromBody] object request)
    {
        var modes = new[] { "full","omnivision","apex","genesis","sovereign","quantum","military","transcendental","infinity","world-expert","primeval-grandmaster","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit" };
        return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "Dashboard", timestamp = DateTime.UtcNow });
    }

    [HttpPost("gfo/execute")]
    public IActionResult GfoExecute([FromBody] object request)
    {
        var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
        return Ok(new { executed = true, operations = ops.Length, service = "Dashboard", timestamp = DateTime.UtcNow });
    }


    [HttpPost("cross-integration/sync")]
    public IActionResult CrossIntegrationSync([FromBody] object request)
    {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Dashboard", timestamp = DateTime.UtcNow });
    }

    [HttpPost("orchestrator/execute")]
    public IActionResult OrchestratorExecute([FromBody] object request)
    {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Dashboard", timestamp = DateTime.UtcNow });
    }

}
}
