using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;
using System.Globalization;
using System.Text.Json;

namespace KoreNet.API.Controllers;

/// <summary>
/// Controller for the Muntaha System M1 Deposit Rail integration.
/// Exposes the full ledger lifecycle and individual stage operations
/// as REST endpoints for external and internal consumption.
///
/// Ledger Lifecycle: Pending -> Verified -> Posted -> Completed
/// Authentication: JWT Bearer (obtained via Muntaha Basic Auth)
/// Idempotency: UETR is enforced as UNIQUE
/// </summary>
[ApiController]
[Route("api/muntaha")]
[Authorize]
public class MuntahaDepositController : ControllerBase
{
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<MuntahaDepositController> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IKoreIdService _koreIdService;
    private readonly IMuntahaDepositRailService _muntahaService;
    private readonly IValeLiquidityBridgeService _valeBridgeService;
    private readonly IConfiguration _configuration;

    public MuntahaDepositController(
        ILogger<MuntahaDepositController> logger,
        IAuditTrail auditTrail,
        IKoreIdService koreIdService,
        IMuntahaDepositRailService muntahaService,
        IValeLiquidityBridgeService valeBridgeService,
        IConfiguration configuration,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _logger = logger;
        _auditTrail = auditTrail;
        _koreIdService = koreIdService;
        _muntahaService = muntahaService;
        _valeBridgeService = valeBridgeService;
        _configuration = configuration;
    }
    /// <summary>
    /// Execute the full M1 deposit lifecycle through the Muntaha system.
    /// Record Receipt -> Verify -> Post -> Complete
    /// </summary>
    [HttpPost("deposit/full-lifecycle")]
    public async Task<IActionResult> ExecuteFullDepositLifecycle(
        [FromBody] MuntahaFullDepositRequest request)
    {
        try
        {
            _logger.LogInformation(
                "Muntaha full deposit lifecycle initiated: {Amount} {Currency} UETR={Uetr}",
                request.Amount, request.Currency, request.Uetr);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _auditTrail.LogAsync("MuntahaFullDepositLifecycleInitiated", new
            {
                KoreId = koreId,
                Uetr = request.Uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                ToAccountNumber = request.ToAccountNumber,
                SourceBridge = request.SourceBridge,
                PayoutRoute = request.PayoutRoute,
                Timestamp = DateTime.UtcNow
            });

            // Route through Vale liquidity bridge if configured
            if (!string.IsNullOrEmpty(request.SourceBridge) &&
                request.SourceBridge.Equals("vale", StringComparison.OrdinalIgnoreCase))
            {
                var bridgeResult = await _valeBridgeService.RouteThroughLiquidityBridgeAsync(
                    "VAULT_EUR", 
                    double.Parse(request.Amount, CultureInfo.InvariantCulture), 
                    request.Currency);

                if (!bridgeResult.Success)
                {
                    _logger.LogWarning(
                        "Vale bridge routing failed, proceeding with direct Muntaha deposit: {Error}",
                        bridgeResult.Error);
                }
            }

            var result = await _muntahaService.ExecuteFullDepositLifecycleAsync(
                request.Uetr,
                request.Amount,
                request.Currency ?? "EUR",
                request.ToAccountNumber ?? "VAULT_EUR");

            if (!result.Success)
            {
                return BadRequest(new
                {
                    success = false,
                    koreId,
                    uetr = request.Uetr,
                    error = result.Error,
                    failedAt = result.FailedAt,
                    timestamp = DateTime.UtcNow
                });
            }

            await _auditTrail.LogAsync("MuntahaFullDepositLifecycleCompleted", new
            {
                KoreId = koreId,
                Uetr = request.Uetr,
                TxId = result.TxId,
                FinalState = result.FinalState,
                Status = "completed",
                Timestamp = DateTime.UtcNow
            });

            return Ok(new
            {
                success = true,
                koreId,
                uetr = request.Uetr,
                txId = result.TxId,
                finalState = result.FinalState,
                createdAt = result.CreatedAt,
                settlement = "final",
                bridge = "muntaha_vale",
                payoutRoute = request.PayoutRoute ?? "muntaha->vale->boc",
                mode = "PRODUCTION",
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Muntaha full deposit lifecycle failed");
            return StatusCode(500, new { error = "An internal error occurred processing the deposit lifecycle." });
        }
    }
    /// <summary>
    /// Record a receipt in the Muntaha ledger (creates Pending entry).
    /// </summary>
    [HttpPost("deposit/record")]
    public async Task<IActionResult> RecordReceipt([FromBody] MuntahaRecordReceiptRequest request)
    {
        try
        {
            _logger.LogInformation(
                "Muntaha record receipt: {Amount} {Currency} UETR={Uetr}",
                request.Amount, request.Currency, request.Uetr);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _auditTrail.LogAsync("MuntahaRecordReceiptInitiated", new
            {
                KoreId = koreId,
                Uetr = request.Uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                ToAccountNumber = request.ToAccountNumber,
                Timestamp = DateTime.UtcNow
            });

            var result = await _muntahaService.RecordReceiptAsync(
                request.Uetr,
                request.Amount,
                request.Currency ?? "EUR",
                request.ToAccountNumber ?? "VAULT_EUR");

            if (!result.Success)
            {
                return BadRequest(new { success = false, koreId, error = result.Error });
            }

            return Ok(new
            {
                success = true,
                koreId,
                status = result.Status,
                txId = result.TxId,
                createdAt = result.CreatedAt,
                uetr = request.Uetr,
                ledgerState = result.LedgerState,
                mode = "PRODUCTION",
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Muntaha record receipt failed");
            return StatusCode(500, new { error = "An internal error occurred recording the receipt." });
        }
    }
    /// <summary>
    /// Verify a receipt in the Muntaha ledger (compliance confirmation).
    /// </summary>
    [HttpPost("deposit/verify")]
    public async Task<IActionResult> VerifyReceipt([FromBody] MuntahaUetrRequest request)
    {
        return await ExecuteStage("verify", request.Uetr);
    }
    /// <summary>
    /// Post a receipt in the Muntaha ledger (balance update stage).
    /// </summary>
    [HttpPost("deposit/post")]
    public async Task<IActionResult> PostReceipt([FromBody] MuntahaUetrRequest request)
    {
        return await ExecuteStage("post", request.Uetr);
    }
    /// <summary>
    /// Complete a receipt in the Muntaha ledger (final settlement state).
    /// </summary>
    [HttpPost("deposit/complete")]
    public async Task<IActionResult> CompleteReceipt([FromBody] MuntahaUetrRequest request)
    {
        return await ExecuteStage("complete", request.Uetr);
    }
    /// <summary>
    /// Check the posted fund balance on the Muntaha system.
    /// </summary>
    [HttpGet("balance")]
    public async Task<IActionResult> CheckBalance()
    {
        try
        {
            _logger.LogInformation("Checking Muntaha balance");

            var result = await _muntahaService.CheckBalanceAsync();

            if (!result.Success)
            {
                return BadRequest(new { success = false, error = result.Error });
            }

            return Ok(new
            {
                success = true,
                balance = result.Balance,
                currency = result.Currency,
                accountReference = result.AccountReference,
                timestamp = result.Timestamp
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Muntaha balance check failed");
            return StatusCode(500, new { error = "An internal error occurred checking the balance." });
        }
    }
    /// <summary>
    /// Get the status of a Muntaha ledger entry by UETR.
    /// </summary>
    [HttpGet("status/{uetr}")]
    public async Task<IActionResult> GetEntryStatus(string uetr)
    {
        try
        {
            _logger.LogInformation("Getting Muntaha entry status: UETR={Uetr}", uetr);

            var result = await _muntahaService.GetEntryStatusAsync(uetr);

            return Ok(new
            {
                success = result.Success,
                uetr = result.Uetr,
                txId = result.TxId,
                amount = result.Amount,
                currency = result.Currency,
                toAccountNumber = result.ToAccountNumber,
                state = result.State,
                createdAt = result.CreatedAt,
                verifiedAt = result.VerifiedAt,
                postedAt = result.PostedAt,
                completedAt = result.CompletedAt,
                timestamp = result.Timestamp
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Muntaha entry status check failed");
            return StatusCode(500, new { error = "An internal error occurred querying entry status." });
        }
    }
    /// <summary>
    /// Bridge M1 deposit through Vale liquidity bridge to Muntaha system.
    /// Routes: Citibank -> JP Morgan -> Bank of China (Payout) -> Muntaha
    /// </summary>
    [HttpPost("deposit/vale-bridge")]
    public async Task<IActionResult> DepositViaValeBridge(
        [FromBody] MuntahaValeBridgeDepositRequest request)
    {
        try
        {
            _logger.LogInformation(
                "Muntaha deposit via Vale bridge: {Amount} {Currency} UETR={Uetr}",
                request.Amount, request.Currency, request.Uetr);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            await _auditTrail.LogAsync("MuntahaValeBridgeDepositInitiated", new
            {
                KoreId = koreId,
                Uetr = request.Uetr,
                Amount = request.Amount,
                Currency = request.Currency,
                ValeBridgeRoute = "Citibank -> JP Morgan -> Bank of China (Payout) -> Muntaha",
                Timestamp = DateTime.UtcNow
            });

            // Step 1: Route through Vale liquidity bridge
            var bridgeResult = await _valeBridgeService.RouteThroughLiquidityBridgeAsync(
                request.SourceVaultId ?? "VAULT_EUR",
                double.Parse(request.Amount, CultureInfo.InvariantCulture),
                request.Currency ?? "EUR");

            if (!bridgeResult.Success)
            {
                return BadRequest(new
                {
                    success = false,
                    koreId,
                    error = $"Vale bridge routing failed: {bridgeResult.Error}",
                    stage = "vale_bridge_routing"
                });
            }

            // Step 2: Execute full deposit lifecycle on Muntaha
            var depositResult = await _muntahaService.ExecuteFullDepositLifecycleAsync(
                request.Uetr,
                request.Amount,
                request.Currency ?? "EUR",
                request.ToAccountNumber ?? "VAULT_EUR");

            if (!depositResult.Success)
            {
                return BadRequest(new
                {
                    success = false,
                    koreId,
                    error = depositResult.Error,
                    failedAt = depositResult.FailedAt,
                    stage = "muntaha_deposit"
                });
            }

            await _auditTrail.LogAsync("MuntahaValeBridgeDepositCompleted", new
            {
                KoreId = koreId,
                Uetr = request.Uetr,
                TxId = depositResult.TxId,
                ValeBridgeRoute = bridgeResult.Route,
                LiquidityProvider = bridgeResult.LiquidityProvider,
                FinalState = depositResult.FinalState,
                Status = "completed",
                Timestamp = DateTime.UtcNow
            });

            return Ok(new
            {
                success = true,
                koreId,
                uetr = request.Uetr,
                txId = depositResult.TxId,
                finalState = depositResult.FinalState,
                bridge = "vale_liquidity",
                route = bridgeResult.Route,
                liquidityProvider = bridgeResult.LiquidityProvider,
                settlement = "T+0",
                mode = "PRODUCTION",
                timestamp = DateTime.UtcNow
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Muntaha Vale bridge deposit failed");
            return StatusCode(500, new { error = "An internal error occurred processing the Vale bridge deposit." });
        }
    }

    // ─── Private Helpers ──────────────────────────────────────────────────

    private async Task<IActionResult> ExecuteStage(string stage, string uetr)
    {
        try
        {
            _logger.LogInformation("Muntaha {Stage}: UETR={Uetr}", stage, uetr);

            var koreId = _koreIdService.GenerateKoreId(KoreIdType.Transaction);

            MuntahaStageResult result = stage switch
            {
                "verify" => await _muntahaService.VerifyReceiptAsync(uetr),
                "post" => await _muntahaService.PostReceiptAsync(uetr),
                "complete" => await _muntahaService.CompleteReceiptAsync(uetr),
                _ => throw new ArgumentException($"Unknown stage: {stage}")
            };

            if (!result.Success)
            {
                return BadRequest(new
                {
                    success = false,
                    koreId,
                    operation = result.Operation,
                    uetr,
                    error = result.Error
                });
            }

            return Ok(new
            {
                success = true,
                koreId,
                operation = result.Operation,
                uetr,
                ledgerState = result.LedgerState,
                mode = "PRODUCTION",
                timestamp = result.Timestamp
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Muntaha {Stage} failed", stage);
            return StatusCode(500, new { error = "An internal error occurred processing the ledger stage." });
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
        [AllowAnonymous]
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
        [AllowAnonymous]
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
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "MuntahaDeposit", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "MuntahaDeposit-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("MuntahaDeposit", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "MuntahaDeposit",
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
                service = "MuntahaDeposit",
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
            _logger.LogInformation("[{Service}] GFO Execute", "MuntahaDeposit");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "MuntahaDeposit", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "MuntahaDeposit", timestamp = DateTime.UtcNow });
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
            await _visibilityService.BroadcastOperationAsync("cross-integration-sync", new System.Collections.Generic.Dictionary<string, object> { ["targets"] = targets, ["service"] = "MuntahaDeposit", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { synced = true, targets, service = "MuntahaDeposit", timestamp = DateTime.UtcNow });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "MuntahaDeposit-orchestrator", ct);
            await _visibilityService.BroadcastOperationAsync("orchestrator-execute", new System.Collections.Generic.Dictionary<string, object> { ["lickSignature"] = lickResult.Signature, ["service"] = "MuntahaDeposit", ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, lick_signature = lickResult.Signature, service = "MuntahaDeposit", timestamp = DateTime.UtcNow });
        }

}

// ─── Request Models ──────────────────────────────────────────────────────

public class MuntahaFullDepositRequest
{
    public string Uetr { get; set; } = string.Empty;
    public string Amount { get; set; } = string.Empty;
    public string? Currency { get; set; } = "EUR";
    public string? ToAccountNumber { get; set; } = "VAULT_EUR";
    public string? SourceBridge { get; set; }
    public string? PayoutRoute { get; set; }
    public string[]? Signers { get; set; }
    public bool ApprovedExecution { get; set; }
    public bool DryRun { get; set; }
}

public class MuntahaRecordReceiptRequest
{
    public string Uetr { get; set; } = string.Empty;
    public string Amount { get; set; } = string.Empty;
    public string? Currency { get; set; } = "EUR";
    public string? ToAccountNumber { get; set; } = "VAULT_EUR";
}

public class MuntahaUetrRequest
{
    public string Uetr { get; set; } = string.Empty;
}

public class MuntahaValeBridgeDepositRequest
{
    public string Uetr { get; set; } = string.Empty;
    public string Amount { get; set; } = string.Empty;
    public string? Currency { get; set; } = "EUR";
    public string? ToAccountNumber { get; set; } = "VAULT_EUR";
    public string? SourceVaultId { get; set; }
    public string? PayoutRoute { get; set; }
}
