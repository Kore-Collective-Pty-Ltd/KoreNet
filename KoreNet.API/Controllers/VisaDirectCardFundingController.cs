using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using KoreNet.API.Handlers;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using global::Common.Fabric.ULL;
using KoreNet.API.Messaging;
using KoreCardGateway.Module.Services;
using KoreCardGateway.Module.Models;
using RouterSvc = KoreRouter.Module.Services;
using LedgerSvc = KoreLedger.Module.Services;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using System.Security.Cryptography;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Visa Direct Card Funding Controller with comprehensive LICK/UV authentication.
    /// Supports all LICK variants: any, uv, omni-view, omega-celestial, omega-ultra-prime-infinity++, omega-celestial-sovereign0.
    /// Integrated with Universal Visibility (UV) and OmniVision for complete transaction traceability.
    /// </summary>
    [ApiController]
    [Route("api")]
    [Authorize] // LICK authentication is used instead of JWT for card network operations
    public partial class VisaDirectCardFundingController : ControllerBase
    {
        private readonly IVaultHandler _vaultHandler;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IEventPublisher _eventPublisher;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<VisaDirectCardFundingController> _logger;
        private readonly IULLComplianceBroadcastService _ullBroadcastService;
        private readonly ICardNetworkService _visaDirectService;
        private readonly RouterSvc.IKoreRouterService _routerService;
        private readonly IEscrowEngineService _escrowService;
        private readonly LedgerSvc.IKoreLedgerService _ledgerService;
        private readonly ICardNetworkLickAuthenticationService? _lickAuthService;
        private readonly ICardsOrchestrationService _cardsOrchestrationService;

        public VisaDirectCardFundingController(
            IVaultHandler vaultHandler,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IEventPublisher eventPublisher,
            IULLComplianceBroadcastService ullBroadcastService,
            ICardNetworkService visaDirectService,
            RouterSvc.IKoreRouterService routerService,
            IEscrowEngineService escrowService,
            LedgerSvc.IKoreLedgerService ledgerService,
            ILogger<VisaDirectCardFundingController> logger,
            ICardsOrchestrationService cardsOrchestrationService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            ICardNetworkLickAuthenticationService? lickAuthService = null)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _vaultHandler = vaultHandler;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _eventPublisher = eventPublisher;
            _ullBroadcastService = ullBroadcastService;
            _visaDirectService = visaDirectService;
            _routerService = routerService;
            _escrowService = escrowService;
            _ledgerService = ledgerService;
            _logger = logger;
            _lickAuthService = lickAuthService;
            _cardsOrchestrationService = cardsOrchestrationService;
        }

        /// <summary>
        /// Validates LICK authentication from request headers.
        /// Supports all LICK variants: any, uv, omni-view, omega-celestial, omega-ultra-prime-infinity++, omega-celestial-sovereign0.
        /// </summary>
        private async Task<(bool IsValid, string? Error)> ValidateLickAuthenticationAsync(string operation)
        {
            // Extract LICK headers
            var lickTs = Request.Headers["x-lick-ts"].FirstOrDefault();
            var lickSig = Request.Headers["x-lick-sig"].FirstOrDefault();
            var lickVariant = Request.Headers["x-lick-variant"].FirstOrDefault();
            var sentinelTrace = Request.Headers["x-sentinel-trace"].FirstOrDefault();

            // Log LICK authentication attempt
            _logger.LogInformation("LICK authentication for {Operation}: ts={Timestamp}, variant={Variant}, trace={Trace}",
                operation, lickTs, lickVariant ?? "any", sentinelTrace);

            // Validate LICK signature when headers are present; fail-closed if absent
            if (!string.IsNullOrEmpty(lickSig) && !string.IsNullOrEmpty(lickTs))
            {
                bool signatureValid = false;
                if (_lickAuthService != null)
                {
                    // Reconstruct the payload being signed (timestamp + variant)
                    var verifyPayload = $"{lickTs}:{lickVariant ?? "any"}:{operation}";
                    signatureValid = await _lickAuthService.ValidateLickSignatureAsync(
                        verifyPayload,
                        lickSig,
                        KoreCardGateway.Module.Services.CardNetworkLickLevel.Any);
                }

                if (!signatureValid)
                {
                    _logger.LogWarning("LICK signature validation failed for {Operation}: ts={Timestamp}", operation, lickTs);
                    return (false, "LICK signature validation failed");
                }

                await _auditTrail.LogAsync("LickAuthenticationValidated", new
                {
                    operation,
                    timestamp = lickTs,
                    variant = lickVariant ?? "any",
                    sentinelTrace,
                    uvEnabled = Request.Headers["X-UV-Enabled"].FirstOrDefault() == "true",
                    omniViewEnabled = Request.Headers["X-OmniVision-Enabled"].FirstOrDefault() == "true",
                    omegaCelestialEnabled = Request.Headers["X-Omega-Celestial-Enabled"].FirstOrDefault() == "true",
                    omegaUltraPrimeEnabled = Request.Headers["X-Omega-Ultra-Prime-Enabled"].FirstOrDefault() == "true"
                });

                return (true, null);
            }

            // No LICK headers present — reject (fail-closed)
            _logger.LogWarning("LICK authentication required but no headers provided for {Operation}", operation);
            return (false, "LICK authentication required: x-lick-sig and x-lick-ts headers must be present");
        }

        /// <summary>
        /// Generates LICK authentication headers for outbound requests.
        /// </summary>
        private async Task<Dictionary<string, string>> GenerateLickHeadersForOutboundAsync(string payload, string operation)
        {
            if (_lickAuthService != null)
            {
                var headers = await _lickAuthService.GenerateAllLickHeadersAsync(payload, operation, "visa-direct");
                return headers.ToDictionary();
            }

            // Fallback if LICK service not available
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            return new Dictionary<string, string>
            {
                ["x-lick-ts"] = timestamp,
                ["x-lick-variant"] = "any,uv,omni-view,omega-celestial,omega-ultra-prime-infinity++,omega-celestial-sovereign0",
                ["x-sentinel-trace"] = Guid.NewGuid().ToString(),
                ["x-krpt-route"] = $"visa-direct-{operation.ToLower()}",
                ["idempotency_key"] = Guid.NewGuid().ToString(),
                ["audit_tags"] = "lick:any,lick:uv,lick:omni-view,lick:omega-celestial,lick:omega-ultra-prime-infinity++,lick:omega-celestial-sovereign0,domain:card-network,flow:visa-direct",
                ["X-UV-Enabled"] = "true",
                ["X-OmniVision-Enabled"] = "true",
                ["X-Omega-Celestial-Enabled"] = "true",
                ["X-Omega-Ultra-Prime-Enabled"] = "true"
            };
        }
        private static string MaskCard(string? cardNumber)
        {
            if (string.IsNullOrWhiteSpace(cardNumber)) return "****";
            var trimmed = cardNumber.Trim();
            return trimmed.Length <= 4 ? "****" : $"****{trimmed[^4..]}";
        }

        /// <summary>
        /// Initiate Orchestration.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/initiate")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> InitiateOrchestration([FromBody] OrchestratorInitiateRequest request)
        {
            try
            {
                _logger.LogInformation("Initiating orchestration {OrchestrationId} for workflow {WorkflowType}",
                    request.OrchestrationId, request.WorkflowType);

                var orchestrationId = request.OrchestrationId ?? _koreIdService.GenerateTransactionKoreId();
                var koreId = request.KoreId ?? _koreIdService.GenerateTransactionKoreId();

                if (string.IsNullOrWhiteSpace(request.SourceVault)
                    || string.IsNullOrWhiteSpace(request.TargetCard)
                    || request.Amount <= 0)
                {
                    return BadRequest(new
                    {
                        success = false,
                        status = "VALIDATION_FAILED",
                        orchestrationId,
                        koreId,
                        error = "SourceVault, TargetCard and a positive Amount are required to initiate card-funding orchestration."
                    });
                }

                var workflow = (request.WorkflowType ?? string.Empty).Trim().ToLowerInvariant();
                CardOperationResult orchestrationResult;
                try
                {
                    if (workflow.Contains("fund"))
                    {
                        orchestrationResult = await _cardsOrchestrationService.OrchestrateCardFundingAsync(
                            request.TargetCard.Trim(), request.SourceVault.Trim(), request.Amount);
                    }
                    else if (workflow.Contains("activat"))
                    {
                        orchestrationResult = await _cardsOrchestrationService.OrchestrateCardActivationAsync(
                            request.TargetCard.Trim(), request.SourceVault.Trim());
                    }
                    else
                    {
                        return BadRequest(new
                        {
                            success = false,
                            status = "UNSUPPORTED_WORKFLOW",
                            orchestrationId,
                            koreId,
                            error = "WorkflowType must identify a card funding or card activation orchestration (e.g. 'card_funding', 'card_activation')."
                        });
                    }
                }
                catch (Exception orchEx)
                {
                    _logger.LogError(orchEx, "Card orchestration engine threw for {OrchestrationId}", orchestrationId);
                    return StatusCode(503, new
                    {
                        success = false,
                        status = "UNAVAILABLE",
                        orchestrationId,
                        koreId,
                        error = $"Card orchestration could not be dispatched: {orchEx.Message}",
                        timestamp = DateTime.UtcNow
                    });
                }

                await _auditTrail.LogAsync("OrchestrationInitiated", new
                {
                    orchestrationId,
                    koreId,
                    workflowType = request.WorkflowType,
                    sourceVault = request.SourceVault,
                    targetCard = MaskCard(request.TargetCard),
                    amount = request.Amount,
                    currency = request.Currency,
                    productionMode = request.ProductionMode,
                    orchestrationSuccess = orchestrationResult.Success,
                    orchestrationTransactionId = orchestrationResult.TransactionId,
                    timestamp = DateTime.UtcNow
                });

                if (!orchestrationResult.Success)
                {
                    return StatusCode(502, new
                    {
                        success = false,
                        status = "ORCHESTRATION_FAILED",
                        orchestrationId,
                        koreId,
                        workflowType = request.WorkflowType,
                        error = orchestrationResult.Message ?? "Card orchestration reported failure.",
                        timestamp = DateTime.UtcNow
                    });
                }

                return Accepted(new
                {
                    success = true,
                    status = "INITIATED",
                    orchestrationId,
                    koreId,
                    workflowType = request.WorkflowType,
                    transactionId = orchestrationResult.TransactionId,
                    cardId = orchestrationResult.CardId,
                    message = orchestrationResult.Message,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate orchestration");
                return StatusCode(500, new { error = "Orchestration initiation failed", message = ex.Message });
            }
        }
        /// <summary>
        /// Lock Escrow.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escrow/lock")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> LockEscrow([FromBody] EscrowLockRequest request)
        {
            try
            {
                _logger.LogInformation("Locking escrow {EscrowId} for vault {VaultId} amount {Amount} {Currency}",
                    request.EscrowId, request.VaultId, request.Amount, request.Currency);

                var balance = await _vaultHandler.GetBalanceAsync(request.VaultId);
                if ((decimal)balance < request.Amount)
                {
                    return BadRequest(new { error = "Insufficient vault balance", available = balance, requested = request.Amount });
                }

                var escrowCreationRequest = new EscrowCreationRequest
                {
                    VaultId = request.VaultId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Purpose = $"Card funding escrow - {request.LockType}",
                    ExpiryDate = DateTime.UtcNow.AddHours(24),
                    ReleaseConditions = new List<global::Common.Fabric.Models.EscrowCondition>
                    {
                        new global::Common.Fabric.Models.EscrowCondition
                        {
                            Type = "visa_direct_confirmation",
                            Description = "Visa Direct transaction must be confirmed",
                            IsRequired = true
                        }
                    },
                    Metadata = new Dictionary<string, object>
                    {
                        ["lockType"] = request.LockType,
                        ["koreId"] = request.KoreId ?? string.Empty
                    }
                };

                var escrowResult = await _escrowService.CreateEscrowAsync(escrowCreationRequest);

                if (!escrowResult.Success)
                {
                    return StatusCode(500, new { error = "Failed to create escrow", errors = escrowResult.Errors });
                }

                await _auditTrail.LogAsync("EscrowLocked", new
                {
                    escrowId = escrowResult.EscrowId,
                    vaultId = request.VaultId,
                    amount = request.Amount,
                    currency = request.Currency,
                    lockType = request.LockType,
                    koreId = request.KoreId,
                    timestamp = DateTime.UtcNow
                });

                await _eventPublisher.PublishAsync("Escrow.Locked", new
                {
                    escrowId = escrowResult.EscrowId,
                    vaultId = request.VaultId,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    escrowId = escrowResult.EscrowId,
                    vaultId = request.VaultId,
                    lockedAmount = $"{request.Amount} {request.Currency}",
                    status = "locked",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to lock escrow");
                return StatusCode(500, new { error = "Escrow lock failed", message = ex.Message });
            }
        }
        /// <summary>
        /// Calculate Route.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("router/calculate")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> CalculateRoute([FromBody] RouterCalculateRequest request)
        {
            try
            {
                _logger.LogInformation("Calculating route {RouteId} from {SourceType}:{SourceId} to {DestType}:{DestNetwork}",
                    request.RouteId, request.Source?.Type, request.Source?.Id, request.Destination?.Type, request.Destination?.Network);

                var routeId = request.RouteId ?? $"ROUTE-{_koreIdService.GenerateTransactionKoreId()}";

                var routerRequest = new RouterSvc.ServiceRequest(
                    "calculate_route",
                    new Dictionary<string, object>
                    {
                        ["routeId"] = routeId,
                        ["source"] = request.Source ?? new RouteSource(),
                        ["destination"] = request.Destination ?? new RouteDestination(),
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["priority"] = request.Priority,
                        ["koreId"] = request.KoreId ?? string.Empty
                    }
                );

                var routerResult = await _routerService.ProcessAsync(routerRequest);

                await _auditTrail.LogAsync("RouteCalculated", new
                {
                    routeId,
                    source = request.Source,
                    destination = request.Destination,
                    amount = request.Amount,
                    currency = request.Currency,
                    priority = request.Priority,
                    koreId = request.KoreId,
                    routerSuccess = routerResult.Success,
                    timestamp = DateTime.UtcNow
                });

                // Report only what the router actually returned — no canned
                // route, fee or confidence. Absent router data stays null.
                var optimalRoute = routerResult.Data != null
                    && routerResult.Data.TryGetValue("optimalRoute", out var routeValue)
                        ? routeValue?.ToString()
                        : null;
                decimal? estimatedFee = routerResult.Data != null
                    && routerResult.Data.TryGetValue("estimatedFee", out var feeValue)
                    && feeValue != null
                    && decimal.TryParse(feeValue.ToString(), out var parsedFee)
                        ? parsedFee
                        : (decimal?)null;
                int? confidence = routerResult.Data != null
                    && routerResult.Data.TryGetValue("confidence", out var confValue)
                    && confValue != null
                    && int.TryParse(confValue.ToString(), out var parsedConf)
                        ? parsedConf
                        : (int?)null;
                var alternativeRoutes = routerResult.Data != null
                    && routerResult.Data.TryGetValue("alternativeRoutes", out var altValue)
                    && altValue is System.Collections.IEnumerable altEnumerable
                        ? altEnumerable.Cast<object>().Select(v => v?.ToString() ?? string.Empty).ToArray()
                        : Array.Empty<string>();

                return Ok(new
                {
                    success = routerResult.Success,
                    status = routerResult.Success ? "ROUTED" : "ROUTE_UNAVAILABLE",
                    routeId,
                    optimalRoute,
                    estimatedTime = (string?)null,
                    estimatedFee,
                    confidence,
                    alternativeRoutes,
                    routerError = routerResult.ErrorMessage,
                    routerData = routerResult.Data,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to calculate route");
                return StatusCode(500, new { error = "Route calculation failed", message = ex.Message });
            }
        }
        /// <summary>
        /// Push Funds.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("card-gateway/visa-direct/push")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> PushFunds([FromBody] VisaDirectPushRequest request)
        {
            try
            {
                _logger.LogInformation("Processing Visa Direct push funds for transaction {TransactionId} card {CardLast4} amount {Amount} {Currency}",
                    request.TransactionId, MaskCard(request.CardNumber), request.Amount, request.Currency);

                var visaRequest = new KoreCardGateway.Module.Models.CardNetworkRequest
                {
                    TransactionId = request.TransactionId,
                    CardNumber = request.CardNumber ?? string.Empty,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Type = TransactionType.Authorization,
                    Metadata = new Dictionary<string, string>
                    {
                        ["koreId"] = request.KoreId ?? string.Empty,
                        ["uetr"] = request.Uetr ?? string.Empty,
                        ["reference"] = request.Reference ?? string.Empty,
                        ["transactionType"] = request.TransactionType,
                        ["vaultId"] = request.Metadata?.GetValueOrDefault("vaultId") ?? string.Empty
                    }
                };

                var visaResponse = await _visaDirectService.AuthorizeAsync(visaRequest);

                if (!visaResponse.Success)
                {
                    _logger.LogWarning("Visa Direct push funds failed for transaction {TransactionId}: {Message}",
                        request.TransactionId, visaResponse.Message);
                    return BadRequest(new
                    {
                        success = false,
                        transactionId = request.TransactionId,
                        error = "Visa Direct transaction failed",
                        message = visaResponse.Message,
                        status = visaResponse.Status
                    });
                }

                var vaultId = request.Metadata?.GetValueOrDefault("vaultId") ?? string.Empty;
                if (!string.IsNullOrEmpty(vaultId))
                {
                    await _vaultHandler.UpdateBalanceAsync(vaultId, -(double)request.Amount);
                }

                await _auditTrail.LogAsync("VisaDirectPushFunds", new
                {
                    transactionId = request.TransactionId,
                    cardNumber = MaskCard(request.CardNumber),
                    amount = request.Amount,
                    currency = request.Currency,
                    transactionType = request.TransactionType,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    visaSuccess = visaResponse.Success,
                    actionCode = visaResponse.Metadata.GetValueOrDefault("actionCode"),
                    networkTransactionId = visaResponse.NetworkTransactionId,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    transactionId = request.TransactionId,
                    actionCode = visaResponse.Metadata.GetValueOrDefault("actionCode"),
                    approvalCode = visaResponse.AuthorizationCode,
                    networkTransactionId = visaResponse.NetworkTransactionId,
                    status = visaResponse.Status,
                    message = visaResponse.Message,
                    processedAmount = visaResponse.ProcessedAmount,
                    processedAt = visaResponse.ProcessedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process Visa Direct push funds");
                return StatusCode(500, new { error = "Visa Direct push failed", message = ex.Message });
            }
        }
        /// <summary>
        /// Release Escrow.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("escrow/release")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> ReleaseEscrow([FromBody] EscrowReleaseRequest request)
        {
            try
            {
                _logger.LogInformation("Releasing escrow {EscrowId} reason {ReleaseReason}",
                    request.EscrowId, request.ReleaseReason);

                var releaseRequest = new global::Common.Fabric.Models.EscrowReleaseRequest
                {
                    EscrowId = request.EscrowId,
                    ReleaseType = "visa_direct_confirmed",
                    Reason = request.ReleaseReason,
                    AuthorizedSigners = new List<string>()
                };

                var releaseResult = await _escrowService.ReleaseEscrowAsync(releaseRequest);

                if (!releaseResult.Success)
                {
                    return StatusCode(500, new { error = "Failed to release escrow", errors = releaseResult.Errors });
                }

                await _auditTrail.LogAsync("EscrowReleased", new
                {
                    escrowId = request.EscrowId,
                    releaseReason = request.ReleaseReason,
                    visaDirectTxnId = request.VisaDirectTxnId,
                    koreId = request.KoreId,
                    releasedAmount = releaseResult.ReleasedAmount,
                    transactionId = releaseResult.TransactionId,
                    timestamp = DateTime.UtcNow
                });

                await _eventPublisher.PublishAsync("Escrow.Released", new
                {
                    escrowId = request.EscrowId,
                    releaseReason = request.ReleaseReason,
                    transactionId = releaseResult.TransactionId,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    escrowId = request.EscrowId,
                    status = "released",
                    releaseReason = request.ReleaseReason,
                    transactionId = releaseResult.TransactionId,
                    releasedAmount = releaseResult.ReleasedAmount,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to release escrow");
                return StatusCode(500, new { error = "Escrow release failed", message = ex.Message });
            }
        }
        /// <summary>
        /// Sync Master Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("vault/master-sync")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> SyncMasterVault([FromBody] VisaDirectMasterVaultSyncRequest request)
        {
            try
            {
                _logger.LogInformation("Syncing master vault for transaction {TransactionId} vault {SourceVaultId}",
                    request.TransactionId, request.SourceVaultId);

                await _auditTrail.LogAsync("MasterVaultSync", new
                {
                    sourceVaultId = request.SourceVaultId,
                    masterVaultId = request.MasterVaultId,
                    syncType = request.SyncType,
                    transactionId = request.TransactionId,
                    amount = request.Amount,
                    currency = request.Currency,
                    broadcastTargets = request.BroadcastTargets,
                    koreId = request.KoreId,
                    timestamp = DateTime.UtcNow
                });

                await _eventPublisher.PublishAsync("MasterVault.SyncRequested", new
                {
                    sourceVaultId = request.SourceVaultId,
                    masterVaultId = request.MasterVaultId,
                    transactionId = request.TransactionId,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                // Truthful: this endpoint only publishes a sync-requested event;
                // no master-vault sync is performed here, so it must not claim
                // "synced"/"completed".
                return Ok(new
                {
                    success = true,
                    status = "REQUESTED",
                    syncStatus = "PENDING",
                    syncRequestPublished = true,
                    broadcastTargets = string.Join(", ", request.BroadcastTargets ?? new string[0]),
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync master vault");
                return StatusCode(500, new { error = "Master vault sync failed", message = ex.Message });
            }
        }
        /// <summary>
        /// Broadcast ULL.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("visa-direct/ull/broadcast")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> BroadcastULL([FromBody] ULLBroadcastRequest request)
        {
            try
            {
                _logger.LogInformation("Broadcasting to ULL for transaction {TransactionId} type {TransactionType}",
                    request.TransactionId, request.TransactionType);

                var broadcastResult = await _ullBroadcastService.BroadcastComplianceStatusAsync(
                    request.TransactionId ?? string.Empty
                );

                var broadcastId = $"ULL-{_koreIdService.GenerateTransactionKoreId()}";

                await _auditTrail.LogAsync("ULLBroadcast", new
                {
                    broadcastId,
                    transactionId = request.TransactionId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    trn = request.Trn,
                    transactionType = request.TransactionType,
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceVault = request.SourceVault,
                    targetCard = request.TargetCard,
                    status = request.Status,
                    broadcastTargets = request.BroadcastTargets,
                    complianceBroadcastId = broadcastResult.BroadcastId,
                    timestamp = DateTime.UtcNow
                });

                await _eventPublisher.PublishAsync("ULL.BroadcastRequested", new
                {
                    broadcastId,
                    transactionId = request.TransactionId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    transactionType = request.TransactionType,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new
                {
                    success = true,
                    broadcastId,
                    ullBroadcastId = broadcastResult.BroadcastId,
                    // Report the real broadcast state; never claim "broadcast"
                    // when the ULL service did not confirm one.
                    status = string.IsNullOrWhiteSpace(broadcastResult.BroadcastStatus)
                        ? "REQUESTED"
                        : broadcastResult.BroadcastStatus,
                    targets = request.BroadcastTargets,
                    broadcastStatus = broadcastResult.BroadcastStatus,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast to ULL");
                return StatusCode(500, new { error = "ULL broadcast failed", message = ex.Message });
            }
        }
        /// <summary>
        /// Sync BALKC Ledger.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("balkc/ledger/sync")]
        [ProducesResponseType(200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> SyncBALKCLedger([FromBody] BALKCLedgerSyncRequest request)
        {
            try
            {
                _logger.LogInformation("Syncing BALKC ledger for transaction {TransactionId} type {LedgerType}",
                    request.TransactionId, request.LedgerType);

                var ledgerRequest = new LedgerSvc.ServiceRequest(
                    "sync_balkc_ledger",
                    new Dictionary<string, object>
                    {
                        ["transactionId"] = request.TransactionId,
                        ["koreId"] = request.KoreId ?? string.Empty,
                        ["ledgerType"] = request.LedgerType,
                        ["debitAccount"] = request.DebitAccount,
                        ["creditAccount"] = request.CreditAccount,
                        ["amount"] = request.Amount,
                        ["currency"] = request.Currency,
                        ["timestamp"] = request.Timestamp
                    }
                );

                var ledgerResult = await _ledgerService.ProcessAsync(ledgerRequest);

                var ledgerEntryId = ledgerResult.Data.GetValueOrDefault("ledgerEntryId")?.ToString()
                    ?? $"BALKC-{_koreIdService.GenerateTransactionKoreId()}";

                await _auditTrail.LogAsync("BALKCLedgerSync", new
                {
                    ledgerEntryId,
                    transactionId = request.TransactionId,
                    koreId = request.KoreId,
                    ledgerType = request.LedgerType,
                    debitAccount = request.DebitAccount,
                    creditAccount = request.CreditAccount,
                    amount = request.Amount,
                    currency = request.Currency,
                    ledgerSuccess = ledgerResult.Success,
                    timestamp = request.Timestamp
                });

                await _eventPublisher.PublishAsync("BALKC.LedgerSyncRequested", new
                {
                    ledgerEntryId,
                    transactionId = request.TransactionId,
                    koreId = request.KoreId,
                    ledgerType = request.LedgerType,
                    debitAccount = request.DebitAccount,
                    creditAccount = request.CreditAccount,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                if (!ledgerResult.Success)
                {
                    return StatusCode(502, new
                    {
                        success = false,
                        status = "LEDGER_SYNC_FAILED",
                        error = string.IsNullOrWhiteSpace(ledgerResult.Message)
                            ? "BALKC ledger sync was rejected by the ledger service."
                            : ledgerResult.Message,
                        ledgerData = ledgerResult.Data,
                        timestamp = DateTime.UtcNow
                    });
                }

                return Ok(new
                {
                    success = true,
                    ledgerEntry = ledgerEntryId,
                    ledgerEntryId,
                    status = "synced",
                    ledgerData = ledgerResult.Data,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync BALKC ledger");
                return StatusCode(500, new { error = "BALKC ledger sync failed", message = ex.Message });
            }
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "VisaDirectCardFunding-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("VisaDirectCardFunding", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "VisaDirectCardFunding",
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
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "VisaDirectCardFunding",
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
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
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
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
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
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

        // Note: GET /api/health is owned exclusively by HealthController.Get()
        // (see KoreNet.API/Controllers/HealthController.cs). The previous duplicate
        // [HttpGet("health")] on this controller — combined with the prior bare
        // [Route("api")] — produced an AmbiguousMatchException returning HTTP 500
        // against /api/health. Removed to resolve the collision while keeping every
        // other VisaDirect endpoint at its original /api/* path (no breaking change
        // for existing callers of escrow/release, vault/master-sync, etc.).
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "VisaDirectCardFunding", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

}

    public class OrchestratorInitiateRequest
    {
        public string? OrchestrationId { get; set; }
        public string WorkflowType { get; set; } = string.Empty;
        public string SourceVault { get; set; } = string.Empty;
        public string? TargetCard { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Trn { get; set; }
        public string[]? Signers { get; set; }
        public bool ProductionMode { get; set; }
    }

    public class EscrowLockRequest
    {
        public string? EscrowId { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string LockType { get; set; } = string.Empty;
        public Dictionary<string, object>? ReleaseConditions { get; set; }
        public string? KoreId { get; set; }
    }

    public class RouterCalculateRequest
    {
        public string? RouteId { get; set; }
        public RouteSource? Source { get; set; }
        public RouteDestination? Destination { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Priority { get; set; } = "STANDARD";
        public string? KoreId { get; set; }
    }

    public class RouteSource
    {
        public string Type { get; set; } = string.Empty;
        public string Id { get; set; } = string.Empty;
    }

    public class RouteDestination
    {
        public string Type { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string? Pan { get; set; }
    }

    public class VisaDirectPushRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? CardNumber { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransactionType { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Reference { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    public class EscrowReleaseRequest
    {
        public string EscrowId { get; set; } = string.Empty;
        public string ReleaseReason { get; set; } = string.Empty;
        public string? VisaDirectTxnId { get; set; }
        public string? KoreId { get; set; }
    }

    public class VisaDirectMasterVaultSyncRequest
    {
        public string SourceVaultId { get; set; } = string.Empty;
        public string MasterVaultId { get; set; } = "master-vault-global";
        public string SyncType { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string[]? BroadcastTargets { get; set; }
        public string? KoreId { get; set; }
    }

    public class ULLBroadcastRequest
    {
        public string EntityId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Trn { get; set; }
        public string TransactionType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? SourceVault { get; set; }
        public string? TargetCard { get; set; }
        // Never default to a terminal status: callers must supply the real
        // transaction state, and an unset value must not leak a completed claim.
        public string Status { get; set; } = "UNKNOWN";
        public Dictionary<string, object>? ComplianceData { get; set; }
        public string[]? BroadcastTargets { get; set; }
        public List<string> Recipients { get; set; } = new();
    }

    public class BALKCLedgerSyncRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string? KoreId { get; set; }
        public string LedgerType { get; set; } = string.Empty;
        public string DebitAccount { get; set; } = string.Empty;
        public string CreditAccount { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? Timestamp { get; set; }
    }
}
