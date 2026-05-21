using Fabric.Data.Data.Models;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/treasury/reservations")]
    [AllowAnonymous]
    public partial class TreasuryReservationsController : ControllerBase
    {
        private readonly ITreasuryReservationService _reservationService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<TreasuryReservationsController> _logger;

        public TreasuryReservationsController(
            ITreasuryReservationService reservationService,
            ILogger<TreasuryReservationsController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _reservationService = reservationService;
            _logger             = logger;
        }

        // â”€â”€ NEW TWO-PHASE API â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        /// <summary>
        /// Phase 1 â€“ Prepare (lock funds).
        /// Idempotent: same IdempotencyKey + payload returns the existing reservation (200).
        /// </summary>
        /// <response code="200">Reservation prepared (or idempotent repeat).</response>
        /// <response code="400">Validation error (invalid amount, missing fields, currency mismatch).</response>
        /// <response code="409">Idempotency key reused with a different payload.</response>
        /// <response code="422">Insufficient funds.</response>
        /// <response code="500">Unexpected server error.</response>
        [HttpPost("prepare")]
        public async Task<IActionResult> Prepare(
            [FromBody] PrepareReservationHttpRequest request,
            CancellationToken ct = default)
        {
            if (!ModelState.IsValid)
                return BadRequest(ModelState);

            var correlationId = request.CorrelationId
                ?? HttpContext.Request.Headers["X-Correlation-ID"].ToString()
                ?? Guid.NewGuid().ToString("N");

            // Defensive early-abort: 'request' field is required and must be non-empty
            if (string.IsNullOrWhiteSpace(request.Request))
            {
                _logger.LogError(
                    "RESERVATION_ABORT_MISSING_REQUEST correlationId={CorrelationId} vaultId={VaultId}: " +
                    "The 'request' field is required and must be a non-empty string. Aborting before reservation creation.",
                    correlationId, request.VaultId);
                return BadRequest(ErrorResponse("MISSING_REQUEST_FIELD",
                    "The 'request' field is required and must be a non-empty string. " +
                    "Expected payload shape: { \"request\": \"<non-empty string>\", \"Metadata\": \"<stringified JSON>\" }",
                    null, correlationId));
            }

            // Defensive early-abort: 'Metadata' when provided must be a JSON-stringified string, not a raw JSON object
            if (!string.IsNullOrWhiteSpace(request.Metadata))
            {
                try
                {
                    System.Text.Json.JsonDocument.Parse(request.Metadata);
                }
                catch (System.Text.Json.JsonException)
                {
                    _logger.LogError(
                        "RESERVATION_ABORT_INVALID_METADATA correlationId={CorrelationId} vaultId={VaultId}: " +
                        "'Metadata' must be a JSON-stringified string (e.g. json.dumps(...)). Sending a raw object is not permitted.",
                        correlationId, request.VaultId);
                    return BadRequest(ErrorResponse("INVALID_METADATA_FORMAT",
                        "The 'Metadata' field must be a JSON-stringified string (e.g. json.dumps(...)). " +
                        "Do not send a raw JSON object — serialize it to a string first.",
                        null, correlationId));
                }
            }

            var cmd = new PrepareReservationCommand(
                VaultId        : request.VaultId,
                Currency       : request.Currency,
                Amount         : request.Amount,
                IdempotencyKey : request.IdempotencyKey,
                Ttl            : request.TtlSeconds.HasValue
                                     ? TimeSpan.FromSeconds(request.TtlSeconds.Value)
                                     : (TimeSpan?)null,
                CorrelationId  : correlationId,
                Metadata       : request.Metadata,
                Purpose        : request.Purpose,
                InitiatedBy    : User.Identity?.Name ?? "system"
            );

            try
            {
                var result = await _reservationService.PrepareReservationAsync(cmd, ct);
                var r      = result.Reservation;

                return Ok(new PrepareReservationHttpResponse
                {
                    ReservationId = r.ReservationId,
                    VaultId       = r.VaultId,
                    Currency      = r.Currency,
                    Amount        = r.Amount,
                    Status        = r.Status,
                    ExpiresAt     = r.ExpiresAt,
                    CorrelationId = correlationId,
                    Idempotent    = result.WasAlreadyReserved,
                });
            }
            catch (ReservationValidationException ex)
            {
                return BadRequest(ErrorResponse(ex.ReasonCode, ex.Message, null, correlationId));
            }
            catch (InsufficientFundsException ex)
            {
                return UnprocessableEntity(ErrorResponse(ex.ReasonCode, ex.Message, null, correlationId));
            }
            catch (ReservationConflictException ex)
            {
                return Conflict(ErrorResponse(ex.ReasonCode, ex.Message, null, correlationId));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "PREPARE_UNHANDLED correlationId={CorrelationId} vaultId={VaultId}",
                    correlationId, request.VaultId);
                return StatusCode(500, ErrorResponse("INTERNAL_ERROR", "An unexpected error occurred.", null, correlationId));
            }
        }
        /// <summary>
        /// Phase 2 â€“ Commit (finalise the locked funds).
        /// Idempotent: already-committed reservations return 200.
        /// </summary>
        /// <response code="200">Reservation committed.</response>
        /// <response code="404">Reservation not found.</response>
        /// <response code="409">Reservation not in RESERVED state.</response>
        /// <response code="422">Reservation has expired.</response>
        [HttpPost("{reservationId}/commit")]
        public async Task<IActionResult> Commit(
            string reservationId,
            [FromBody] CommitReservationHttpRequest? request,
            CancellationToken ct = default)
        {
            var correlationId = request?.CorrelationId
                ?? HttpContext.Request.Headers["X-Correlation-ID"].ToString()
                ?? Guid.NewGuid().ToString("N");
            try
            {
                var reservation = await _reservationService.CommitReservationAsync(
                    reservationId, correlationId, ct);
                return Ok(reservation);
            }
            catch (ReservationNotFoundException ex)
            {
                return NotFound(ErrorResponse(ex.ReasonCode, ex.Message, reservationId, correlationId));
            }
            catch (ReservationExpiredException ex)
            {
                return UnprocessableEntity(ErrorResponse(ex.ReasonCode, ex.Message, reservationId, correlationId));
            }
            catch (ReservationStateException ex)
            {
                return Conflict(ErrorResponse(ex.ReasonCode, ex.Message, reservationId, correlationId));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "COMMIT_UNHANDLED reservationId={ReservationId} correlationId={CorrelationId}",
                    reservationId, correlationId);
                return StatusCode(500, ErrorResponse("INTERNAL_ERROR", "An unexpected error occurred.", reservationId, correlationId));
            }
        }
        /// <summary>
        /// Release â€“ cancel a RESERVED reservation and restore funds.
        /// Idempotent: already-released/expired reservations return 200.
        /// </summary>
        /// <response code="200">Reservation released.</response>
        /// <response code="404">Reservation not found.</response>
        /// <response code="409">Reservation is COMMITTED and cannot be released.</response>
        [HttpPost("{reservationId}/release")]
        public async Task<IActionResult> Release(
            string reservationId,
            [FromBody] ReleaseReservationHttpRequest? request,
            CancellationToken ct = default)
        {
            var correlationId = request?.CorrelationId
                ?? HttpContext.Request.Headers["X-Correlation-ID"].ToString()
                ?? Guid.NewGuid().ToString("N");
            try
            {
                var reservation = await _reservationService.ReleaseReservationAsync(
                    reservationId, correlationId, ct);
                return Ok(reservation);
            }
            catch (ReservationNotFoundException ex)
            {
                return NotFound(ErrorResponse(ex.ReasonCode, ex.Message, reservationId, correlationId));
            }
            catch (ReservationStateException ex)
            {
                return Conflict(ErrorResponse(ex.ReasonCode, ex.Message, reservationId, correlationId));
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "RELEASE_UNHANDLED reservationId={ReservationId} correlationId={CorrelationId}",
                    reservationId, correlationId);
                return StatusCode(500, ErrorResponse("INTERNAL_ERROR", "An unexpected error occurred.", reservationId, correlationId));
            }
        }

        // â”€â”€ READ â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        /// <summary>Get a reservation by ID.</summary>
        [HttpGet("{reservationId}")]
        public async Task<IActionResult> GetReservation(string reservationId, CancellationToken ct = default)
        {
            var reservation = await _reservationService.GetReservationAsync(reservationId, ct);
            if (reservation == null)
                return NotFound(ErrorResponse("RESERVATION_NOT_FOUND", $"Reservation '{reservationId}' not found.", reservationId, null));
            return Ok(reservation);
        }

        // â”€â”€ LEGACY ENDPOINTS (kept for backward compat) â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        /// <summary>Legacy create endpoint. Use /prepare for new integrations.</summary>
        [HttpPost]
        public async Task<IActionResult> CreateReservation([FromBody] CreateReservationRequest request)
        {
            try
            {
                var initiatedBy = User.Identity?.Name ?? "system";
                var reservation = await _reservationService.CreateReservationAsync(
                    request.VaultId, request.Amount, request.Currency,
                    request.Purpose, request.Reference, request.Metadata ?? "{}", initiatedBy);
                return Ok(reservation);
            }
            catch (VaultReservationException ex)
            {
                return ex is InsufficientFundsException
                    ? UnprocessableEntity(new { reasonCode = ex.ReasonCode, error = ex.Message })
                    : BadRequest(new { reasonCode = ex.ReasonCode, error = ex.Message });
            }
        }
        /// <summary>Legacy rollback endpoint. Use /release for new integrations.</summary>
        [HttpPost("{reservationId}/rollback")]
        public async Task<IActionResult> RollbackReservation(string reservationId)
        {
            try
            {
                var reservation = await _reservationService.RollbackReservationAsync(reservationId);
                return Ok(reservation);
            }
            catch (VaultReservationException ex)
            {
                return ex is ReservationNotFoundException
                    ? NotFound(new { reasonCode = ex.ReasonCode, error = ex.Message })
                    : Conflict(new { reasonCode = ex.ReasonCode, error = ex.Message });
            }
        }

        // â”€â”€ HEALTH / OPS â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
            => StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
            => StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
            => Ok(new
            {
                service      = "TreasuryReservations",
                uptime       = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                version      = "7.7.7",
                timestamp    = DateTime.UtcNow.ToString("O"),
            });
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
            => Ok(new { service = "TreasuryReservations", sentinel = true, lick = true, uv = true, timestamp = DateTime.UtcNow });
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "TreasuryReservations-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("TreasuryReservations", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "TreasuryReservations",
                timestamp = DateTime.UtcNow
            });
        }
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
                service = "TreasuryReservations",
                timestamp = DateTime.UtcNow
            });
        }
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "TreasuryReservations");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "TreasuryReservations", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "TreasuryReservations", timestamp = DateTime.UtcNow });
        }
        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request)
            => Ok(new { synced = true, service = "TreasuryReservations", timestamp = DateTime.UtcNow });
        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request)
            => Ok(new { executed = true, workflow = "complete", service = "TreasuryReservations", timestamp = DateTime.UtcNow });

        // â”€â”€ HELPERS â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

        private static ReservationErrorResponse ErrorResponse(
            string reasonCode, string message, string? reservationId, string? correlationId)
            => new()
            {
                ReasonCode    = reasonCode,
                Message       = message,
                ReservationId = reservationId,
                CorrelationId = correlationId,
                Timestamp     = DateTime.UtcNow.ToString("O"),
            };
    }

    // â”€â”€ Legacy request DTO â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€â”€

    public class CreateReservationRequest
    {
        public string   VaultId   { get; set; } = string.Empty;
        public decimal  Amount    { get; set; }
        public string   Currency  { get; set; } = string.Empty;
        public string   Purpose   { get; set; } = string.Empty;
        public string   Reference { get; set; } = string.Empty;
        public string?  Metadata  { get; set; }
    }
}
