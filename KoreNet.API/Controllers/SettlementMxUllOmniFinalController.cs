using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.ComponentModel.DataAnnotations;
using System.Threading;
using System.Threading.Tasks;
using System.Collections.Generic;
using System.Linq;
using global::Common.Fabric.ULL;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using KoreNet.API.Services;
using KoreNet.API.Services.Sovereign;
using KoreNet.API.Models.ISO20022;
using Fabric.Data.Repositories;
using Fabric.Data.Entities;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Hosting;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Settlement execution, MX/ISO message generation, ULL/UV broadcast,
    /// and OmniFinal orchestration endpoints.
    /// Called by the GODMODE orchestrator for post-payment processing phases.
    /// </summary>
    [ApiController]
    [Authorize]
    public class SettlementMxUllOmniFinalController : ControllerBase
    {
        private readonly ILogger<SettlementMxUllOmniFinalController> _logger;
        private readonly ISettlementTransactionRepository _settlementRepo;
        private readonly IISO20022OrchestratorService _isoService;
        private readonly IULLComplianceBroadcastService _ullBroadcastService;
        private readonly IUniversalVisibilityService _uvService;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly IHostEnvironment _environment;
        private readonly ISovereignBankBridgeOmegaUltraOrchestrator _omegaUltraOrchestrator;

        public SettlementMxUllOmniFinalController(
            ILogger<SettlementMxUllOmniFinalController> logger,
            ISettlementTransactionRepository settlementRepo,
            IISO20022OrchestratorService isoService,
            IULLComplianceBroadcastService ullBroadcastService,
            IUniversalVisibilityService uvService,
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IHostEnvironment environment,
            ISovereignBankBridgeOmegaUltraOrchestrator omegaUltraOrchestrator)
        {
            _logger = logger;
            _settlementRepo = settlementRepo;
            _isoService = isoService;
            _ullBroadcastService = ullBroadcastService;
            _uvService = uvService;
            _auditTrail = auditTrail;
            _configuration = configuration;
            _environment = environment;
            _omegaUltraOrchestrator = omegaUltraOrchestrator;
        }

        private bool HasRailBackendConfiguration()
        {
            var configured = !string.IsNullOrWhiteSpace(_configuration["PayShap:BankservAfricaUrl"])
                || !string.IsNullOrWhiteSpace(_configuration["PayShap:ApiBaseUrl"])
                || !string.IsNullOrWhiteSpace(_configuration["BankConnector:BaseUrl"])
                || !string.IsNullOrWhiteSpace(_configuration.GetConnectionString("FabricDb"))
                || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("PAYSHAP_BANKSERVAFRICA_URL"))
                || !string.IsNullOrWhiteSpace(Environment.GetEnvironmentVariable("FNB_API_BASE"));
            return configured;
        }

        private bool IsSyntheticEnabledInProduction()
        {
            var fromSection = _configuration.GetValue<bool?>("Pasa:SyntheticEnabled");
            if (fromSection.HasValue)
            {
                return fromSection.Value;
            }
            var fromFlag = _configuration.GetValue<bool?>("PASA_SYNTHETIC_ENABLED");
            return fromFlag ?? false;
        }

        private IActionResult? ProductionFailGate(string endpoint)
        {
            if (!_environment.IsProduction())
            {
                return null;
            }
            var syntheticEnabled = IsSyntheticEnabledInProduction();
            var backendConfigured = HasRailBackendConfiguration();
            if (!backendConfigured || syntheticEnabled)
            {
                return StatusCode(503, new
                {
                    success = false,
                    failGate = "SETTLEMENT_PRODUCTION_BACKEND_UNAVAILABLE",
                    endpoint,
                    syntheticEnabled,
                    backendConfigured,
                    timestamp = DateTime.UtcNow
                });
            }
            return null;
        }

        #region Settlement
        /// <summary>
        /// Execute settlement for a cleared payment.
        /// Called by orchestrator at: POST api/v1/settlement/execute
        /// </summary>
        [HttpPost("api/v1/settlement/execute")]
        public async Task<IActionResult> SettlementExecute([FromBody] SettlementExecuteRequest request, CancellationToken ct)
        {
            var gate = ProductionFailGate("api/v1/settlement/execute");
            if (gate is not null)
            {
                return gate;
            }
            if (string.IsNullOrWhiteSpace(request.KoreId))
                return BadRequest(new { error = "KoreId is required" });

            if (request.Amount <= 0)
                return BadRequest(new { error = "Amount must be greater than zero" });

            try
            {
                _logger.LogInformation(
                    "[Settlement] Execute: KoreId={KoreId} UETR={Uetr} Amount={Amount} {Currency}",
                    request.KoreId, request.Uetr, request.Amount, request.Currency);

                // Check for existing settlement. Any non-terminal-failure record
                // for this KoreId blocks a second settlement — duplicate legs for
                // one payment intent are a settlement-risk defect, not a retry.
                var existing = await _settlementRepo.GetByPaymentIdAsync(request.KoreId);
                var existingTerminal = existing != null && (
                    existing.Status is "FAILED" or "REVERSED" or "CANCELLED"
                        or "REJECTED" or "RETURNED" or "REFUNDED");
                if (existing != null && !existingTerminal)
                {
                    _logger.LogInformation("[Settlement] Already settled for {KoreId}", request.KoreId);
                    var existingStatus = existing.SettledAt.HasValue ? "SETTLED"
                        : existing.GlPosted ? "POSTED"
                        : existing.Status;
                    return Ok(new
                    {
                        success = true,
                        data = new
                        {
                            settlementId = existing.Id,
                            koreId = request.KoreId,
                            uetr = request.Uetr,
                            status = existingStatus,
                            glPosted = existing.GlPosted,
                            amount = existing.Amount,
                            currency = existing.Currency,
                            message = "Settlement already exists"
                        },
                        service = "Settlement",
                        timestamp = DateTime.UtcNow
                    });
                }

                // Create settlement record
                var settlement = new SettlementTransactionEntity
                {
                    PaymentId = request.KoreId,
                    Status = "SETTLEMENT_PENDING_GL_POST",
                    GlPosted = false,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Uetr = request.Uetr,
                    SettlementReference = $"STTL-{DateTime.UtcNow:yyyyMMddHHmmssffff}",
                    Description = $"Settlement executed for {request.KoreId} via {request.Rail}",
                    Metadata = JsonSerializer.Serialize(new
                    {
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        senderBic = request.SenderBic,
                        beneficiaryBic = request.BeneficiaryBic,
                        rail = request.Rail,
                        godmode = request.Godmode,
                        sovereignOverride = request.SovereignOverride,
                        executedAt = DateTime.UtcNow
                    }),
                    SettledAt = null
                };

                var created = await _settlementRepo.CreateAsync(settlement);

                await _auditTrail.LogAsync("SettlementExecuted", new
                {
                    settlementId = created.Id,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    amount = request.Amount,
                    currency = request.Currency,
                    rail = request.Rail,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("[Settlement] Executed: {SettlementId} for {KoreId}",
                    created.Id, request.KoreId);

                return Ok(new
                {
                    success = true,
                    data = new
                    {
                        settlementId = created.Id,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        status = created.SettledAt.HasValue ? "SETTLED"
                            : created.GlPosted ? "POSTED"
                            : "SETTLEMENT_PENDING_GL_POST",
                        glPosted = created.GlPosted,
                        pendingStatus = created.GlPosted ? null : "PENDING_GL_POST",
                        amount = request.Amount,
                        currency = request.Currency,
                        senderBic = request.SenderBic,
                        beneficiaryBic = request.BeneficiaryBic,
                        settlementMethod = "REAL_TIME_GROSS",
                        rail = request.Rail,
                        settlementDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                        settledAt = created.SettledAt?.ToString("O")
                    },
                    service = "Settlement",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[Settlement] Execute failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }

        /// <summary>
        /// Cancel a settlement leg — the governed operator path for correcting
        /// duplicate/erroneous settlement records (e.g. two internal legs for one
        /// payment intent). Internal ledger correction only; it never asserts or
        /// reverses bank-side state — bank evidence remains the operator's
        /// responsibility. Idempotent: cancelling an already-cancelled record
        /// returns success with alreadyCancelled=true.
        /// </summary>
        [HttpPost("api/v1/settlement/{settlementId}/cancel")]
        public async Task<IActionResult> CancelSettlement(
            string settlementId,
            [FromBody] SettlementCancelRequest request,
            CancellationToken ct)
        {
            if (!Guid.TryParse(settlementId, out var id))
                return BadRequest(new { error = "settlementId must be a GUID" });
            if (string.IsNullOrWhiteSpace(request?.Reason))
                return BadRequest(new { error = "reason is required" });

            try
            {
                var entity = await _settlementRepo.GetAsync(id, ct);
                if (entity == null)
                    return NotFound(new { error = "settlement not found", settlementId });

                if (entity.Status == "CANCELLED")
                {
                    return Ok(new
                    {
                        success = true,
                        data = new
                        {
                            settlementId = entity.Id,
                            koreId = entity.PaymentId,
                            uetr = entity.Uetr,
                            status = entity.Status,
                            alreadyCancelled = true
                        },
                        service = "Settlement",
                        timestamp = DateTime.UtcNow
                    });
                }

                if (entity.Status is "FAILED" or "REVERSED" or "REJECTED"
                    or "RETURNED" or "REFUNDED")
                {
                    return Conflict(new
                    {
                        error = "SETTLEMENT_ALREADY_TERMINAL",
                        status = entity.Status,
                        settlementId = entity.Id
                    });
                }

                if (!string.IsNullOrWhiteSpace(request.ExpectedStatus)
                    && !string.Equals(entity.Status, request.ExpectedStatus,
                        StringComparison.OrdinalIgnoreCase))
                {
                    return Conflict(new
                    {
                        error = "STATUS_MISMATCH",
                        expectedStatus = request.ExpectedStatus,
                        actualStatus = entity.Status,
                        settlementId = entity.Id
                    });
                }

                var priorStatus = entity.Status;
                var cancelledBy = string.IsNullOrWhiteSpace(request.CancelledBy)
                    ? "operator" : request.CancelledBy;

                entity.Status = "CANCELLED";
                entity.Metadata = JsonSerializer.Serialize(new
                {
                    settlementLegCancelled = new
                    {
                        priorStatus,
                        reason = request.Reason,
                        cancelledBy,
                        atUtc = DateTime.UtcNow
                    },
                    priorMetadata = entity.Metadata
                });

                var updated = await _settlementRepo.UpdateAsync(entity, ct);
                if (!updated)
                    return Conflict(new { error = "CONCURRENCY_CONFLICT", settlementId = entity.Id });

                await _auditTrail.LogAsync("SettlementLegCancelled", new
                {
                    settlementId = entity.Id,
                    koreId = entity.PaymentId,
                    uetr = entity.Uetr,
                    amount = entity.Amount,
                    currency = entity.Currency,
                    priorStatus,
                    reason = request.Reason,
                    cancelledBy,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogWarning(
                    "[Settlement] Cancelled leg {SettlementId} ({PaymentId}) prior={PriorStatus} by={By}: {Reason}",
                    entity.Id, entity.PaymentId, priorStatus, cancelledBy, request.Reason);

                return Ok(new
                {
                    success = true,
                    data = new
                    {
                        settlementId = entity.Id,
                        koreId = entity.PaymentId,
                        uetr = entity.Uetr,
                        priorStatus,
                        status = entity.Status,
                        amount = entity.Amount,
                        currency = entity.Currency,
                        reason = request.Reason,
                        cancelledBy
                    },
                    service = "Settlement",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[Settlement] Cancel failed for {SettlementId}", settlementId);
                throw;
            }
        }

        #endregion

        #region MX / ISO 20022
        /// <summary>
        /// Generate a PACS.008 (FIToFICustomerCreditTransfer) ISO 20022 message.
        /// Called by orchestrator at: POST api/v1/mx/pacs008/generate
        /// </summary>
        [HttpPost("api/v1/mx/pacs008/generate")]
        public async Task<IActionResult> GeneratePacs008([FromBody] Pacs008GenerateRequest request)
        {
            var gate = ProductionFailGate("api/v1/mx/pacs008/generate");
            if (gate is not null)
            {
                return gate;
            }
            if (string.IsNullOrWhiteSpace(request.KoreId))
                return BadRequest(new { error = "KoreId is required" });

            if (request.Amount <= 0)
                return BadRequest(new { error = "Amount must be greater than zero" });

            if (string.IsNullOrWhiteSpace(request.SenderBic))
                return BadRequest(new { error = "SenderBic is required" });

            if (string.IsNullOrWhiteSpace(request.BeneficiaryBic))
                return BadRequest(new { error = "BeneficiaryBic is required" });

            try
            {
                _logger.LogInformation(
                    "[MX] PACS.008 Generate: KoreId={KoreId} UETR={Uetr}",
                    request.KoreId, request.Uetr);

                // Map to ISO20022 payment request and generate real pacs.008 XML
                var isoRequest = new ISO20022PaymentRequest
                {
                    EndToEndId = request.KoreId,
                    InstructionId = $"INSTR-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    UETR = request.Uetr,
                    Amount = request.Amount,
                    Currency = request.Currency ?? "ZAR",
                    Debtor = new PartyDetails
                    {
                        Name = request.SenderName,
                        BIC = request.SenderBic,
                        AccountNumber = request.SenderAccount,
                        Country = "ZA"
                    },
                    Creditor = new PartyDetails
                    {
                        Name = request.BeneficiaryName,
                        BIC = request.BeneficiaryBic,
                        AccountNumber = request.BeneficiaryAccount,
                        Country = "ZA"
                    }
                };

                var pacs008Xml = await _isoService.GeneratePacs008XmlAsync(isoRequest);

                await _auditTrail.LogAsync("Pacs008Generated", new
                {
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    amount = request.Amount,
                    currency = request.Currency,
                    senderBic = request.SenderBic,
                    beneficiaryBic = request.BeneficiaryBic,
                    xmlLengthBytes = pacs008Xml.Length,
                    timestamp = DateTime.UtcNow
                });

                var messageId = $"PACS008-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

                _logger.LogInformation("[MX] PACS.008 generated: {MessageId} ({Length} bytes)",
                    messageId, pacs008Xml.Length);

                return Ok(new
                {
                    success = true,
                    data = new
                    {
                        messageId,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        messageType = "pacs.008.001.08",
                        status = "GENERATED",
                        senderBic = request.SenderBic,
                        beneficiaryBic = request.BeneficiaryBic,
                        amount = request.Amount,
                        currency = request.Currency ?? "ZAR",
                        xmlContent = pacs008Xml,
                        xmlLengthBytes = pacs008Xml.Length,
                        generatedAt = DateTime.UtcNow.ToString("O")
                    },
                    service = "MX-ISO20022",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[MX] PACS.008 generation failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }

        #endregion

        #region UV Broadcast
        /// <summary>
        /// Broadcast universal visibility for a payment.
        /// Called by orchestrator at: POST api/v1/uv/broadcast
        /// </summary>
        [HttpPost("api/v1/uv/broadcast")]
        public async Task<IActionResult> UvBroadcast([FromBody] UvBroadcastRequest request, CancellationToken ct)
        {
            var gate = ProductionFailGate("api/v1/uv/broadcast");
            if (gate is not null)
            {
                return gate;
            }
            if (string.IsNullOrWhiteSpace(request.KoreId))
                return BadRequest(new { error = "KoreId is required" });

            try
            {
                _logger.LogInformation(
                    "[UV] Broadcast: KoreId={KoreId} Mode={Mode}",
                    request.KoreId, request.Mode);

                // Broadcast via the real UV service
                await _uvService.BroadcastOperationAsync("UV_BROADCAST", new Dictionary<string, object>
                {
                    ["koreId"] = request.KoreId,
                    ["uetr"] = request.Uetr,
                    ["mode"] = request.Mode ?? "full",
                    ["godmode"] = request.Godmode,
                    ["sovereignOverride"] = request.SovereignOverride
                });

                var broadcastId = $"UV-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

                await _auditTrail.LogAsync("UvBroadcast", new
                {
                    broadcastId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    mode = request.Mode,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("[UV] Broadcast complete: {BroadcastId} for {KoreId}",
                    broadcastId, request.KoreId);

                return Ok(new
                {
                    success = true,
                    data = new
                    {
                        broadcastId,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        status = "BROADCAST",
                        mode = request.Mode ?? "full",
                        apoState = "SPENDABLE",
                        pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                        broadcastAt = DateTime.UtcNow.ToString("O")
                    },
                    service = "UV",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[UV] Broadcast failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }

        #endregion

        #region ULL Broadcast

        /// <summary>
        /// Broadcast to the Universal Liquidity Ledger (settlement context).
        /// Called by orchestrator at: POST api/v1/ull/broadcast/settlement
        /// Note: api/v1/ull/broadcast is already registered in ULLBroadcastController.
        /// </summary>
        // NOTE: api/v1/ull/broadcast/settlement is now handled by GodmodeOrchestratorController
        // with LICK HMAC authentication. Marked NonAction to avoid AmbiguousMatchException.
        [NonAction]
        public async Task<IActionResult> UllBroadcast([FromBody] SettlementUllBroadcastRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.KoreId))
                return BadRequest(new { error = "KoreId is required" });

            try
            {
                _logger.LogInformation(
                    "[ULL] Broadcast: KoreId={KoreId} Perpetual={Perpetual}",
                    request.KoreId, request.Perpetual);

                // Broadcast via the real ULL compliance service
                var broadcastResult = await _ullBroadcastService.BroadcastComplianceStatusAsync(request.KoreId, ct);

                var broadcastId = broadcastResult?.BroadcastId.ToString() ?? $"ULL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

                await _auditTrail.LogAsync("UllSettlementBroadcast", new
                {
                    broadcastId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    perpetual = request.Perpetual,
                    recipientCount = broadcastResult?.Recipients?.Count ?? 0,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("[ULL] Settlement broadcast complete: {BroadcastId} for {KoreId}",
                    broadcastId, request.KoreId);

                return Ok(new
                {
                    success = true,
                    data = new
                    {
                        broadcastId,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        status = "BROADCAST",
                        ledger = "UNIVERSAL_LIQUIDITY",
                        perpetual = request.Perpetual,
                        recipients = broadcastResult?.Recipients ?? new List<string>(),
                        broadcastAt = DateTime.UtcNow.ToString("O")
                    },
                    service = "ULL",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[ULL] Settlement broadcast failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }

        /// <summary>
        /// Perpetual ULL broadcast — continuous ledger synchronization.
        /// Called by orchestrator at: POST api/v1/ull/broadcast/perpetual
        /// </summary>
        // NOTE: api/v1/ull/broadcast/perpetual is now handled by GodmodeOrchestratorController
        // with LICK HMAC authentication. Marked NonAction to avoid AmbiguousMatchException.
        [NonAction]
        public async Task<IActionResult> UllBroadcastPerpetual([FromBody] SettlementUllBroadcastRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.KoreId))
                return BadRequest(new { error = "KoreId is required" });

            try
            {
                _logger.LogInformation("[ULL] Perpetual Broadcast: KoreId={KoreId}", request.KoreId);

                // Broadcast via the real ULL compliance service
                var broadcastResult = await _ullBroadcastService.BroadcastComplianceStatusAsync(request.KoreId, ct);

                var broadcastId = $"ULL-PERP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

                await _auditTrail.LogAsync("UllPerpetualBroadcast", new
                {
                    broadcastId,
                    koreId = request.KoreId,
                    uetr = request.Uetr,
                    recipientCount = broadcastResult?.Recipients?.Count ?? 0,
                    timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("[ULL] Perpetual broadcast active: {BroadcastId} for {KoreId}",
                    broadcastId, request.KoreId);

                return Ok(new
                {
                    success = true,
                    data = new
                    {
                        broadcastId,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        status = "PERPETUAL_BROADCAST_ACTIVE",
                        ledger = "UNIVERSAL_LIQUIDITY",
                        perpetual = true,
                        intervalMs = 5000,
                        recipients = broadcastResult?.Recipients ?? new List<string>(),
                        broadcastAt = DateTime.UtcNow.ToString("O")
                    },
                    service = "ULL",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[ULL] Perpetual broadcast failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }

        #endregion

        #region OmniFinal
        /// <summary>
        /// OmniFinal orchestration — final settlement and visibility orchestration.
        /// Executes all 6 phases by calling real sub-services.
        /// Called by orchestrator at: POST api/v1/omnifinal/orchestrate
        /// </summary>
        [HttpPost("api/v1/omnifinal/orchestrate")]
        public async Task<IActionResult> OmniFinalOrchestrate([FromBody] OmniFinalRequest request, CancellationToken ct)
        {
            var gate = ProductionFailGate("api/v1/omnifinal/orchestrate");
            if (gate is not null)
            {
                return gate;
            }
            if (string.IsNullOrWhiteSpace(request.KoreId))
                return BadRequest(new { error = "KoreId is required" });

            if (string.IsNullOrWhiteSpace(request.Uetr))
                return BadRequest(new { error = "Uetr is required" });

            var orchestrationId = $"OMNI-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var phases = new List<object>();

            try
            {
                _logger.LogInformation(
                    "[OmniFinal] Orchestrate: KoreId={KoreId} UETR={Uetr}",
                    request.KoreId, request.Uetr);

                // Phase 1: Settlement Verify
                string settlementStatus;
                try
                {
                    var existing = await _settlementRepo.GetByPaymentIdAsync(request.KoreId);
                    settlementStatus = existing != null ? "COMPLETE" : "SKIPPED_NO_SETTLEMENT";
                    phases.Add(new { phase = "SETTLEMENT_VERIFY", status = settlementStatus });
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[OmniFinal] Settlement verify failed for {KoreId}", request.KoreId);
                    phases.Add(new { phase = "SETTLEMENT_VERIFY", status = "FAILED", error = ex.Message });
                }

                // Phase 2: Ledger Commit (ULL broadcast)
                try
                {
                    var ullResult = await _ullBroadcastService.BroadcastComplianceStatusAsync(request.KoreId, ct);
                    phases.Add(new { phase = "LEDGER_COMMIT", status = "COMPLETE", broadcastId = ullResult?.BroadcastId.ToString() });
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[OmniFinal] Ledger commit failed for {KoreId}", request.KoreId);
                    phases.Add(new { phase = "LEDGER_COMMIT", status = "FAILED", error = ex.Message });
                }

                // Phase 3: Visibility Broadcast
                try
                {
                    await _uvService.BroadcastOperationAsync("OMNIFINAL_VISIBILITY", new Dictionary<string, object>
                    {
                        ["koreId"] = request.KoreId,
                        ["uetr"] = request.Uetr,
                        ["orchestrationId"] = orchestrationId
                    });
                    phases.Add(new { phase = "VISIBILITY_BROADCAST", status = "COMPLETE" });
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[OmniFinal] Visibility broadcast failed for {KoreId}", request.KoreId);
                    phases.Add(new { phase = "VISIBILITY_BROADCAST", status = "FAILED", error = ex.Message });
                }

                // Phase 4: Compliance Seal
                try
                {
                    var complianceData = await _uvService.GetComplianceVisibilityAsync(ct);
                    var complianceStatus = complianceData.OverallComplianceScore >= 90.0 ? "COMPLETE" : "REVIEW_REQUIRED";
                    phases.Add(new { phase = "COMPLIANCE_SEAL", status = complianceStatus, score = complianceData.OverallComplianceScore });
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[OmniFinal] Compliance seal failed for {KoreId}", request.KoreId);
                    phases.Add(new { phase = "COMPLIANCE_SEAL", status = "FAILED", error = ex.Message });
                }

                // Phase 5: Audit Trail
                try
                {
                    await _auditTrail.LogAsync("OmniFinalOrchestration", new
                    {
                        orchestrationId,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        rail = request.Rail,
                        godmode = request.Godmode,
                        sovereignOverride = request.SovereignOverride,
                        superadminOverride = request.SuperadminOverride,
                        timestamp = DateTime.UtcNow
                    });
                    phases.Add(new { phase = "AUDIT_TRAIL", status = "COMPLETE" });
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[OmniFinal] Audit trail failed for {KoreId}", request.KoreId);
                    phases.Add(new { phase = "AUDIT_TRAIL", status = "FAILED", error = ex.Message });
                }

                // Phase 6: Finality Lock
                try
                {
                    await _ullBroadcastService.BroadcastCompletionAsync(orchestrationId, "FINALITY_LOCK", ct);
                    phases.Add(new { phase = "FINALITY_LOCK", status = "COMPLETE" });
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[OmniFinal] Finality lock failed for {KoreId}", request.KoreId);
                    phases.Add(new { phase = "FINALITY_LOCK", status = "FAILED", error = ex.Message });
                }

                var overallStatus = phases.All(p => ((dynamic)p).status == "COMPLETE")
                    ? "OMNIFINAL_COMPLETE"
                    : "OMNIFINAL_PARTIAL";

                _logger.LogInformation("[OmniFinal] Orchestration {Status}: {OrchestrationId} for {KoreId}",
                    overallStatus, orchestrationId, request.KoreId);

                return Ok(new
                {
                    success = true,
                    data = new
                    {
                        orchestrationId,
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        status = overallStatus,
                        phases,
                        completedAt = DateTime.UtcNow.ToString("O")
                    },
                    service = "OmniFinal",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[OmniFinal] Orchestration failed for KoreId={KoreId}", request.KoreId);
                throw;
            }
        }

        #endregion
        /// <summary>
        /// Settlement Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/settlement/health")]
        [AllowAnonymous]
        public IActionResult SettlementHealth() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Mx Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/mx/health")]
        [AllowAnonymous]
        public IActionResult MxHealth() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Omni Final Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/v1/omnifinal/health")]
        [AllowAnonymous]
        public IActionResult OmniFinalHealth() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);

        [HttpPost("api/v1/omnifinal/enhance")]
        public Task<IActionResult> OmniFinalEnhance([FromBody] OmniFinalRequest request, CancellationToken ct) =>
            OmniFinalPhaseAsync("ENHANCE", request, ct);

        [HttpPost("api/v1/omnifinal/integrate")]
        public Task<IActionResult> OmniFinalIntegrate([FromBody] OmniFinalRequest request, CancellationToken ct) =>
            OmniFinalPhaseAsync("INTEGRATE", request, ct);

        [HttpPost("api/v1/omnifinal/cross-integrate")]
        public Task<IActionResult> OmniFinalCrossIntegrate([FromBody] OmniFinalRequest request, CancellationToken ct) =>
            OmniFinalPhaseAsync("CROSS_INTEGRATE", request, ct);

        [HttpPost("api/v1/omnifinal/validate")]
        public Task<IActionResult> OmniFinalValidate([FromBody] OmniFinalRequest request, CancellationToken ct) =>
            OmniFinalPhaseAsync("VALIDATE", request, ct);

        [HttpPost("api/v1/omnifinal/monitor")]
        public Task<IActionResult> OmniFinalMonitor([FromBody] OmniFinalRequest request, CancellationToken ct) =>
            OmniFinalPhaseAsync("MONITOR", request, ct);

        private async Task<IActionResult> OmniFinalPhaseAsync(string phase, OmniFinalRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.KoreId) || string.IsNullOrWhiteSpace(request.Uetr))
                return BadRequest(new { error = "KoreId and Uetr are required" });
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            var swift = Request.Headers["X-Swift-Code"].FirstOrDefault() ?? "FIRNZAJJ";
            var result = await _omegaUltraOrchestrator.RunSingleOmniFinalPhaseAsync(
                phase, request.KoreId, request.Uetr, swift, correlationId, ct);
            if (result.Status != "COMPLETED")
                return StatusCode(result.HttpStatus ?? 422, new { success = false, phase = result.Phase, detail = result.Detail });
            return Ok(new { success = true, phase = result.Phase, tier = "SOVEREIGN_OMEGA_ULTRA", detail = result.Detail, correlationId });
        }
    }

    public class SettlementExecuteRequest
    {
        [Required]
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        [Range(0.01, double.MaxValue, ErrorMessage = "Amount must be greater than zero")]
        public decimal Amount { get; set; }
        [Required]
        [RegularExpression("^[A-Z]{3}$", ErrorMessage = "Currency must be a 3-letter ISO code")]
        public string Currency { get; set; } = "ZAR";
        public string SenderBic { get; set; } = string.Empty;
        public string BeneficiaryBic { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
    }

    public class Pacs008GenerateRequest
    {
        [Required]
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        [Range(0.01, double.MaxValue, ErrorMessage = "Amount must be greater than zero")]
        public decimal Amount { get; set; }
        [Required]
        [RegularExpression("^[A-Z]{3}$", ErrorMessage = "Currency must be a 3-letter ISO code")]
        public string Currency { get; set; } = "ZAR";
        [Required]
        public string SenderBic { get; set; } = string.Empty;
        public string SenderName { get; set; } = string.Empty;
        public string SenderAccount { get; set; } = string.Empty;
        [Required]
        public string BeneficiaryBic { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public bool Godmode { get; set; }
    }

    public class UvBroadcastRequest
    {
        [Required]
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string Mode { get; set; } = "full";
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
    }

    public class SettlementUllBroadcastRequest
    {
        [Required]
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public bool Perpetual { get; set; }
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
    }

    public class OmniFinalRequest
    {
        [Required]
        public string KoreId { get; set; } = string.Empty;
        [Required]
        public string Uetr { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public bool Godmode { get; set; }
        public bool SovereignOverride { get; set; }
        public bool SuperadminOverride { get; set; }
    }

    public class SettlementCancelRequest
    {
        [Required]
        public string Reason { get; set; } = string.Empty;
        public string? CancelledBy { get; set; }
        public string? ExpectedStatus { get; set; }
    }
}
