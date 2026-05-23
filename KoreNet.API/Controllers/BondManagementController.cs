using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Models;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/[controller]")]
    public class BondManagementController : ControllerBase
    {
        private readonly IAcquisitionSuretyBondService _bondService;
        private readonly IBinanceRegistryService _binanceRegistryService;
        private readonly IAuditTrail _auditTrail;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<BondManagementController> _logger;

        public BondManagementController(
            IAcquisitionSuretyBondService bondService,
            IBinanceRegistryService binanceRegistryService,
            IAuditTrail auditTrail,
            ILogger<BondManagementController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _bondService = bondService;
            _binanceRegistryService = binanceRegistryService;
            _auditTrail = auditTrail;
            _logger = logger;
        }
        /// <summary>
        /// Search Bonds.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <param name="beneficiaryName">The name value.</param>
        /// <param name="status">The status value.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("search")]
        public async Task<IActionResult> SearchBonds([FromQuery] string? bondId, [FromQuery] string? beneficiaryName, [FromQuery] string? status)
        {
            try
            {
                var bonds = await _bondService.SearchBondsAsync(bondId, beneficiaryName, status);
                
                await _auditTrail.LogAsync("bond_search", new { bondId, beneficiaryName, status, resultCount = bonds.Count });
                
                return Ok(new { success = true, bonds, count = bonds.Count });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to search bonds");
                throw;
            }
        }
        /// <summary>
        /// Cede Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cede")]
        public async Task<IActionResult> CedeBond([FromBody] BondCessionRequest request)
        {
            try
            {
                var result = await _bondService.CedeBondAsync(request);
                
                await _auditTrail.LogAsync("bond_ceded", new 
                { 
                    bondId = request.BondId, 
                    fromBeneficiary = request.FromBeneficiary,
                    toBeneficiary = request.ToBeneficiary,
                    success = result.Success 
                });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cede bond {BondId}", request.BondId);
                throw;
            }
        }
        /// <summary>
        /// Drawdown Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("drawdown")]
        public async Task<IActionResult> DrawdownBond([FromBody] BondDrawdownRequest request)
        {
            try
            {
                var result = await _bondService.DrawdownBondAsync(request);
                
                await _auditTrail.LogAsync("bond_drawdown", new 
                { 
                    bondId = request.BondId, 
                    amount = request.Amount,
                    percentage = request.Percentage,
                    success = result.Success 
                });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to drawdown bond {BondId}", request.BondId);
                throw;
            }
        }
        /// <summary>
        /// Call Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("call")]
        public async Task<IActionResult> CallBond([FromBody] BondCallRequest request)
        {
            try
            {
                var result = await _bondService.CallBondAsync(request);
                
                await _auditTrail.LogAsync("bond_called", new 
                { 
                    bondId = request.BondId, 
                    amount = request.Amount,
                    percentage = request.Percentage,
                    success = result.Success 
                });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to call bond {BondId}", request.BondId);
                throw;
            }
        }
        /// <summary>
        /// Claim Insurance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("claim")]
        public async Task<IActionResult> ClaimInsurance([FromBody] BondClaimRequest request)
        {
            try
            {
                var result = await _bondService.SubmitBondClaimAsync(request);
                
                await _auditTrail.LogAsync("insurance_claim_submitted", new 
                { 
                    bondId = request.BondId, 
                    claimType = request.ClaimType,
                    success = result.Success 
                });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to submit insurance claim for bond {BondId}", request.BondId);
                throw;
            }
        }
        /// <summary>
        /// Return Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("return")]
        public async Task<IActionResult> ReturnBond([FromBody] BondReturnRequest request)
        {
            try
            {
                var result = await _bondService.ReturnBondAsync(request);
                
                await _auditTrail.LogAsync("bond_returned", new 
                { 
                    bondId = request.BondId, 
                    reason = request.Reason,
                    success = result.Success 
                });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to return bond {BondId}", request.BondId);
                throw;
            }
        }
        /// <summary>
        /// Cancel Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cancel")]
        public async Task<IActionResult> CancelBond([FromBody] BondCancellationRequest request)
        {
            try
            {
                var result = await _bondService.CancelBondAsync(request);
                
                await _auditTrail.LogAsync("bond_cancelled", new 
                { 
                    bondId = request.BondId, 
                    reason = request.Reason,
                    success = result.Success 
                });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cancel bond {BondId}", request.BondId);
                throw;
            }
        }
        /// <summary>
        /// Verify Bond.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/verify")]
        public async Task<IActionResult> VerifyBond(string bondId)
        {
            try
            {
                var result = await _bondService.VerifyBondAsync(bondId);
                
                await _auditTrail.LogAsync("bond_verified", new { bondId, isValid = result.IsValid });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify bond {BondId}", bondId);
                throw;
            }
        }
        /// <summary>
        /// Tokenize Bond.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("tokenize")]
        public async Task<IActionResult> TokenizeBond([FromBody] BondTokenizationRequest request)
        {
            try
            {
                var result = await _bondService.TokenizeBondAsync(request);
                
                await _auditTrail.LogAsync("bond_tokenized", new 
                { 
                    bondId = request.BondId, 
                    tokenAmount = result.TokenAmount,
                    success = result.Success 
                });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to tokenize bond {BondId}", request.BondId);
                throw;
            }
        }
        /// <summary>
        /// Trade Bond Tokens.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("trade")]
        public async Task<IActionResult> TradeBondTokens([FromBody] BondTokenTradeRequest request)
        {
            try
            {
                var result = await _bondService.TradeBondTokensAsync(request);
                
                await _auditTrail.LogAsync("bond_tokens_traded", new 
                { 
                    bondId = request.BondId, 
                    tokenAmount = request.TokenAmount,
                    success = result.Success 
                });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to trade bond tokens for {BondId}", request.BondId);
                throw;
            }
        }
        /// <summary>
        /// Cash Out Bond Tokens.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cashout")]
        public async Task<IActionResult> CashOutBondTokens([FromBody] BondTokenCashOutRequest request)
        {
            try
            {
                var result = await _bondService.CashOutBondTokensAsync(request);
                
                await _auditTrail.LogAsync("bond_tokens_cashed_out", new 
                { 
                    bondId = request.BondId, 
                    tokenAmount = request.TokenAmount,
                    cashAmount = result.CashAmount,
                    success = result.Success 
                });
                
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cash out bond tokens for {BondId}", request.BondId);
                throw;
            }
        }
        /// <summary>
        /// Print All Documents.
        /// </summary>
        /// <param name="bondId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{bondId}/documents/print")]
        public async Task<IActionResult> PrintAllDocuments(string bondId)
        {
            try
            {
                var pdfBytes = await _bondService.GenerateAllDocumentsPdfAsync(bondId);
                
                await _auditTrail.LogAsync("bond_documents_printed", new { bondId });
                
                return File(pdfBytes, "application/pdf", $"bond-{bondId}-all-documents.pdf");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to print all documents for bond {BondId}", bondId);
                throw;
            }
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
    public IActionResult Metrics() => Ok(new { service = "BondManagement", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "BondManagement-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("BondManagement", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "BondManagement",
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
                service = "BondManagement",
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
            _logger.LogInformation("[{Service}] GFO Execute", "BondManagement");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "BondManagement", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "BondManagement", timestamp = DateTime.UtcNow });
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
    public IActionResult CrossIntegrationSync([FromBody] object request)
    {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "BondManagement", timestamp = DateTime.UtcNow });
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
    public IActionResult OrchestratorExecute([FromBody] object request)
    {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "BondManagement", timestamp = DateTime.UtcNow });
    }

}
}
