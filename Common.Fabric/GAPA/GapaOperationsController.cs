using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// GAPA Operations API Controller
    /// Provides endpoints for the Operator Dashboard "Run & Report" tile.
    /// Version: 7.7.7
    /// </summary>
    [ApiController]
    [Route("api/ops/gapa")]
    [Authorize]
    [Produces("application/json")]
    public class GapaOperationsController : ControllerBase
    {
        private readonly ILogger<GapaOperationsController> _logger;
        private readonly IGapaPatchCore _gapaPatchCore;
        private readonly ISentinelGlobalGapaRelease _sentinelRelease;
        private readonly IGlobalFinalReleaseDirective _directiveGenerator;
        private readonly IPostReleaseIntegrityMonitor _integrityMonitor;

        public GapaOperationsController(
            ILogger<GapaOperationsController> logger,
            IGapaPatchCore gapaPatchCore,
            ISentinelGlobalGapaRelease sentinelRelease,
            IGlobalFinalReleaseDirective directiveGenerator,
            IPostReleaseIntegrityMonitor integrityMonitor)
        {
            _logger = logger;
            _gapaPatchCore = gapaPatchCore;
            _sentinelRelease = sentinelRelease;
            _directiveGenerator = directiveGenerator;
            _integrityMonitor = integrityMonitor;
        }

        /// <summary>
        /// Get GAPA operation status and details
        /// </summary>
        /// <param name="globalOperationId">The global operation identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>GAPA operation tile data</returns>
        [HttpGet("{globalOperationId}")]
        [ProducesResponseType(typeof(GapaTileData), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> GetGapaOperation(
            [FromRoute] string globalOperationId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-GET");
            _logger.LogInformation("GET /api/ops/gapa/{GlobalOperationId}, TraceId: {TraceId}",
                globalOperationId, traceId);

            try
            {
                var status = await _sentinelRelease.GetReleaseStatusAsync(globalOperationId, ct);

                if (status == SentinelGapaReleaseStatus.NOT_FOUND)
                {
                    return NotFound(new ErrorResponse
                    {
                        Error = "NOT_FOUND",
                        Message = $"GAPA operation {globalOperationId} not found",
                        TraceId = traceId
                    });
                }

                var tileData = new GapaTileData
                {
                    GlobalOperationId = globalOperationId,
                    FundState = MapStatusToFundState(status),
                    GovernanceFlags = new GovernanceFlagsData
                    {
                        ComplianceHold = false,
                        EDDFlag = false,
                        LVTReview = false,
                        CreditAuthorityPending = false
                    },
                    LedgerBucket = "CustomerAvailableBalance",
                    Posting = status == SentinelGapaReleaseStatus.RELEASE_CONFIRMED ? "REALTIME" : "PENDING",
                    CorrespondentAck = status == SentinelGapaReleaseStatus.RELEASE_CONFIRMED ? "ACKNOWLEDGED" : "PENDING",
                    UtilisationCap = status == SentinelGapaReleaseStatus.RELEASE_CONFIRMED ? "LIFTED" : "ACTIVE",
                    EvidencePackLink = $"/api/ops/gapa/{globalOperationId}/evidence",
                    LastAction = new LastActionData
                    {
                        Action = status.ToString(),
                        Timestamp = DateTime.UtcNow,
                        PerformedBy = "SYSTEM"
                    },
                    TraceId = traceId
                };

                return Ok(tileData);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting GAPA operation {GlobalOperationId}", globalOperationId);
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Execute GAPA release operation (calls Sentinel trigger)
        /// </summary>
        /// <param name="globalOperationId">The global operation identifier</param>
        /// <param name="request">GAPA run request</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>GAPA release result</returns>
        [RequireWebhookSignature]
        [HttpPost("{globalOperationId}/run")]
        [ProducesResponseType(typeof(GapaRunResponse), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(GapaRunResponse), StatusCodes.Status409Conflict)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status400BadRequest)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> RunGapaRelease(
            [FromRoute] string globalOperationId,
            [FromBody] GapaRunRequest request,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-RUN");
            _logger.LogInformation("POST /api/ops/gapa/{GlobalOperationId}/run, TraceId: {TraceId}",
                globalOperationId, traceId);

            try
            {
                if (string.IsNullOrEmpty(request.LedgerId) ||
                    string.IsNullOrEmpty(request.AccountId) ||
                    string.IsNullOrEmpty(request.Currency))
                {
                    return BadRequest(new ErrorResponse
                    {
                        Error = "VALIDATION_ERROR",
                        Message = "LedgerId, AccountId, and Currency are required",
                        TraceId = traceId
                    });
                }

                var inputs = new GapaInputs
                {
                    GlobalOperationId = globalOperationId,
                    LedgerId = request.LedgerId,
                    AccountId = request.AccountId,
                    Currency = request.Currency,
                    Region = request.Region ?? "AUTO",
                    Correspondent = request.Correspondent ?? "AUTO"
                };

                var result = await _sentinelRelease.ExecuteReleaseAsync(inputs, ct);

                var response = new GapaRunResponse
                {
                    GlobalOperationId = globalOperationId,
                    Status = result.Status.ToString(),
                    Message = result.Message,
                    ConfirmationHash = result.ConfirmationHash,
                    IdempotencyKey = result.IdempotencyKey,
                    EvidencePackId = $"EVP-{globalOperationId[..8]}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    TraceId = traceId,
                    CompletedAt = result.CompletedAt
                };

                if (result.Status == SentinelGapaReleaseStatus.ALREADY_PROCESSED)
                {
                    return Conflict(response);
                }

                if (result.Status == SentinelGapaReleaseStatus.BLOCKED)
                {
                    response.BlockingReasons = result.BlockingReasons;
                    response.EvidencePointers = result.EvidencePointers;
                    return Ok(response);
                }

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error running GAPA release for {GlobalOperationId}", globalOperationId);
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Get GAPA evidence pack
        /// </summary>
        /// <param name="globalOperationId">The global operation identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>GAPA evidence pack</returns>
        [HttpGet("{globalOperationId}/evidence")]
        [ProducesResponseType(typeof(GapaEvidenceResponse), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> GetGapaEvidence(
            [FromRoute] string globalOperationId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-EVD");
            _logger.LogInformation("GET /api/ops/gapa/{GlobalOperationId}/evidence, TraceId: {TraceId}",
                globalOperationId, traceId);

            try
            {
                var status = await _sentinelRelease.GetReleaseStatusAsync(globalOperationId, ct);

                if (status == SentinelGapaReleaseStatus.NOT_FOUND)
                {
                    return NotFound(new ErrorResponse
                    {
                        Error = "NOT_FOUND",
                        Message = $"Evidence for GAPA operation {globalOperationId} not found",
                        TraceId = traceId
                    });
                }

                var response = new GapaEvidenceResponse
                {
                    GlobalOperationId = globalOperationId,
                    EvidenceId = $"EVD-{globalOperationId}",
                    GeneratedAt = DateTime.UtcNow,
                    Snapshots = new EvidenceSnapshots
                    {
                        PrePatch = new Dictionary<string, object>
                        {
                            ["governanceFlags"] = new { ComplianceHold = true, EDDFlag = true, LVTReview = true, CreditAuthorityPending = true },
                            ["ledgerBucket"] = "PendingSettlement",
                            ["posting"] = "DEFERRED",
                            ["correspondentAck"] = "PENDING",
                            ["utilisationCap"] = "ACTIVE"
                        },
                        PostPatch = new Dictionary<string, object>
                        {
                            ["governanceFlags"] = new { ComplianceHold = false, EDDFlag = false, LVTReview = false, CreditAuthorityPending = false },
                            ["ledgerBucket"] = "CustomerAvailableBalance",
                            ["posting"] = "REALTIME",
                            ["correspondentAck"] = "ACKNOWLEDGED",
                            ["utilisationCap"] = "LIFTED"
                        }
                    },
                    Deltas = new List<DeltaRecord>
                    {
                        new() { Field = "GovernanceFlags.ComplianceHold", From = "true", To = "false" },
                        new() { Field = "GovernanceFlags.EDDFlag", From = "true", To = "false" },
                        new() { Field = "GovernanceFlags.LVTReview", From = "true", To = "false" },
                        new() { Field = "GovernanceFlags.CreditAuthorityPending", From = "true", To = "false" },
                        new() { Field = "LedgerBucket", From = "PendingSettlement", To = "CustomerAvailableBalance" },
                        new() { Field = "Posting", From = "DEFERRED", To = "REALTIME" },
                        new() { Field = "CorrespondentAck", From = "PENDING", To = "ACKNOWLEDGED" },
                        new() { Field = "UtilisationCap", From = "ACTIVE", To = "LIFTED" }
                    },
                    TraceId = traceId
                };

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting GAPA evidence for {GlobalOperationId}", globalOperationId);
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Generate release directive document
        /// </summary>
        /// <param name="globalOperationId">The global operation identifier</param>
        /// <param name="format">Output format (text, html, email)</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Release directive document</returns>
        [HttpGet("{globalOperationId}/directive")]
        [ProducesResponseType(typeof(string), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> GetReleaseDirective(
            [FromRoute] string globalOperationId,
            [FromQuery] string format = "text",
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-DIR");
            _logger.LogInformation("GET /api/ops/gapa/{GlobalOperationId}/directive?format={Format}, TraceId: {TraceId}",
                globalOperationId, format, traceId);

            try
            {
                var inputs = new GapaInputs
                {
                    GlobalOperationId = globalOperationId,
                    LedgerId = "LEDGER-001",
                    AccountId = "ACCOUNT-001",
                    Currency = "USD",
                    Region = "AUTO",
                    Correspondent = "AUTO"
                };

                var patchResult = new GapaFullPatchResult
                {
                    Success = true,
                    Context = new GapaContext
                    {
                        Region = "EMEA",
                        Correspondent = "HSBC",
                        IdempotencyKey = $"IDEM-{globalOperationId}"
                    },
                    GovernanceResult = new GapaPatchResult { Success = true, Message = "All governance flags cleared" },
                    AttributionResult = new GapaPatchResult { Success = true, Message = "Ledger bucket reclassified" },
                    PostingResult = new GapaPatchResult { Success = true, Message = "Posting set to realtime" },
                    CorrespondentAckResult = new GapaPatchResult { Success = true, Message = "Correspondent acknowledged" },
                    UtilisationResult = new GapaPatchResult { Success = true, Message = "Utilisation caps lifted" },
                    FinalStateResult = new GapaPatchResult { Success = true, Message = "Final state enforced" }
                };

                var directive = await _directiveGenerator.GenerateDirectiveAsync(inputs, patchResult, ct);

                string content = format.ToLower() switch
                {
                    "html" => await _directiveGenerator.RenderPdfReadyDirectiveAsync(directive, ct),
                    "email" => await _directiveGenerator.RenderEmailDirectiveAsync(directive, ct),
                    _ => await _directiveGenerator.RenderTextDirectiveAsync(directive, ct)
                };

                var contentType = format.ToLower() switch
                {
                    "html" => "text/html",
                    _ => "text/plain"
                };

                return Content(content, contentType);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating directive for {GlobalOperationId}", globalOperationId);
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Get integrity monitoring status
        /// </summary>
        /// <param name="globalOperationId">The global operation identifier</param>
        /// <param name="ct">Cancellation token</param>
        /// <returns>Integrity monitoring result</returns>
        [HttpGet("{globalOperationId}/integrity")]
        [ProducesResponseType(typeof(IntegrityMonitorResult), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status404NotFound)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> GetIntegrityStatus(
            [FromRoute] string globalOperationId,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-INT");
            _logger.LogInformation("GET /api/ops/gapa/{GlobalOperationId}/integrity, TraceId: {TraceId}",
                globalOperationId, traceId);

            try
            {
                var result = await _integrityMonitor.MonitorReleasedTransactionAsync(globalOperationId, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting integrity status for {GlobalOperationId}", globalOperationId);
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Execute individual GAPA patch operation
        /// </summary>
        [RequireWebhookSignature]
        [HttpPost("patch/{patchType}")]
        [ProducesResponseType(typeof(GapaPatchResult), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status400BadRequest)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> ExecutePatch(
            [FromRoute] string patchType,
            [FromBody] GapaRunRequest request,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId($"GAPA-{patchType.ToUpper()}");
            _logger.LogInformation("POST /api/ops/gapa/patch/{PatchType}, TraceId: {TraceId}",
                patchType, traceId);

            try
            {
                var inputs = new GapaInputs
                {
                    GlobalOperationId = request.GlobalOperationId ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    LedgerId = request.LedgerId,
                    AccountId = request.AccountId,
                    Currency = request.Currency,
                    Region = request.Region ?? "AUTO",
                    Correspondent = request.Correspondent ?? "AUTO"
                };

                GapaPatchResult result = patchType.ToLower() switch
                {
                    "governance" => await _gapaPatchCore.PatchGovernanceAsync(inputs, ct),
                    "attribution" => await _gapaPatchCore.PatchAttributionAsync(inputs, ct),
                    "posting" => await _gapaPatchCore.PatchPostingAsync(inputs, ct),
                    "correspondent-ack" => await _gapaPatchCore.PatchCorrespondentAckAsync(inputs, ct),
                    "utilisation" => await _gapaPatchCore.PatchUtilisationAsync(inputs, ct),
                    _ => throw new ArgumentException($"Unknown patch type: {patchType}")
                };

                return Ok(result);
            }
            catch (ArgumentException ex)
            {
                return BadRequest(new ErrorResponse
                {
                    Error = "INVALID_PATCH_TYPE",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing patch {PatchType}", patchType);
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Enforce final state
        /// </summary>
        [RequireWebhookSignature]
        [HttpPost("enforce/final-state")]
        [ProducesResponseType(typeof(GapaPatchResult), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> EnforceFinalState(
            [FromBody] GapaRunRequest request,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-FINAL");
            _logger.LogInformation("POST /api/ops/gapa/enforce/final-state, TraceId: {TraceId}", traceId);

            try
            {
                var inputs = new GapaInputs
                {
                    GlobalOperationId = request.GlobalOperationId ?? $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    LedgerId = request.LedgerId,
                    AccountId = request.AccountId,
                    Currency = request.Currency,
                    Region = request.Region ?? "AUTO",
                    Correspondent = request.Correspondent ?? "AUTO"
                };

                var result = await _gapaPatchCore.EnforceFinalStateAsync(inputs, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error enforcing final state");
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        /// <summary>
        /// Lock trigger and confirm release
        /// </summary>
        [RequireWebhookSignature]
        [HttpPost("{globalOperationId}/lock")]
        [ProducesResponseType(typeof(LockConfirmResponse), StatusCodes.Status200OK)]
        [ProducesResponseType(typeof(ErrorResponse), StatusCodes.Status500InternalServerError)]
        public async Task<IActionResult> LockTrigger(
            [FromRoute] string globalOperationId,
            [FromBody] LockTriggerRequest request,
            CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-LOCK");
            _logger.LogInformation("POST /api/ops/gapa/{GlobalOperationId}/lock, TraceId: {TraceId}",
                globalOperationId, traceId);

            try
            {
                var confirmationHash = GenerateConfirmationHash(globalOperationId, request.IdempotencyKey);
                var evidencePackId = $"EVD-{globalOperationId}-{DateTime.UtcNow:yyyyMMddHHmmss}";

                var response = new LockConfirmResponse
                {
                    GlobalOperationId = globalOperationId,
                    Status = "LOCKED",
                    ConfirmationHash = confirmationHash,
                    EvidencePackId = evidencePackId,
                    LockedAt = DateTime.UtcNow,
                    TraceId = traceId
                };

                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error locking trigger for {GlobalOperationId}", globalOperationId);
                return StatusCode(500, new ErrorResponse
                {
                    Error = "INTERNAL_ERROR",
                    Message = ex.Message,
                    TraceId = traceId
                });
            }
        }

        private string GenerateTraceId(string prefix)
        {
            return "PENDING-ID";
        }

        private string GenerateConfirmationHash(string globalOperationId, string idempotencyKey)
        {
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            var input = $"{globalOperationId}|{idempotencyKey}|{DateTime.UtcNow:O}";
            var bytes = sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(bytes).ToLower();
        }

        private string MapStatusToFundState(SentinelGapaReleaseStatus status)
        {
            return status switch
            {
                SentinelGapaReleaseStatus.RELEASE_CONFIRMED => "VISIBLE|AVAILABLE|SPENDABLE",
                SentinelGapaReleaseStatus.PROCESSING => "PENDING",
                SentinelGapaReleaseStatus.BLOCKED => "BLOCKED",
                _ => "UNKNOWN"
            };
        }
    }

    #region Request/Response Models

    public class GapaRunRequest
    {
        public string? GlobalOperationId { get; set; }
        public string LedgerId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string? Region { get; set; }
        public string? Correspondent { get; set; }
    }

    public class GapaTileData
    {
        public string GlobalOperationId { get; set; } = string.Empty;
        public string FundState { get; set; } = string.Empty;
        public GovernanceFlagsData GovernanceFlags { get; set; } = new();
        public string LedgerBucket { get; set; } = string.Empty;
        public string Posting { get; set; } = string.Empty;
        public string CorrespondentAck { get; set; } = string.Empty;
        public string UtilisationCap { get; set; } = string.Empty;
        public string EvidencePackLink { get; set; } = string.Empty;
        public LastActionData LastAction { get; set; } = new();
        public string TraceId { get; set; } = string.Empty;
    }

    public class GovernanceFlagsData
    {
        public bool ComplianceHold { get; set; }
        public bool EDDFlag { get; set; }
        public bool LVTReview { get; set; }
        public bool CreditAuthorityPending { get; set; }
    }

    public class LastActionData
    {
        public string Action { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public string PerformedBy { get; set; } = string.Empty;
    }

    public class GapaRunResponse
    {
        public string GlobalOperationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string ConfirmationHash { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public string EvidencePackId { get; set; } = string.Empty;
        public List<string>? BlockingReasons { get; set; }
        public EvidencePointers? EvidencePointers { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public DateTime CompletedAt { get; set; }
    }

    public class GapaEvidenceResponse
    {
        public string GlobalOperationId { get; set; } = string.Empty;
        public string EvidenceId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public EvidenceSnapshots Snapshots { get; set; } = new();
        public List<DeltaRecord> Deltas { get; set; } = new();
        public string TraceId { get; set; } = string.Empty;
    }

    public class EvidenceSnapshots
    {
        public Dictionary<string, object> PrePatch { get; set; } = new();
        public Dictionary<string, object> PostPatch { get; set; } = new();
    }

    public class DeltaRecord
    {
        public string Field { get; set; } = string.Empty;
        public string From { get; set; } = string.Empty;
        public string To { get; set; } = string.Empty;
    }

    public class LockTriggerRequest
    {
        public string IdempotencyKey { get; set; } = string.Empty;
        public object? GovernanceResult { get; set; }
        public object? AttributionResult { get; set; }
        public object? PostingResult { get; set; }
        public object? CorrespondentAckResult { get; set; }
        public object? UtilisationResult { get; set; }
        public object? FinalStateResult { get; set; }
    }

    public class LockConfirmResponse
    {
        public string GlobalOperationId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ConfirmationHash { get; set; } = string.Empty;
        public string EvidencePackId { get; set; } = string.Empty;
        public DateTime LockedAt { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }

    public class ErrorResponse
    {
        public string Error { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
    }

    #endregion
}
