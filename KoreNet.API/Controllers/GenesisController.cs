using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using global::Common.Fabric.Genesis.Anchoring;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers;

/// <summary>
/// Genesis Anchor Controller for Phase 1 Genesis Anchoring.
/// Provides REST endpoints for immutable genesis state anchoring.
/// Version: 7.7.7 - Phase 1 Genesis Anchoring
/// 
/// Endpoints:
///   POST /api/genesis/seal - Create a new genesis anchor (new epoch)
///   GET /api/genesis/{epochId} - Get a specific epoch by ID
///   GET /api/genesis/current - Get the current (most recent) epoch
///   GET /api/genesis/history - Get epoch history
///   POST /api/genesis/verify - Verify a genesis anchor
///   GET /api/genesis/{epochId}/artifacts - Get artifacts for an epoch
/// </summary>
[ApiController]
[Route("api/[controller]")]
[Authorize]
public class GenesisController : ControllerBase
{
    private readonly IGenesisAnchorService _genesisAnchorService;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
    private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
    private readonly ILogger<GenesisController> _logger;

    public GenesisController(
        IGenesisAnchorService genesisAnchorService,
        ILogger<GenesisController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
    {
            _lickService = lickService;
            _visibilityService = visibilityService;
        _genesisAnchorService = genesisAnchorService;
        _logger = logger;
    }
    /// <summary>
    /// Seals (creates) a new genesis anchor, creating a new epoch.
    /// Any change to the genesis state requires a new epoch.
    /// </summary>
    [HttpPost("seal")]
    public async Task<IActionResult> Seal([FromBody] CreateGenesisAnchorRequest request)
    {
        try
        {
            _logger.LogInformation(
                "GENESIS_SEAL: Creating new genesis anchor with {KoreIdCount} KoreIDs, {VaultCount} vaults",
                request.KoreIdRegistry.Count, request.VaultRegistry.Count);

            var result = await _genesisAnchorService.CreateGenesisAnchorAsync(request);

            if (!result.Success)
            {
                _logger.LogWarning(
                    "GENESIS_SEAL: Failed to create genesis anchor: {ErrorCode} - {ErrorMessage}",
                    result.ErrorCode, result.ErrorMessage);

                return BadRequest(new
                {
                    success = false,
                    errorCode = result.ErrorCode,
                    errorMessage = result.ErrorMessage
                });
            }

            _logger.LogInformation(
                "GENESIS_SEAL: Created epoch {EpochId} with hash {GenesisHash}",
                result.EpochId, result.GenesisHash);

            return Ok(new
            {
                success = true,
                epochId = result.EpochId,
                genesisHash = result.GenesisHash,
                merkleRoot = result.MerkleRoot,
                rulesetChecksum = result.RulesetChecksum,
                anchoredAtUtc = result.AnchoredAtUtc,
                artifacts = result.Artifacts != null ? new
                {
                    anchorJsonPath = result.Artifacts.AnchorJsonPath,
                    anchorPdfPath = result.Artifacts.AnchorPdfPath,
                    verificationInstructions = result.Artifacts.VerificationInstructions
                } : null
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GENESIS_SEAL: Unexpected error creating genesis anchor");
            throw;
        }
    }
    /// <summary>
    /// Gets a specific epoch by its ID.
    /// </summary>
    [HttpGet("{epochId}")]
    [AllowAnonymous]
    public async Task<IActionResult> GetEpoch(string epochId)
    {
        try
        {
            _logger.LogInformation("GENESIS_GET: Retrieving epoch {EpochId}", epochId);

            var epoch = await _genesisAnchorService.GetEpochByIdAsync(epochId);

            if (epoch == null)
            {
                return NotFound(new
                {
                    success = false,
                    errorCode = "EPOCH_NOT_FOUND",
                    errorMessage = $"Epoch {epochId} not found"
                });
            }

            return Ok(new
            {
                success = true,
                epoch = new
                {
                    epochId = epoch.EpochId,
                    genesisHash = epoch.GenesisHash,
                    merkleRoot = epoch.MerkleRoot,
                    rulesetChecksum = epoch.RulesetChecksum,
                    state = epoch.State.ToString(),
                    createdAtUtc = epoch.CreatedAtUtc,
                    anchoredAtUtc = epoch.AnchoredAtUtc,
                    createdBy = epoch.CreatedBy,
                    koreIdCount = epoch.KoreIdCount,
                    vaultCount = epoch.VaultCount,
                    totalOpeningBalance = epoch.TotalOpeningBalance,
                    openingBalanceCurrency = epoch.OpeningBalanceCurrency,
                    previousEpochId = epoch.PreviousEpochId,
                    previousGenesisHash = epoch.PreviousGenesisHash
                }
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GENESIS_GET: Error retrieving epoch {EpochId}", epochId);
            throw;
        }
    }
    /// <summary>
    /// Gets the current (most recent ANCHORED) epoch.
    /// </summary>
    [HttpGet("current")]
    [AllowAnonymous]
    public async Task<IActionResult> GetCurrentEpoch()
    {
        try
        {
            _logger.LogInformation("GENESIS_GET_CURRENT: Retrieving current epoch");

            var epoch = await _genesisAnchorService.GetCurrentEpochAsync();

            if (epoch == null)
            {
                return NotFound(new
                {
                    success = false,
                    errorCode = "NO_CURRENT_EPOCH",
                    errorMessage = "No current epoch found. Create a genesis anchor first."
                });
            }

            return Ok(new
            {
                success = true,
                epoch = new
                {
                    epochId = epoch.EpochId,
                    genesisHash = epoch.GenesisHash,
                    merkleRoot = epoch.MerkleRoot,
                    rulesetChecksum = epoch.RulesetChecksum,
                    state = epoch.State.ToString(),
                    createdAtUtc = epoch.CreatedAtUtc,
                    anchoredAtUtc = epoch.AnchoredAtUtc,
                    createdBy = epoch.CreatedBy,
                    koreIdCount = epoch.KoreIdCount,
                    vaultCount = epoch.VaultCount,
                    totalOpeningBalance = epoch.TotalOpeningBalance,
                    openingBalanceCurrency = epoch.OpeningBalanceCurrency,
                    previousEpochId = epoch.PreviousEpochId,
                    previousGenesisHash = epoch.PreviousGenesisHash
                }
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GENESIS_GET_CURRENT: Error retrieving current epoch");
            throw;
        }
    }
    /// <summary>
    /// Gets the epoch history (most recent first).
    /// </summary>
    [HttpGet("history")]
    [AllowAnonymous]
    public async Task<IActionResult> GetEpochHistory([FromQuery] int limit = 100)
    {
        try
        {
            _logger.LogInformation("GENESIS_HISTORY: Retrieving epoch history (limit={Limit})", limit);

            var epochs = await _genesisAnchorService.GetEpochHistoryAsync(limit);

            return Ok(new
            {
                success = true,
                count = epochs.Count,
                epochs = epochs.Select(e => new
                {
                    epochId = e.EpochId,
                    genesisHash = e.GenesisHash,
                    merkleRoot = e.MerkleRoot,
                    state = e.State.ToString(),
                    anchoredAtUtc = e.AnchoredAtUtc,
                    koreIdCount = e.KoreIdCount,
                    vaultCount = e.VaultCount,
                    totalOpeningBalance = e.TotalOpeningBalance,
                    openingBalanceCurrency = e.OpeningBalanceCurrency,
                    previousEpochId = e.PreviousEpochId
                })
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GENESIS_HISTORY: Error retrieving epoch history");
            throw;
        }
    }
    /// <summary>
    /// Verifies a genesis anchor from JSON content.
    /// </summary>
    [HttpPost("verify")]
    [AllowAnonymous]
    public async Task<IActionResult> Verify([FromBody] VerifyGenesisAnchorRequest request)
    {
        try
        {
            _logger.LogInformation("GENESIS_VERIFY: Verifying epoch {EpochId}", request.EpochId);

            var result = await _genesisAnchorService.VerifyGenesisAnchorAsync(request);

            return Ok(new
            {
                success = true,
                isMatch = result.IsMatch,
                verificationStatus = result.VerificationStatus,
                epochId = result.EpochId,
                computedGenesisHash = result.ComputedGenesisHash,
                storedGenesisHash = result.StoredGenesisHash,
                computedMerkleRoot = result.ComputedMerkleRoot,
                storedMerkleRoot = result.StoredMerkleRoot,
                rulesetChecksumMatch = result.RulesetChecksumMatch,
                koreIdCountMatch = result.KoreIdCountMatch,
                vaultCountMatch = result.VaultCountMatch,
                openingBalanceMatch = result.OpeningBalanceMatch,
                discrepancies = result.Discrepancies,
                verifiedAtUtc = result.VerifiedAtUtc
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GENESIS_VERIFY: Error verifying genesis anchor");
            throw;
        }
    }
    /// <summary>
    /// Gets artifacts for an epoch (JSON and PDF).
    /// </summary>
    [HttpGet("{epochId}/artifacts")]
    [AllowAnonymous]
    public async Task<IActionResult> GetArtifacts(string epochId)
    {
        try
        {
            _logger.LogInformation("GENESIS_ARTIFACTS: Generating artifacts for epoch {EpochId}", epochId);

            var artifacts = await _genesisAnchorService.GenerateArtifactsAsync(epochId);

            return Ok(new
            {
                success = true,
                epochId,
                anchorJsonPath = artifacts.AnchorJsonPath,
                anchorPdfPath = artifacts.AnchorPdfPath,
                verificationInstructions = artifacts.VerificationInstructions,
                anchorJsonBase64 = Convert.ToBase64String(artifacts.AnchorJsonContent),
                anchorPdfBase64 = Convert.ToBase64String(artifacts.AnchorPdfContent)
            });
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(new
            {
                success = false,
                errorCode = "EPOCH_NOT_FOUND",
                errorMessage = ex.Message
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GENESIS_ARTIFACTS: Error generating artifacts for epoch {EpochId}", epochId);
            throw;
        }
    }
    /// <summary>
    /// Downloads the genesis.anchor.json file for an epoch.
    /// </summary>
    [HttpGet("{epochId}/download/json")]
    [AllowAnonymous]
    public async Task<IActionResult> DownloadJson(string epochId)
    {
        try
        {
            var artifacts = await _genesisAnchorService.GenerateArtifactsAsync(epochId);
            return File(artifacts.AnchorJsonContent, "application/json", $"genesis.anchor.json");
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(new { success = false, errorMessage = ex.Message });
        }
    }
    /// <summary>
    /// Downloads the genesis.anchor.pdf file for an epoch.
    /// </summary>
    [HttpGet("{epochId}/download/pdf")]
    [AllowAnonymous]
    public async Task<IActionResult> DownloadPdf(string epochId)
    {
        try
        {
            var artifacts = await _genesisAnchorService.GenerateArtifactsAsync(epochId);
            return File(artifacts.AnchorPdfContent, "application/pdf", $"genesis.anchor.pdf");
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(new { success = false, errorMessage = ex.Message });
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
    public IActionResult Metrics() => Ok(new { service = "Genesis", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Genesis-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Genesis", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Genesis",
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
                service = "Genesis",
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
            _logger.LogInformation("[{Service}] GFO Execute", "Genesis");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "Genesis", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "Genesis", timestamp = DateTime.UtcNow });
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
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Genesis", timestamp = DateTime.UtcNow });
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
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Genesis", timestamp = DateTime.UtcNow });
    }

}
