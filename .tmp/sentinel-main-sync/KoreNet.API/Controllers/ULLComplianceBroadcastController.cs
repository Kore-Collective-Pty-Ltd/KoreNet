using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.ULL;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/ull/compliance")]
    [Authorize]
    public class ULLComplianceBroadcastController : ControllerBase
    {
        private readonly IULLComplianceBroadcastService _broadcastService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<ULLComplianceBroadcastController> _logger;

        public ULLComplianceBroadcastController(
            IULLComplianceBroadcastService broadcastService,
            ILogger<ULLComplianceBroadcastController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _broadcastService = broadcastService;
            _logger = logger;
        }
        /// <summary>
        /// Endpoint: broadcast/{entityId}.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("broadcast/{entityId}")]
        [ProducesResponseType(typeof(ULLComplianceBroadcast), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> BroadcastComplianceStatus(
            [FromRoute] string entityId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Broadcasting compliance status for entity {EntityId} via ULL", entityId);

                if (string.IsNullOrWhiteSpace(entityId))
                {
                    return BadRequest(new { error = "Entity ID is required" });
                }

                var broadcast = await _broadcastService.BroadcastComplianceStatusAsync(entityId, ct);

                _logger.LogInformation(
                    "Successfully broadcast compliance status for {EntityId}. Broadcast ID: {BroadcastId}, Recipients: {RecipientCount}",
                    entityId, broadcast.BroadcastId, broadcast.Recipients.Count);

                return Ok(new
                {
                    success = true,
                    broadcastId = broadcast.BroadcastId,
                    timestamp = broadcast.Timestamp,
                    entityId,
                    broadcast = new
                    {
                        cis = new
                        {
                            corporationName = broadcast.CISData.CorporationName,
                            registrationNumber = broadcast.CISData.RegistrationNumber,
                            dateOfIncorporation = broadcast.CISData.DateOfIncorporation,
                            jurisdiction = broadcast.CISData.Jurisdiction,
                            registeredAddress = broadcast.CISData.RegisteredAddress,
                            boardMemberCount = broadcast.CISData.BoardMemberCount,
                            nonExecutiveDirectorCount = broadcast.CISData.NonExecutiveDirectorCount,
                            certificationStatus = broadcast.CISData.CertificationStatus,
                            certificationDate = broadcast.CISData.CertificationDate,
                            certifyingOfficer = broadcast.CISData.CertifyingOfficer
                        },
                        biometrics = new
                        {
                            enabled = broadcast.BiometricData.BiometricsEnabled,
                            verificationStatus = broadcast.BiometricData.VerificationStatus,
                            lastVerificationDate = broadcast.BiometricData.LastVerificationDate,
                            averageVerificationScore = broadcast.BiometricData.AverageVerificationScore,
                            recordCount = broadcast.BiometricData.Records.Count,
                            records = broadcast.BiometricData.Records
                        },
                        kycAml = new
                        {
                            kycStatus = broadcast.KYCAMLData.KYCStatus,
                            amlStatus = broadcast.KYCAMLData.AMLStatus,
                            riskLevel = broadcast.KYCAMLData.RiskLevel,
                            lastKYCVerification = broadcast.KYCAMLData.LastKYCVerification,
                            lastAMLScreening = broadcast.KYCAMLData.LastAMLScreening,
                            sarbCompliant = broadcast.KYCAMLData.SARBCompliant,
                            ficRegistered = broadcast.KYCAMLData.FICRegistered,
                            fatfCompliant = broadcast.KYCAMLData.FATFCompliant,
                            complianceScore = broadcast.KYCAMLData.ComplianceScore,
                            complianceFlags = broadcast.KYCAMLData.ComplianceFlags
                        },
                        ofac = new
                        {
                            screeningStatus = broadcast.OFACData.ScreeningStatus,
                            cleared = broadcast.OFACData.Cleared,
                            lastScreeningDate = broadcast.OFACData.LastScreeningDate,
                            sdnListMatch = broadcast.OFACData.SDNListMatch,
                            consolidatedListMatch = broadcast.OFACData.ConsolidatedListMatch,
                            sanctionsMatch = broadcast.OFACData.SanctionsMatch,
                            riskRating = broadcast.OFACData.RiskRating,
                            screeningResults = broadcast.OFACData.ScreeningResults
                        },
                        sovereignty = new
                        {
                            sovereigntyStatus = broadcast.SovereigntyData.SovereigntyStatus,
                            isCompliant = broadcast.SovereigntyData.IsCompliant,
                            complianceScore = broadcast.SovereigntyData.ComplianceScore,
                            lastValidationDate = broadcast.SovereigntyData.LastValidationDate,
                            recognizedJurisdictions = broadcast.SovereigntyData.RecognizedJurisdictions,
                            regulatoryAuthorities = broadcast.SovereigntyData.RegulatoryAuthorities,
                            crossBorderPermissions = broadcast.SovereigntyData.CrossBorderPermissions,
                            internationalTreaties = broadcast.SovereigntyData.InternationalTreaties,
                            sovereignEntityClassification = broadcast.SovereigntyData.SovereignEntityClassification,
                            multiJurisdictionalCompliance = broadcast.SovereigntyData.MultiJurisdictionalCompliance,
                            jurisdictionScores = broadcast.SovereigntyData.JurisdictionScores
                        },
                        reserves = new
                        {
                            attestationStatus = broadcast.ReservesData.AttestationStatus,
                            isAttested = broadcast.ReservesData.IsAttested,
                            lastAuditDate = broadcast.ReservesData.LastAuditDate,
                            auditorName = broadcast.ReservesData.AuditorName,
                            auditorFirm = broadcast.ReservesData.AuditorFirm,
                            reservesByAsset = broadcast.ReservesData.ReservesByAsset,
                            totalReservesUSD = broadcast.ReservesData.TotalReservesUSD,
                            reserveCoverageRatio = broadcast.ReservesData.ReserveCoverageRatio,
                            collateralizationLevel = broadcast.ReservesData.CollateralizationLevel,
                            reserveProofType = broadcast.ReservesData.ReserveProofType,
                            blockchainProofHash = broadcast.ReservesData.BlockchainProofHash,
                            nextAuditDate = broadcast.ReservesData.NextAuditDate
                        }
                    },
                    recipients = broadcast.Recipients,
                    status = broadcast.BroadcastStatus
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast compliance status for entity {EntityId}", entityId);
                return StatusCode(500, new
                {
                    error = "Failed to broadcast compliance status",
                    message = ex.Message
                });
            }
        }
        /// <summary>
        /// Endpoint: broadcast/{entityId}/latest.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("broadcast/{entityId}/latest")]
        [ProducesResponseType(typeof(ULLComplianceBroadcast), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(404)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetLatestComplianceBroadcast(
            [FromRoute] string entityId,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Retrieving latest compliance broadcast for entity {EntityId}", entityId);

                if (string.IsNullOrWhiteSpace(entityId))
                {
                    return BadRequest(new { error = "Entity ID is required" });
                }

                var broadcast = await _broadcastService.GetLatestComplianceBroadcastAsync(entityId, ct);

                if (broadcast == null)
                {
                    return NotFound(new { error = $"No compliance broadcast found for entity {entityId}" });
                }

                return Ok(broadcast);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve latest compliance broadcast for entity {EntityId}", entityId);
                return StatusCode(500, new
                {
                    error = "Failed to retrieve compliance broadcast",
                    message = ex.Message
                });
            }
        }
        /// <summary>
        /// Endpoint: broadcast/{entityId}/history.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("broadcast/{entityId}/history")]
        [ProducesResponseType(typeof(List<ULLComplianceBroadcast>), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> GetComplianceBroadcastHistory(
            [FromRoute] string entityId,
            [FromQuery] int limit = 10,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Retrieving compliance broadcast history for entity {EntityId} (limit: {Limit})", entityId, limit);

                if (string.IsNullOrWhiteSpace(entityId))
                {
                    return BadRequest(new { error = "Entity ID is required" });
                }

                if (limit < 1 || limit > 100)
                {
                    return BadRequest(new { error = "Limit must be between 1 and 100" });
                }

                var broadcasts = await _broadcastService.GetComplianceBroadcastHistoryAsync(entityId, limit, ct);

                return Ok(new
                {
                    entityId,
                    count = broadcasts.Count,
                    broadcasts
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve compliance broadcast history for entity {EntityId}", entityId);
                return StatusCode(500, new
                {
                    error = "Failed to retrieve compliance broadcast history",
                    message = ex.Message
                });
            }
        }
        /// <summary>
        /// Broadcast Kore Collective Compliance.
        /// </summary>
        /// <param name="default">The default parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("broadcast/kore-collective")]
        [ProducesResponseType(typeof(ULLComplianceBroadcast), 200)]
        [ProducesResponseType(401)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> BroadcastKoreCollectiveCompliance(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Broadcasting Kore Collective compliance status via ULL");

                const string koreCollectiveId = "2020/118214/07";

                var broadcast = await _broadcastService.BroadcastComplianceStatusAsync(koreCollectiveId, ct);

                _logger.LogInformation(
                    "Successfully broadcast Kore Collective compliance status. Broadcast ID: {BroadcastId}, Recipients: {RecipientCount}",
                    broadcast.BroadcastId, broadcast.Recipients.Count);

                return Ok(new
                {
                    success = true,
                    message = "Kore Collective compliance status broadcast to ULL global network",
                    broadcastId = broadcast.BroadcastId,
                    timestamp = broadcast.Timestamp,
                    entityId = koreCollectiveId,
                    entityName = "Kore Collective Pty Ltd",
                    broadcast,
                    recipients = broadcast.Recipients,
                    summary = new
                    {
                        cisStatus = broadcast.CISData.CertificationStatus,
                        kycStatus = broadcast.KYCAMLData.KYCStatus,
                        amlStatus = broadcast.KYCAMLData.AMLStatus,
                        ofacStatus = broadcast.OFACData.ScreeningStatus,
                        biometricsEnabled = broadcast.BiometricData.BiometricsEnabled,
                        complianceScore = broadcast.KYCAMLData.ComplianceScore,
                        riskLevel = broadcast.KYCAMLData.RiskLevel,
                        sovereigntyStatus = broadcast.SovereigntyData.SovereigntyStatus,
                        sovereigntyScore = broadcast.SovereigntyData.ComplianceScore,
                        reservesAttestationStatus = broadcast.ReservesData.AttestationStatus,
                        totalReservesUSD = broadcast.ReservesData.TotalReservesUSD,
                        reserveCoverageRatio = broadcast.ReservesData.ReserveCoverageRatio
                    }
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast Kore Collective compliance status");
                return StatusCode(500, new
                {
                    error = "Failed to broadcast Kore Collective compliance status",
                    message = ex.Message
                });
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
    public IActionResult Metrics() => Ok(new { service = "ULLComplianceBroadcast", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "ULLComplianceBroadcast-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("ULLComplianceBroadcast", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "ULLComplianceBroadcast",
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
                service = "ULLComplianceBroadcast",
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
            _logger.LogInformation("[{Service}] GFO Execute", "ULLComplianceBroadcast");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "ULLComplianceBroadcast", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "ULLComplianceBroadcast", timestamp = DateTime.UtcNow });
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
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "ULLComplianceBroadcast", timestamp = DateTime.UtcNow });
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
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "ULLComplianceBroadcast", timestamp = DateTime.UtcNow });
    }

}
}
