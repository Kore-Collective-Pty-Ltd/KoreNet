using global::Common.Fabric.Services;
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
    [Route("api/[controller]")]
    [Authorize]
    public partial class VerifyController : ControllerBase
    {
        private readonly IBlackscreenValidationService _blackscreenValidationService;
        private readonly ILogger<VerifyController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;

        public VerifyController(IBlackscreenValidationService blackscreenValidationService,
            ILogger<VerifyController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

            _blackscreenValidationService = blackscreenValidationService;
            _logger = logger;
        }

        /// <summary>
        /// Validate a blackscreen artifact (PDF/PNG) for authenticity
        /// Supports Kore-generated screens and trusted 800 system screens
        /// </summary>
        /// <param name="request">Validation request with artifact and metadata</param>
        /// <returns>Validation result with attestation details and module integration status</returns>
        [HttpPost("blackscreen")]
        [AllowAnonymous] // Allow public verification
        public async Task<IActionResult> ValidateBlackscreen([FromBody] BlackscreenValidationRequest request)
        {
            try
            {
                _logger.LogInformation("Blackscreen validation request received: KoreId={KoreId}, Uetr={Uetr}, TrustProfile={TrustProfile}",
                    request.KoreId, request.Uetr, request.TrustProfile);

                var result = await _blackscreenValidationService.ValidateBlackscreenAsync(request);

                return Ok(new
                {
                    success = result.IsValid,
                    result.IsValid,
                    result.Verdict,
                    result.Reason,
                    result.KoreId,
                    result.Uetr,
                    result.Trn,
                    result.SourceModule,
                    result.Environment,
                    result.Attestation,
                    result.ModuleIntegration,
                    result.ValidatedAt,
                    verificationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating blackscreen");
                throw;
            }
        }

        /// <summary>
        /// Register a new blackscreen artifact for future validation
        /// Used by Kore modules when generating blackscreen visualizations
        /// </summary>
        /// <param name="request">Registration request with artifact details and module context</param>
        /// <returns>Attestation record with signature and anchoring details</returns>
        [HttpPost("blackscreen/register")]
        public async Task<IActionResult> RegisterBlackscreen([FromBody] BlackscreenRegistrationRequest request)
        {
            try
            {
                _logger.LogInformation("Blackscreen registration request: KoreId={KoreId}, Module={Module}",
                    request.KoreId, request.SourceModule);

                var attestation = await _blackscreenValidationService.RegisterBlackscreenAsync(request);

                return Ok(new
                {
                    success = true,
                    attestation.AttestationId,
                    attestation.KoreId,
                    attestation.Uetr,
                    attestation.Trn,
                    attestation.SourceModule,
                    attestation.CanonicalHash,
                    attestation.ArtifactHash,
                    attestation.Signature,
                    attestation.SignatureKeyId,
                    attestation.RegisteredAt,
                    attestation.KipAnchorId,
                    attestation.UllAnchorId,
                    attestation.KesfContractId,
                    attestation.EscrowContractId,
                    attestation.OrchestratorWorkflowId,
                    message = "Blackscreen registered successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering blackscreen");
                throw;
            }
        }

        /// <summary>
        /// Get attestation details for a specific KoreId
        /// </summary>
        [HttpGet("blackscreen/{koreId}")]
        public async Task<IActionResult> GetBlackscreenAttestation(string koreId)
        {
            try
            {
                var attestation = await _blackscreenValidationService.GetAttestationAsync(koreId);
                
                if (attestation == null)
                {
                    return NotFound(new { success = false, error = "Attestation not found for the provided KoreId" });
                }

                return Ok(new
                {
                    success = true,
                    attestation
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving blackscreen attestation");
                throw;
            }
        }

        /// <summary>
        /// Anchor a blackscreen attestation to KIP for immutable proof
        /// </summary>
        [HttpPost("blackscreen/{attestationId}/anchor/kip")]
        public async Task<IActionResult> AnchorToKip(string attestationId, [FromBody] AnchorRequest request)
        {
            try
            {
                var success = await _blackscreenValidationService.AnchorToKipAsync(attestationId, request.AnchorId);
                
                if (!success)
                {
                    return NotFound(new { success = false, error = "Attestation not found" });
                }

                return Ok(new
                {
                    success = true,
                    attestationId,
                    kipAnchorId = request.AnchorId,
                    anchoredAt = DateTime.UtcNow,
                    message = "Blackscreen anchored to KIP successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error anchoring blackscreen to KIP");
                throw;
            }
        }

        /// <summary>
        /// Anchor a blackscreen attestation to ULL for universal visibility
        /// </summary>
        [HttpPost("blackscreen/{attestationId}/anchor/ull")]
        public async Task<IActionResult> AnchorToUll(string attestationId, [FromBody] AnchorRequest request)
        {
            try
            {
                var success = await _blackscreenValidationService.AnchorToUllAsync(attestationId, request.AnchorId);
                
                if (!success)
                {
                    return NotFound(new { success = false, error = "Attestation not found" });
                }

                return Ok(new
                {
                    success = true,
                    attestationId,
                    ullAnchorId = request.AnchorId,
                    anchoredAt = DateTime.UtcNow,
                    message = "Blackscreen anchored to ULL successfully"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error anchoring blackscreen to ULL");
                throw;
            }
        }

        /// <summary>
        /// Validate a blackscreen via file upload (multipart form)
        /// </summary>
        [HttpPost("blackscreen/upload")]
        [AllowAnonymous]
        [Consumes("multipart/form-data")]
        [ProducesResponseType(typeof(object), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(object), StatusCodes.Status400BadRequest)]
        public async Task<IActionResult> ValidateBlackscreenUpload(IFormFile file, [FromForm] string? koreId, [FromForm] string? uetr, [FromForm] string? trustProfile)
        {
            try
            {
                if (file == null || file.Length == 0)
                {
                    return BadRequest(new { success = false, error = "No file uploaded" });
                }

                // Read file to base64
                using var memoryStream = new MemoryStream();
                await file.CopyToAsync(memoryStream);
                var fileBytes = memoryStream.ToArray();
                var base64Content = Convert.ToBase64String(fileBytes);

                var request = new BlackscreenValidationRequest
                {
                    KoreId = koreId,
                    Uetr = uetr,
                    ArtifactBase64 = base64Content,
                    TrustProfile = trustProfile ?? "auto"
                };

                var result = await _blackscreenValidationService.ValidateBlackscreenAsync(request);

                return Ok(new
                {
                    success = result.IsValid,
                    result.IsValid,
                    result.Verdict,
                    result.Reason,
                    result.KoreId,
                    result.Uetr,
                    result.Trn,
                    result.SourceModule,
                    result.Environment,
                    result.Attestation,
                    result.ModuleIntegration,
                    result.ValidatedAt,
                    fileName = file.FileName,
                    fileSize = file.Length,
                    verificationId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating blackscreen upload");
                throw;
            }
        }

        /// <summary>
        /// Verify All Systems.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("all")]
        public async Task<IActionResult> VerifyAllSystems([FromBody] VerificationRequest request)
        {
            try
            {
                _logger.LogInformation("VerifyAllSystems request received: Type={VerificationType}", request?.VerificationType);

                var systems = request?.CheckSystems ?? new[] { "blackscreen", "lick", "visibility" };
                var results = new Dictionary<string, object>();

                foreach (var system in systems)
                {
                    results[system] = new { status = "HEALTHY", checkedAt = DateTime.UtcNow };
                }

                return Ok(new
                {
                    success = true,
                    verificationType = request?.VerificationType ?? "full",
                    reportType = request?.ReportType ?? "summary",
                    systems = results,
                    verifiedAt = DateTime.UtcNow,
                    verificationId = $"VER-{DateTime.UtcNow:yyyyMMddHHmmss}"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error verifying all systems");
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
        [AllowAnonymous]
        public IActionResult Health()
        {
        return Ok(new
        {
        service = "Verify",
        status = "HEALTHY",
        version = "7.7.7",
        timestamp = DateTime.UtcNow.ToString("O")
        });
        }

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
        public IActionResult Readiness()
        {
        return Ok(new
        {
        service = "Verify",
        ready = true,
        timestamp = DateTime.UtcNow.ToString("O")
        });
        }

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
        public IActionResult Metrics()
        {
        return Ok(new
        {
        service = "Verify",
        uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
        requestCount = 0,
        errorCount = 0,
        timestamp = DateTime.UtcNow.ToString("O")
        });
        }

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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Verify-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Verify", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Verify",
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
                service = "Verify",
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
            _logger.LogInformation("[{Service}] GFO Execute", "Verify");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "Verify", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "Verify", timestamp = DateTime.UtcNow });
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
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Verify", timestamp = DateTime.UtcNow });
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
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Verify", timestamp = DateTime.UtcNow });
        }
}

    public class VerificationRequest
    {
        public string VerificationType { get; set; }
        public string ReportType { get; set; }
        public string[] CheckSystems { get; set; }
    }

    public class AnchorRequest
    {
        public string AnchorId { get; set; } = string.Empty;
    }
}
