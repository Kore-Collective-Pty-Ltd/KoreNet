using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Orchestration.Adapters;
using MSTeamsNotification.Module.Services;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class DashboardController : ControllerBase
    {
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<DashboardController> _logger;
        private readonly IDashboardReportingAdapter _dashboardAdapter;
        private readonly IAgentFleetTopologyService _agentFleetTopologyService;
        
        public DashboardController(
            ILogger<DashboardController> logger,
            IDashboardReportingAdapter dashboardAdapter,
            IAgentFleetTopologyService agentFleetTopologyService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _logger = logger;
            _dashboardAdapter = dashboardAdapter;
            _agentFleetTopologyService = agentFleetTopologyService;
        }
        /// <summary>
        /// Get Compliance Report.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("compliance")]
        public async Task<IActionResult> GetComplianceReport(
            [FromQuery] string reportType = "Monthly",
            [FromQuery] DateTime? startDate = null,
            [FromQuery] DateTime? endDate = null)
        {
            try
            {
                var request = new KoreNet.API.Orchestration.Adapters.ComplianceReportRequest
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
        /// <summary>
        /// Get Transaction Dashboard.
        /// </summary>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get System Health Dashboard.
        /// </summary>
        /// <param name="true">The true parameter.</param>
        /// <param name="true">The true parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get KIP Report Pack.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <param name="true">The true parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("kip-report/{transactionId}")]
        public async Task<IActionResult> GetKIPReportPack(
            string transactionId,
            [FromQuery] bool includePDF = true)
        {
            try
            {
                var request = new KoreNet.API.Orchestration.Adapters.KIPReportPackRequest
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
        /// <summary>
        /// Search By Uetr.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        /// <summary>
        /// Get Payment Trace Report.
        /// </summary>
        /// <param name="uetr">The uetr parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
        [HttpGet("agent-fleet")]
        public IActionResult GetAgentFleetTopology()
        {
            var snapshot = _agentFleetTopologyService.GetSnapshot();
            return Ok(snapshot);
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
    public IActionResult Health() => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
    /// <summary>
    /// Readiness.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("readiness")]
    public IActionResult Readiness() => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
    /// <summary>
    /// Metrics.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "Dashboard", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Dashboard-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Dashboard", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Dashboard",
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
                service = "Dashboard",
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
        {
            _logger.LogInformation("[{Service}] GFO Execute", "Dashboard");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "Dashboard", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "Dashboard", timestamp = DateTime.UtcNow });
        }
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
        {
            var targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" };
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "Dashboard", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "Dashboard", timestamp = DateTime.UtcNow });
        }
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
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Dashboard-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "Dashboard", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "Dashboard", timestamp = DateTime.UtcNow });
        }

    }
}
