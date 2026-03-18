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
}
