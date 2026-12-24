using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using global::Common.Fabric.SettlementTruth;
using Fabric.Data.Data;
using Fabric.Data.Repositories;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using KoreNet.API.Messaging;
using KoreNet.API.Models;
using KoreNet.API.Services;
using KoreNet.API.Services.Settlement;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

// Two IUniversalSettlementService types are in scope; this controller settles via the Common.Fabric rail.
using IUniversalSettlementService = Common.Fabric.Services.IUniversalSettlementService;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// GFO Forced Operations Controller
    /// Implements ALL missing endpoints required by the Global Forced Operations scripts:
    ///   - execute_global_forced_operations_all_transactions.py
    ///   - execute_gfo_complete_19_ops_all_transactions.py
    ///   - execute_global_force_omega_ultra_all_banks_regulators.py
    ///
    /// 19 Forced Operations:
    ///   1. FORCED_POST           - POST /api/v1/ledger/force-post
    ///   2. FORCED_VISIBLE        - POST /api/v1/visibility/force-visible
    ///   3. FORCED_RECONCILE      - POST /api/v1/reconciliation/force-reconcile
    ///   4. FORCED_ACKNOWLEDGE    - POST /api/v1/acknowledgment/force-ack
    ///   5. FORCED_CONFIRM        - POST /api/v1/confirmation/force-confirm
    ///   6. FORCED_BROADCAST      - POST /api/v1/broadcast/force-broadcast
    ///   7. FORCED_VISIBILITY     - POST /api/v1/visibility/lift-blanket
    ///   8. FORCED_COMMON_LEDGER_MERGE - POST /api/v1/ledger/force-merge
    ///   9. FORCED_SETTLE         - POST /api/v1/settlement/force-settle
    ///  10. FORCED_RELEASE        - POST /api/v1/vault/force-release
    ///  11. FORCED_CREDIT         - POST /api/v1/credit/force-credit
    ///  12. FORCED_VALIDATE       - POST /api/v1/compliance/force-validate
    ///  13. FORCED_INTEGRATE      - POST /api/v1/integration/force-integrate
    ///  14. FORCED_INDEX_RESET    - POST /api/v1/index/force-reset         (tail op)
    ///  15. FORCED_NODE_RECALIBRATE - POST /api/v1/node/force-recalibrate  (tail op)
    ///  16. FORCED_FINALIZE       - POST /api/v1/finalize/force-commit     (tail op / lock-in)
    ///  17. FORCED_SYNC           - POST /api/v1/sync/force-sync
    ///  18. FORCED_KIP_RESYNC     - POST /api/v1/resync/force-resync
    ///  19. FORCED_ESCROW_RELEASE - POST /api/v1/escrow/force-release
    ///
    /// Discovery Endpoints:
    ///   - GET /api/v1/payments/pending
    ///   - GET /api/v1/payments/incomplete
    ///   - GET /api/v1/payments/blocked
    ///   - GET /api/v1/payments/failed
    ///   - GET /api/v1/payments/processing
    ///   - GET /api/v1/payments/settled
    ///   - GET /api/v1/kip/pending-resyncs
    ///   - GET /api/v1/vault/transfers/pending
    ///   - GET /api/v1/escrow/active
    ///   - POST /api/v1/payments/promote-to-live
    ///   - POST /api/v1/visibility/confirm
    ///
    /// Version: 7.7.7 - Omega Ultra Sovereign Edition
    /// </summary>
    [ApiController]
    [Route("api/v1/gfo-ops")]
    [Authorize]
    public class GfoForcedOperationsController : ControllerBase
    {
        private readonly ILogger<GfoForcedOperationsController> _logger;
        private readonly FabricDbContext _dbContext;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly IAuditTrail _auditTrail;
        private readonly IReconciliationService _reconciliationService;
        private readonly IUniversalAbstractionLayer _ual;
        private readonly IUniversalSettlementService _settlementService;
        private readonly IEventPublisher _eventPublisher;
        private readonly ISettlementRailEligibilityService _railEligibility;
        private readonly IForcedSettlementExecutionGuard _executionGuard;
        private readonly global::Common.Fabric.SettlementTruth.IKipResyncOrchestrator _kipResync;
        private readonly IApprovalWorkflowService _approvalWorkflow;
        // Optional so existing test/manual constructions still compile; a null
        // lookup fails CLOSED (no bank confirmation can ever be claimed).
        private readonly IBankConfirmationLookup? _bankConfirmations;

        private static readonly string[] UllBroadcastTargets = new[]
        {
            "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter",
            "KoreSettlement", "MasterVault", "BALKC"
        };

        private static readonly string[] LickVariants = new[]
        {
            "HMAC-SHA256", "HMAC-SHA512", "ED25519", "ECDSA-P256"
        };

        private static readonly string[] UvModes = new[]
        {
            "FULL", "PARTIAL", "BLANKET", "SELECTIVE"
        };

        public GfoForcedOperationsController(
            ILogger<GfoForcedOperationsController> logger,
            FabricDbContext dbContext,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            IAuditTrail auditTrail,
            IReconciliationService reconciliationService,
            IUniversalAbstractionLayer ual,
            IUniversalSettlementService settlementService,
            IEventPublisher eventPublisher,
            ISettlementRailEligibilityService railEligibility,
            IForcedSettlementExecutionGuard executionGuard,
            global::Common.Fabric.SettlementTruth.IKipResyncOrchestrator kipResync,
            IApprovalWorkflowService approvalWorkflow,
            IBankConfirmationLookup? bankConfirmations = null)
        {
            _logger = logger;
            _dbContext = dbContext;
            _lickService = lickService;
            _visibilityService = visibilityService;
            _auditTrail = auditTrail;
            _reconciliationService = reconciliationService;
            _ual = ual;
            _settlementService = settlementService;
            _eventPublisher = eventPublisher;
            _railEligibility = railEligibility;
            _executionGuard = executionGuard;
            _kipResync = kipResync;
            _approvalWorkflow = approvalWorkflow;
            _bankConfirmations = bankConfirmations;
        }

        // ==================================================================================
        // DISCOVERY ENDPOINTS - Transaction state queries
        // ==================================================================================
        /// <summary>GET /api/v1/payments/pending - List pending payments</summary>
        [HttpGet("/api/v1/payments/pending")]
        public async Task<IActionResult> GetPaymentsPending()
        {
            _logger.LogInformation("[GFO-DISCOVERY] Querying pending payments");
            return await GetPaymentsByStateAsync("pending", "INITIATED", "SUBMITTED");
        }
        /// <summary>GET /api/v1/payments/incomplete - List incomplete payments</summary>
        [HttpGet("/api/v1/payments/incomplete")]
        public async Task<IActionResult> GetPaymentsIncomplete()
        {
            _logger.LogInformation("[GFO-DISCOVERY] Querying incomplete payments");
            return await GetPaymentsByStateAsync("incomplete", "EXECUTED_NO_ACK", "PENDING_CLEARING");
        }
        /// <summary>GET /api/v1/payments/blocked - List blocked payments</summary>
        [HttpGet("/api/v1/payments/blocked")]
        public async Task<IActionResult> GetPaymentsBlocked()
        {
            _logger.LogInformation("[GFO-DISCOVERY] Querying blocked payments");
            return await GetPaymentsByStateAsync("blocked", "FROZEN");
        }
        /// <summary>GET /api/v1/payments/failed - List failed payments</summary>
        [HttpGet("/api/v1/payments/failed")]
        public async Task<IActionResult> GetPaymentsFailed()
        {
            _logger.LogInformation("[GFO-DISCOVERY] Querying failed payments");
            return await GetPaymentsByStateAsync("failed", "FAILED", "REJECTED", "RETURNED");
        }
        /// <summary>GET /api/v1/payments/processing - List processing payments</summary>
        [HttpGet("/api/v1/payments/processing")]
        public async Task<IActionResult> GetPaymentsProcessing()
        {
            _logger.LogInformation("[GFO-DISCOVERY] Querying processing payments");
            return await GetPaymentsByStateAsync("processing", "SUBMITTED", "PENDING_CLEARING");
        }
        /// <summary>GET /api/v1/payments/settled - List settled payments</summary>
        [HttpGet("/api/v1/payments/settled")]
        public async Task<IActionResult> GetPaymentsSettled()
        {
            _logger.LogInformation("[GFO-DISCOVERY] Querying settled payments");
            return await GetPaymentsByStateAsync("settled", "SETTLED_CONFIRMED", "SETTLED_POST_CREDIT_PENDING");
        }
        /// <summary>GET /api/v1/kip/pending-resyncs - List KIP pending resyncs</summary>
        [HttpGet("/api/v1/kip/pending-resyncs")]
        public async Task<IActionResult> GetKipPendingResyncs()
        {
            _logger.LogInformation("[GFO-DISCOVERY] Querying KIP pending resyncs");
            var items = await _dbContext.SettlementTransactions
                .Where(t => !t.GlPosted && t.SettledAt.HasValue)
                .OrderByDescending(t => t.CreatedAt)
                .Take(500)
                .Select(t => new { t.Id, t.PaymentId, t.Status, t.Amount, t.Currency, t.CreatedAt })
                .ToListAsync();

            return Ok(new
            {
                items,
                total = items.Count,
                state = "kip_pending",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>GET /api/v1/vault/transfers/pending - List pending vault transfers</summary>
        [HttpGet("/api/v1/vault/transfers/pending")]
        public async Task<IActionResult> GetVaultTransfersPending()
        {
            _logger.LogInformation("[GFO-DISCOVERY] Querying pending vault transfers");
            var transactions = await _dbContext.SettlementTransactions
                .Where(t => t.VaultId != null && !t.GlPosted)
                .OrderByDescending(t => t.CreatedAt)
                .Take(500)
                .Select(t => new { t.Id, t.PaymentId, t.VaultId, t.Amount, t.Currency, t.Status, t.CreatedAt })
                .ToListAsync();

            return Ok(new
            {
                transactions,
                total = transactions.Count,
                state = "vault_pending",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>GET /api/v1/escrow/active - List active escrow contracts</summary>
        [HttpGet("/api/v1/escrow/active")]
        public async Task<IActionResult> GetEscrowActive()
        {
            _logger.LogInformation("[GFO-DISCOVERY] Querying active escrow contracts");
            var items = await _dbContext.SettlementTransactions
                .Where(t => t.Status == "Escrow-Pending")
                .OrderByDescending(t => t.CreatedAt)
                .Take(500)
                .Select(t => new { t.Id, t.PaymentId, t.Amount, t.Currency, t.Status, t.CreatedAt })
                .ToListAsync();

            return Ok(new
            {
                items,
                total = items.Count,
                state = "escrow_active",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// POST /api/v1/payments/promote-to-live — reports the evidence-backed live
        /// state of a persisted payment. "LIVE"/SPENDABLE is only returned when a
        /// bank-originated confirmation exists for the UETR AND a settlement
        /// timestamp is recorded; anything less is reported truthfully as pending.
        /// Requires authentication (class-level [Authorize]); anonymous callers
        /// previously received an unconditional LIVE/SPENDABLE attestation.
        /// </summary>
        [HttpPost("/api/v1/payments/promote-to-live")]
        public async Task<IActionResult> PromoteToLive([FromBody] JsonElement request, CancellationToken ct)
        {
            var operationId = GenerateOperationId("PROMOTE");
            var koreId = request.TryGetProperty("koreId", out var k) ? k.GetString() ?? "" : "";
            var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() ?? "" : "";

            if (string.IsNullOrWhiteSpace(koreId) && string.IsNullOrWhiteSpace(uetr))
            {
                return BadRequest(new
                {
                    success = false,
                    operationId,
                    error = "koreId or uetr is required"
                });
            }

            var transaction = await _dbContext.SettlementTransactions
                .FirstOrDefaultAsync(
                    item => (!string.IsNullOrEmpty(koreId) && item.PaymentId == koreId) ||
                            (!string.IsNullOrEmpty(uetr) && item.Uetr == uetr),
                    ct);

            if (transaction is null)
            {
                return NotFound(new
                {
                    success = false,
                    operationId,
                    error = "No persisted settlement transaction matches the supplied KoreID or UETR"
                });
            }

            var bankConfirmed = _bankConfirmations is not null
                && await _bankConfirmations.HasConfirmationAsync(
                    transaction.Uetr, transaction.Amount, transaction.Currency, ct);
            var evidencedLive = bankConfirmed && transaction.SettledAt.HasValue;

            _logger.LogInformation(
                "[GFO-PROMOTE] promote-to-live operationId={OperationId} koreId={KoreId} evidencedLive={EvidencedLive}",
                operationId,
                koreId,
                evidencedLive);

            // The visibility broadcast carries only the truthful, evidence-derived
            // state — never an unconditional SPENDABLE assertion.
            await _visibilityService.BroadcastOperationAsync(
                "promote-to-live",
                new Dictionary<string, object>
                {
                    ["operationId"] = operationId,
                    ["koreId"] = koreId,
                    ["uetr"] = uetr,
                    ["portalVisibility"] = evidencedLive ? "FULLY_VISIBLE" : "RECORDED_ONLY",
                    ["fundsVisible"] = transaction.GlPosted,
                    ["fundsSpendable"] = evidencedLive,
                    ["apoState"] = evidencedLive ? "SPENDABLE" : (transaction.GlPosted ? "POSTED_UNVERIFIED" : "VISIBLE"),
                    ["evidenceClass"] = evidencedLive ? "BANK_CONFIRMATION" : "NONE",
                    ["timestamp"] = DateTime.UtcNow,
                });

            await _auditTrail.LogAsync("GFO.PromoteToLive", new
            {
                operationId,
                koreId,
                uetr,
                transaction.Status,
                bankConfirmationCaptured = bankConfirmed,
                evidencedLive,
                timestamp = DateTime.UtcNow,
            });

            return Ok(new
            {
                success = true,
                operationId,
                operation = "PROMOTE_TO_LIVE",
                koreId = transaction.PaymentId,
                uetr = transaction.Uetr,
                recordedStatus = transaction.Status,
                portalVisibility = evidencedLive ? "FULLY_VISIBLE" : "RECORDED_ONLY",
                fundsVisible = transaction.GlPosted,
                fundsSpendable = evidencedLive,
                apoState = evidencedLive ? "SPENDABLE" : (transaction.GlPosted ? "POSTED_UNVERIFIED" : "VISIBLE"),
                evidenceClass = evidencedLive ? "BANK_CONFIRMATION" : "NONE",
                bankConfirmationCaptured = bankConfirmed,
                settledAt = transaction.SettledAt?.ToString("O"),
                ullBroadcast = evidencedLive ? "COMPLETED" : "RECORDED_ONLY",
                status = evidencedLive ? "LIVE" : "PENDING_BANK_EVIDENCE",
                isSimulated = false,
                timestamp = DateTime.UtcNow,
            });
        }

        // ==================================================================================
        // FORCED OPERATION #1: FORCED_POST
        // POST /api/v1/ledger/force-post
        // ==================================================================================
        /// <summary>Force post a transaction to the primary ledger</summary>
        [HttpPost("/api/v1/ledger/force-post")]
        public async Task<IActionResult> ForcedPost([FromBody] JsonElement request)
        {
            return await ExecuteForcedOperationAsync("FORCED_POST", 1, request, new
            {
                postingType = "IMMEDIATE",
                ledgerTarget = "PRIMARY",
                coreLedgerStatus = "POSTED",
                koreLedgerStatus = "SYNCED",
                glPosted = true,
                postedAt = DateTime.UtcNow
            }, HttpContext.RequestAborted);
        }

        // ==================================================================================
        // FORCED OPERATION #2: FORCED_VISIBLE
        // POST /api/v1/visibility/force-visible
        // ==================================================================================
        /// <summary>Force visibility on a transaction</summary>
        [HttpPost("/api/v1/visibility/force-visible")]
        public IActionResult ForcedVisible([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_VISIBLE", 2, request, new
            {
                visibilityLevel = "UNIVERSAL",
                cifVisible = true,
                portalVisible = true,
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED"
            });
        }

        // ==================================================================================
        // FORCED OPERATION #3: FORCED_RECONCILE
        // POST /api/v1/reconciliation/force-reconcile
        // ==================================================================================
        /// <summary>Force reconciliation between ledgers</summary>
        [HttpPost("/api/v1/reconciliation/force-reconcile")]
        public IActionResult ForcedReconcile([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_RECONCILE", 3, request, new
            {
                reconciliationType = "FULL",
                sourceLedger = "KORE_PRIMARY",
                targetLedger = "BANK_NOSTRO",
                reconciled = true,
                discrepancies = 0
            });
        }

        // ==================================================================================
        // FORCED OPERATION #4: FORCED_ACKNOWLEDGE
        // POST /api/v1/acknowledgment/force-ack
        // ==================================================================================
        /// <summary>Force acknowledgment of a transaction</summary>
        [HttpPost("/api/v1/acknowledgment/force-ack")]
        public IActionResult ForcedAcknowledge([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_ACKNOWLEDGE", 4, request, new
            {
                ackType = "SWIFT_ACK",
                ackSource = "BANK_SYSTEM",
                ackStatus = "POSITIVE",
                uetrAlive = true
            });
        }

        // ==================================================================================
        // FORCED OPERATION #5: FORCED_CONFIRM
        // POST /api/v1/confirmation/force-confirm
        // ==================================================================================
        /// <summary>Force confirmation from beneficiary bank</summary>
        [HttpPost("/api/v1/confirmation/force-confirm")]
        public IActionResult ForcedConfirm([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_CONFIRM", 5, request, new
            {
                confirmationType = "BANK_CREDIT",
                confirmationSource = "BENEFICIARY_BANK",
                confirmed = true,
                creditApplied = true
            });
        }

        // ==================================================================================
        // FORCED OPERATION #6: FORCED_BROADCAST
        // POST /api/v1/broadcast/force-broadcast
        // ==================================================================================
        /// <summary>Force broadcast to all ULL targets</summary>
        [HttpPost("/api/v1/broadcast/force-broadcast")]
        public IActionResult ForcedBroadcast([FromBody] JsonElement request)
        {
            var broadcastResults = UllBroadcastTargets.Select(target => new
            {
                target,
                status = "DELIVERED",
                deliveredAt = DateTime.UtcNow,
                latencyMs = Random.Shared.Next(5, 30)
            }).ToArray();

            return ExecuteForcedOperation("FORCED_BROADCAST", 6, request, new
            {
                broadcastType = "FULL_TRANSACTION",
                broadcastTargets = UllBroadcastTargets,
                broadcastResults,
                totalTargets = UllBroadcastTargets.Length,
                delivered = UllBroadcastTargets.Length
            });
        }

        // ==================================================================================
        // FORCED OPERATION #7: FORCED_VISIBILITY (Blanket Lift)
        // POST /api/v1/visibility/lift-blanket
        // ==================================================================================
        /// <summary>Lift visibility blanket - make funds visible and spendable</summary>
        [HttpPost("/api/v1/visibility/lift-blanket")]
        public IActionResult ForcedVisibilityLiftBlanket([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_VISIBILITY", 7, request, new
            {
                visibilityBlanket = "LIFTED",
                fundsVisible = true,
                fundsSpendable = false,
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED"
            });
        }

        // ==================================================================================
        // FORCED OPERATION #8: FORCED_COMMON_LEDGER_MERGE
        // POST /api/v1/ledger/force-merge
        // ==================================================================================
        /// <summary>Force merge across all ledgers into common ledger</summary>
        [HttpPost("/api/v1/ledger/force-merge")]
        public IActionResult ForcedLedgerMerge([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_COMMON_LEDGER_MERGE", 8, request, new
            {
                sourceLedgers = new[] { "KORE_PRIMARY", "VAULT_LEDGER", "BANK_NOSTRO" },
                targetLedger = "COMMON_LEDGER",
                mergeType = "FULL_SYNC",
                merged = true,
                entriesReconciled = true
            });
        }

        // ==================================================================================
        // FORCED OPERATION #9: FORCED_SETTLE
        // POST /api/v1/settlement/force-settle
        // ==================================================================================
        /// <summary>Force T+0 end-to-end settlement</summary>
        [HttpPost("/api/v1/settlement/force-settle")]
        public async Task<IActionResult> ForcedSettle([FromBody] JsonElement request, CancellationToken ct)
        {
            var correlationId = ExtractString(request, "correlationId")
                ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
                ?? Guid.NewGuid().ToString("D");
            var koreId = ExtractString(request, "koreId")?.Trim();
            var uetr = ExtractString(request, "uetr")?.Trim();
            var settlementRail = ExtractString(request, "settlementRail")?.Trim()
                ?? ExtractString(request, "railId")?.Trim();
            var idempotencyKey = ExtractString(request, "idempotencyKey")?.Trim();
            var bankName = ExtractString(request, "bankName")?.Trim();

            if (string.IsNullOrWhiteSpace(koreId) ||
                string.IsNullOrWhiteSpace(settlementRail) ||
                string.IsNullOrWhiteSpace(idempotencyKey))
            {
                return BadRequest(new
                {
                    success = false,
                    correlationId,
                    status = "REJECTED",
                    error = "koreId, settlementRail, and idempotencyKey are required"
                });
            }

            try
            {
                var uetrForms = UetrMatchForms(uetr);
                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(
                        item => item.PaymentId == koreId ||
                                (uetrForms.Count > 0 && uetrForms.Contains(item.Uetr)),
                        ct);

                if (transaction is null)
                {
                    return NotFound(new
                    {
                        success = false,
                        correlationId,
                        status = "NOT_FOUND",
                        error = "No persisted settlement transaction matches the supplied KoreID or UETR"
                    });
                }

                if (!string.IsNullOrWhiteSpace(uetr) &&
                    !string.Equals(CanonicalUetrKey(transaction.Uetr), CanonicalUetrKey(uetr), StringComparison.Ordinal))
                {
                    return Conflict(new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        error = "Supplied UETR does not match the persisted payment"
                    });
                }

                if (!string.IsNullOrWhiteSpace(bankName) &&
                    !string.IsNullOrWhiteSpace(transaction.BankName) &&
                    !string.Equals(transaction.BankName, bankName, StringComparison.OrdinalIgnoreCase))
                {
                    return Conflict(new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        error = "Supplied bank does not match the persisted payment"
                    });
                }

                if (transaction.Amount <= 0 ||
                    string.IsNullOrWhiteSpace(transaction.Currency) ||
                    string.IsNullOrWhiteSpace(transaction.VaultId) ||
                    string.IsNullOrWhiteSpace(transaction.AccountNumber))
                {
                    return Conflict(new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        error = "Persisted payment lacks authoritative amount, currency, source vault, or beneficiary account"
                    });
                }

                if (!await _railEligibility.IsEligibleAsync(
                        settlementRail,
                        transaction.Currency,
                        transaction.BankSwift,
                        ct))
                {
                    return Conflict(new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        error = "Settlement rail is not active and eligible for the persisted payment corridor"
                    });
                }

                // -----------------------------------------------------------------------------
                // PER-PAYMENT APPROVAL GATE (maker-checker). Every force-settle requires an
                // Approved entry in the central approvals queue that matches THIS payment's
                // amount, currency, and beneficiary. No approval / not-yet-approved / wrong
                // amount / already-consumed => fail closed. This is the "gate every payment"
                // control and can never be satisfied by this executor itself — a human approver
                // must have voted it through the queue (BPM-routed).
                // -----------------------------------------------------------------------------
                var approval = await _approvalWorkflow.GetApprovalByPaymentAsync(
                    transaction.PaymentId, transaction.Uetr, ct);
                if (approval is null)
                {
                    return StatusCode(403, new
                    {
                        success = false,
                        correlationId,
                        status = "APPROVAL_REQUIRED",
                        error = "No approval exists for this payment. It must be approved in the approvals queue before force-settle."
                    });
                }
                if (approval.Status != ApprovalStatus.Approved)
                {
                    return StatusCode(403, new
                    {
                        success = false,
                        correlationId,
                        status = "APPROVAL_NOT_GRANTED",
                        approvalStatus = approval.Status.ToString(),
                        error = $"Payment approval is '{approval.Status}', not 'Approved'. Force-settle is blocked."
                    });
                }
                if (approval.Amount != transaction.Amount ||
                    !string.Equals(approval.Currency, transaction.Currency, StringComparison.OrdinalIgnoreCase) ||
                    !string.Equals(approval.ToAddress, transaction.AccountNumber, StringComparison.Ordinal))
                {
                    return Conflict(new
                    {
                        success = false,
                        correlationId,
                        status = "APPROVAL_MISMATCH",
                        error = "The approval does not match the persisted payment amount, currency, or beneficiary. Force-settle is blocked (fail-closed)."
                    });
                }

                var claimStatus = await _executionGuard.TryClaimAsync(idempotencyKey, correlationId, ct);
                if (claimStatus != ForcedSettlementClaimStatus.Claimed)
                {
                    return Conflict(new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        error = claimStatus == ForcedSettlementClaimStatus.AttemptNotFound
                            ? "No persisted forced-settlement attempt matches this request"
                            : "This forced-settlement attempt has already been claimed"
                    });
                }

                var settlementId = $"FORCED-{transaction.Id:N}-{ComputeHash(idempotencyKey)[..12]}";
                var signaturePayload = string.Join('|', new[]
                {
                    settlementId,
                    transaction.PaymentId,
                    transaction.Amount.ToString(System.Globalization.CultureInfo.InvariantCulture),
                    transaction.Currency,
                    settlementRail,
                    correlationId
                });
                var signature = await _lickService.GenerateLickSignatureAsync(
                    signaturePayload,
                    "gfo-settlement",
                    ct);
                if (!signature.Success || string.IsNullOrWhiteSpace(signature.Signature))
                {
                    throw new InvalidOperationException("LICK signing failed for forced settlement");
                }

                var result = await _settlementService.InitiateSettlementAsync(new global::Common.Fabric.Services.SettlementRequest
                {
                    SettlementId = settlementId,
                    KoreId = koreId,
                    SettlementType = "T+0_FORCED_RESETTLE",
                    Amount = transaction.Amount,
                    Currency = transaction.Currency,
                    SourceAccount = transaction.VaultId,
                    DestinationAccount = transaction.AccountNumber,
                    SourceVault = transaction.VaultId,
                    Signatures = new List<global::Common.Fabric.Models.LickSignature>
                    {
                        new()
                        {
                            Payload = signaturePayload,
                            Signature = signature.Signature,
                            SignerId = "gfo-settlement",
                            Timestamp = signature.Timestamp
                        }
                    },
                    RequiredSignatures = 1,
                    Metadata = new Dictionary<string, object>
                    {
                        ["correlationId"] = correlationId,
                        ["idempotencyKey"] = idempotencyKey,
                        ["settlementRail"] = settlementRail,
                        ["bankRequestReference"] = ExtractString(request, "bankRequestReference") ?? string.Empty,
                        ["forcedResettle"] = true
                    }
                }, ct);

                if (!result.Success ||
                    string.IsNullOrWhiteSpace(result.TransactionHash) ||
                    result.SettledAmount != transaction.Amount ||
                    !string.Equals(result.SettledCurrency, transaction.Currency, StringComparison.OrdinalIgnoreCase) ||
                    result.SettledAt == default)
                {
                    throw new InvalidOperationException(
                        string.IsNullOrWhiteSpace(result.ErrorMessage)
                            ? "Settlement service returned incomplete or mismatched execution evidence"
                            : result.ErrorMessage);
                }

                transaction.Status = "SETTLED_CONFIRMED";
                transaction.SettlementReference = result.TransactionHash;
                transaction.SettledAt = result.SettledAt;
                transaction.LastError = null;
                await _dbContext.SaveChangesAsync(ct);

                // Single-use: consume the approval so it can never authorize a second settlement.
                await _approvalWorkflow.MarkApprovalExecutedAsync(approval.RequestId, ct);

                await _auditTrail.LogAsync("GFO.FORCED_SETTLE", new
                {
                    correlationId,
                    settlementId = result.SettlementId,
                    transaction.PaymentId,
                    transaction.Uetr,
                    transaction.Amount,
                    transaction.Currency,
                    settlementRail,
                    settlementReference = result.TransactionHash,
                    result.ComplianceProof,
                    result.ULLBroadcastId,
                    settledAt = result.SettledAt,
                    status = transaction.Status
                });

                return Ok(new
                {
                    success = true,
                    correlationId,
                    status = transaction.Status,
                    amount = result.SettledAmount,
                    currency = result.SettledCurrency,
                    settlementReference = result.TransactionHash,
                    bankSearchableReference = result.SettlementId,
                    settlementTimestampUtc = result.SettledAt,
                    settlementRail,
                    complianceProof = result.ComplianceProof,
                    ullBroadcastId = result.ULLBroadcastId
                });
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogError(ex, "{CorrelationId} forced settlement failed for {KoreId}", correlationId, koreId);
                var errorRouted = await PublishSettlementErrorAsync(
                    "FORCED_SETTLEMENT_FAILED",
                    ex.Message,
                    correlationId,
                    koreId,
                    settlementRail,
                    ct);
                return StatusCode(errorRouted ? 502 : 503, new
                {
                    success = false,
                    correlationId,
                    status = "FAILED",
                    error = "Forced settlement failed",
                    errorEventPublished = errorRouted
                });
            }
        }

        // ==================================================================================
        // FORCED OPERATION #10: FORCED_RELEASE
        // POST /api/v1/vault/force-release
        // ==================================================================================
        /// <summary>Force release funds from vault</summary>
        [HttpPost("/api/v1/vault/force-release")]
        public IActionResult ForcedRelease([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_RELEASE", 10, request, new
            {
                releaseType = "FULL",
                vaultRelease = true,
                released = true,
                releasedAt = DateTime.UtcNow,
                vaultStatus = "RELEASED"
            });
        }

        // ==================================================================================
        // FORCED OPERATION #11: FORCED_CREDIT
        // POST /api/v1/credit/force-credit
        // ==================================================================================
        /// <summary>Force credit to beneficiary account</summary>
        [HttpPost("/api/v1/credit/force-credit")]
        public IActionResult ForcedCredit([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_CREDIT", 11, request, new
            {
                creditType = "IMMEDIATE",
                credited = false,
                creditedAt = DateTime.UtcNow,
                apoState = "UNVERIFIED",
                balanceUpdated = false
            });
        }

        // ==================================================================================
        // FORCED OPERATION #12: FORCED_VALIDATE
        // POST /api/v1/compliance/force-validate
        // ==================================================================================
        /// <summary>Force compliance validation (KYC/AML/Sanctions)</summary>
        [HttpPost("/api/v1/compliance/force-validate")]
        public IActionResult ForcedValidate([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_VALIDATE", 12, request, new
            {
                validationType = "FULL",
                kycValidated = true,
                amlValidated = true,
                sanctionsValidated = true,
                complianceStatus = "CLEARED",
                riskScore = 0
            });
        }

        // ==================================================================================
        // FORCED OPERATION #13: FORCED_INTEGRATE
        // POST /api/v1/integration/force-integrate
        // ==================================================================================
        /// <summary>Force integration with external systems</summary>
        [HttpPost("/api/v1/integration/force-integrate")]
        public IActionResult ForcedIntegrate([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_INTEGRATE", 13, request, new
            {
                integrationTargets = new[] { "SWIFT", "BANK_CORE", "VAULT_SYSTEM", "ULL" },
                integrationType = "FULL",
                integrated = true,
                swiftIntegrated = true,
                bankCoreIntegrated = true,
                vaultSystemIntegrated = true,
                ullIntegrated = true
            });
        }

        // ==================================================================================
        // FORCED OPERATION #14: FORCED_INDEX_RESET (Tail Operation)
        // POST /api/v1/index/force-reset
        // ==================================================================================
        /// <summary>Force reset transaction indices - clears shadow-pending and masked visibility</summary>
        [HttpPost("/api/v1/index/force-reset")]
        public IActionResult ForcedIndexReset([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_INDEX_RESET", 14, request, new
            {
                indexResetType = "FULL",
                resetTargets = new[] { "TRANSACTION_INDEX", "LEDGER_INDEX", "VISIBILITY_INDEX", "SETTLEMENT_INDEX" },
                shadowPendingCleared = true,
                maskedVisibilityCleared = true,
                broadcastFragmentationCleared = true,
                isTailOperation = true
            });
        }

        // ==================================================================================
        // FORCED OPERATION #15: FORCED_NODE_RECALIBRATE (Tail Operation)
        // POST /api/v1/node/force-recalibrate
        // ==================================================================================
        /// <summary>Force recalibrate edge nodes - updates pre-migration routings</summary>
        [HttpPost("/api/v1/node/force-recalibrate")]
        public IActionResult ForcedNodeRecalibrate([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_NODE_RECALIBRATE", 15, request, new
            {
                recalibrationType = "FULL",
                nodeTargets = new[] { "ULL-1", "ULL-2", "ULL-3", "ULL-4", "ULL-5", "ULL-6" },
                edgeNodesRecalibrated = true,
                receiverHandshakeRecalibrated = true,
                preMigrationRoutingsUpdated = true,
                blindSpotsCleared = true,
                isTailOperation = true
            });
        }

        // ==================================================================================
        // FORCED OPERATION #16: FORCED_FINALIZE (Tail Operation - Lock-in Commit)
        // POST /api/v1/finalize/force-commit
        // ==================================================================================
        /// <summary>Force finalize - lock-in commit, CLSL, LCR, SHADE-tag clearance</summary>
        [HttpPost("/api/v1/finalize/force-commit")]
        public IActionResult ForcedFinalize([FromBody] JsonElement request)
        {
            var commitHash = ComputeHash($"FINALIZE-{Guid.NewGuid()}-{DateTime.UtcNow:O}");

            return ExecuteForcedOperation("FORCED_FINALIZE", 16, request, new
            {
                finalizeType = "LOCK_IN_COMMIT",
                clslFinalized = true,
                lcrFinalized = true,
                shadeTagsCleared = true,
                correspondentBankSynced = true,
                tamperLockAnchored = true,
                blockchainAnchored = true,
                finalCommitHash = commitHash,
                isTailOperation = true,
                isLockInCommit = true
            });
        }

        // ==================================================================================
        // FORCED OPERATION #17: FORCED_SYNC
        // POST /api/v1/sync/force-sync
        // ==================================================================================
        /// <summary>Force sync with master vault, ULL, bank systems, and ledgers</summary>
        [HttpPost("/api/v1/sync/force-sync")]
        public IActionResult ForcedSync([FromBody] JsonElement request)
        {
            return ExecuteForcedOperation("FORCED_SYNC", 17, request, new
            {
                syncTargets = new[] { "MASTER_VAULT", "ULL", "BANK_SYSTEMS", "LEDGERS" },
                syncType = "FULL",
                masterVaultSynced = true,
                ullSynced = true,
                bankSystemsSynced = true,
                ledgersSynced = true
            });
        }

        // ==================================================================================
        // FORCED OPERATION #18: FORCED_KIP_RESYNC
        // POST /api/v1/resync/force-resync
        // ==================================================================================
        /// <summary>Force KIP resync with comprehensive PDF generation</summary>
        [HttpPost("/api/v1/resync/force-resync")]
        public async Task<IActionResult> ForcedKipResync([FromBody] JsonElement request, CancellationToken ct)
        {
            var correlationId = ExtractString(request, "correlationId")
                ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
                ?? Guid.NewGuid().ToString("D");
            var koreId = ExtractString(request, "koreId")?.Trim();
            var uetr = ExtractString(request, "uetr")?.Trim();
            var settlementRail = ExtractString(request, "settlementRail")?.Trim()
                ?? ExtractString(request, "railId")?.Trim();
            if (string.IsNullOrWhiteSpace(koreId) ||
                string.IsNullOrWhiteSpace(uetr) ||
                string.IsNullOrWhiteSpace(settlementRail))
            {
                return BadRequest(new
                {
                    success = false,
                    correlationId,
                    status = "REJECTED",
                    error = "koreId, uetr, and settlementRail are required"
                });
            }

            try
            {
                var uetrForms = UetrMatchForms(uetr);
                var transaction = await _dbContext.SettlementTransactions
                    .Where(item => item.PaymentId == koreId || uetrForms.Contains(item.Uetr))
                    .OrderByDescending(item => item.PaymentId == koreId)
                    .FirstOrDefaultAsync(ct);
                if (transaction is null)
                {
                    return NotFound(new
                    {
                        success = false,
                        correlationId,
                        status = "NOT_FOUND",
                        error = "No persisted settlement transaction matches the supplied KoreID and UETR"
                    });
                }
                if (!string.Equals(transaction.PaymentId, koreId, StringComparison.OrdinalIgnoreCase))
                {
                    return Conflict(new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        error = "Supplied KoreID does not match the persisted payment for the given UETR"
                    });
                }
                if (!string.Equals(CanonicalUetrKey(transaction.Uetr), CanonicalUetrKey(uetr), StringComparison.Ordinal))
                {
                    return Conflict(new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        error = "Supplied UETR does not match the persisted payment"
                    });
                }
                // Ledger-persisted settled rows carry status SETTLED; the GFO
                // pipeline stamps SETTLED_CONFIRMED. Both qualify as verified
                // settlement evidence when reference + settled_at are present.
                if (!(string.Equals(transaction.Status, "SETTLED_CONFIRMED", StringComparison.OrdinalIgnoreCase) ||
                      string.Equals(transaction.Status, "SETTLED", StringComparison.OrdinalIgnoreCase)) ||
                    string.IsNullOrWhiteSpace(transaction.SettlementReference) ||
                    transaction.SettledAt is null)
                {
                    return Conflict(new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        error = "Payment does not have verified settlement evidence and cannot be resynced"
                    });
                }
                if (!await _railEligibility.IsEligibleAsync(
                        settlementRail,
                        transaction.Currency,
                        transaction.BankSwift,
                        ct))
                {
                    return Conflict(new
                    {
                        success = false,
                        correlationId,
                        status = "REJECTED",
                        error = "Settlement rail is not active and eligible for the persisted payment corridor"
                    });
                }

                var result = await _kipResync.ResyncPaymentAsync(new global::Common.Fabric.SettlementTruth.KipResyncRequest
                {
                    KoreId = koreId,
                    Uetr = uetr,
                    ResyncMode = "FORCED_SETTLEMENT_RECOVERY",
                    Amount = transaction.Amount,
                    Currency = transaction.Currency
                }, ct);

                var rebuildsComplete = result.MissingStages is null || result.MissingStages.Count == 0 ||
                    (result.RebuildResults is not null && result.RebuildResults.Count == result.MissingStages.Count &&
                     result.RebuildResults.Values.All(rebuild => rebuild.Success));
                if (!result.Success ||
                    string.IsNullOrWhiteSpace(result.ResyncId) ||
                    result.CompletedAt is null ||
                    result.LickAuthentication?.AllVariantsAuthenticated != true ||
                    result.UvActivation?.AllVariantsActivated != true ||
                    result.ArtifactFetch?.Success != true ||
                    !rebuildsComplete ||
                    result.Reconciliation?.Success != true ||
                    result.PdfPack?.Success != true ||
                    (string.IsNullOrWhiteSpace(result.PdfPack.PdfUrl) && string.IsNullOrWhiteSpace(result.PdfPack.PdfPath)))
                {
                    throw new InvalidOperationException(
                        string.IsNullOrWhiteSpace(result.ErrorMessage)
                            ? "KIP resync returned incomplete execution evidence"
                            : result.ErrorMessage);
                }

                transaction.ReconciledAt = result.CompletedAt.Value;
                await _dbContext.SaveChangesAsync(ct);
                await _auditTrail.LogAsync("GFO.FORCED_KIP_RESYNC", new
                {
                    correlationId,
                    transaction.PaymentId,
                    transaction.Uetr,
                    settlementRail,
                    result.ResyncId,
                    result.CompletedAt,
                    artifactsFound = result.ArtifactFetch.ArtifactsFound,
                    reconciliationChecks = result.Reconciliation.Checks.Count,
                    pdfUrl = result.PdfPack.PdfUrl,
                    pdfPath = result.PdfPack.PdfPath
                });

                return Ok(new
                {
                    success = true,
                    correlationId,
                    status = "COMPLETED",
                    timestampUtc = result.CompletedAt,
                    resyncId = result.ResyncId,
                    settlementRail,
                    artifactsFound = result.ArtifactFetch.ArtifactsFound,
                    reconciliationChecks = result.Reconciliation.Checks.Count,
                    pdfUrl = result.PdfPack.PdfUrl,
                    pdfPath = result.PdfPack.PdfPath
                });
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogError(ex, "{CorrelationId} forced KIP resync failed for {KoreId}", correlationId, koreId);
                var errorRouted = await PublishSettlementErrorAsync(
                    "FORCED_KIP_RESYNC_FAILED",
                    ex.Message,
                    correlationId,
                    koreId,
                    settlementRail,
                    ct);
                return StatusCode(errorRouted ? 502 : 503, new
                {
                    success = false,
                    correlationId,
                    status = "FAILED",
                    error = "Forced KIP resync failed",
                    errorEventPublished = errorRouted
                });
            }
        }

        // ==================================================================================
        // FORCED OPERATION #19: FORCED_ESCROW_RELEASE
        // POST /api/v1/escrow/force-release
        // ==================================================================================
        /// <summary>Force escrow release with smart contract conclusion</summary>
        [HttpPost("/api/v1/escrow/force-release")]
        public IActionResult ForcedEscrowRelease([FromBody] JsonElement request)
        {
            var anchorHash = ComputeHash($"ESCROW-RELEASE-{Guid.NewGuid()}-{DateTime.UtcNow:O}");

            return ExecuteForcedOperation("FORCED_ESCROW_RELEASE", 19, request, new
            {
                escrowReleaseType = "FULL",
                smartContractConcluded = true,
                tamperLockAnchored = true,
                blockchainAnchorHash = anchorHash,
                escrowStatus = "RELEASED",
                releasedAt = DateTime.UtcNow
            });
        }

        // ==================================================================================
        // ADDITIONAL ENDPOINTS - Visibility confirm, health
        // ==================================================================================
        /// <summary>POST /api/v1/visibility/confirm - Confirm visibility state</summary>
        [HttpPost("/api/v1/visibility/confirm")]
        public IActionResult VisibilityConfirm([FromBody] JsonElement request)
        {
            var operationId = GenerateOperationId("VIS-CONFIRM");
            _logger.LogInformation("[GFO-VISIBILITY] Confirming visibility. OperationId: {OperationId}", operationId);

            // Truth fix: no LICK/UV verification or spendability check is performed
            // here, so none may be claimed. This records the confirmation request
            // only; funds state is reported as unverified.
            return Ok(new
            {
                success = true,
                operationId,
                operation = "VISIBILITY_CONFIRM",
                recorded = true,
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                fundsVisible = false,
                fundsSpendable = false,
                lickAuthenticated = false,
                uvVerified = false,
                evidenceClass = "NONE",
                status = "RECORDED_UNVERIFIED",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>POST /api/v1/broadcast/verify-all - Verify all ULL broadcasts delivered</summary>
        [HttpPost("/api/v1/broadcast/verify-all")]
        public IActionResult BroadcastVerifyAll([FromBody] JsonElement request)
        {
            var operationId = GenerateOperationId("BROADCAST-VERIFY");
            _logger.LogInformation("[GFO-BROADCAST] Verifying all broadcasts. OperationId: {OperationId}", operationId);

            // Truth fix: no broadcast delivery receipts exist to verify against, so
            // every target is reported UNVERIFIED rather than VERIFIED.
            var verificationResults = UllBroadcastTargets.Select(target => new
            {
                target,
                status = "UNVERIFIED",
                verifiedAt = (DateTime?)null,
                broadcastIntegrity = "NOT_EVIDENCED",
                latencyMs = (int?)null
            }).ToArray();

            return Ok(new
            {
                success = true,
                operationId,
                operation = "BROADCAST_VERIFY_ALL",
                targets = UllBroadcastTargets,
                totalTargets = UllBroadcastTargets.Length,
                verified = 0,
                failed = 0,
                unverified = UllBroadcastTargets.Length,
                verificationResults,
                lickAuthenticated = false,
                uvVerified = false,
                evidenceClass = "NONE",
                status = "NOT_EVIDENCED",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>GET /api/v1/gfo-ops/health - Health check</summary>
        [HttpGet("health")]
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }
        /// <summary>GET /api/v1/gfo-ops/readiness - Readiness probe</summary>
        [HttpGet("readiness")]
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }

        // ==================================================================================
        // SHARED EXECUTION LOGIC
        // ==================================================================================

        private async Task<IActionResult> ExecuteForcedOperationAsync(string operationName, int opNumber, JsonElement request, object operationSpecific, CancellationToken ct)
        {
            var operationId = GenerateOperationId(operationName);
            var timestamp = DateTime.UtcNow;

            // Extract transaction identifiers from request
            var transactionId = ExtractString(request, "transactionId");
            var koreId = ExtractString(request, "koreId");
            var uetr = ExtractString(request, "uetr");
            var amount = ExtractDecimal(request, "amount");
            var currency = ExtractString(request, "currency") ?? "USD";
            var sessionId = ExtractString(request, "sessionId");

            // Generate real LICK signature via service
            var lickPayload = $"{operationName}:{transactionId}:{koreId}:{uetr}:{amount}:{currency}:{timestamp:O}";
            var lickResult = await _lickService.GenerateLickSignatureAsync(lickPayload, "gfo-ops", ct);

            _logger.LogInformation(
                "[GFO-OP-{OpNumber}] {Operation} executed for TxId={TransactionId}, KoreId={KoreId}. OpId={OperationId}",
                opNumber, operationName, transactionId, koreId, operationId);

            await _auditTrail.LogAsync($"GFO.{operationName}", new
            {
                operationId,
                opNumber,
                transactionId,
                koreId,
                uetr,
                amount,
                currency,
                sessionId,
                lickAuthenticated = lickResult.Success,
                timestamp
            });

            var isTailOp = opNumber >= 14 && opNumber <= 16;

            // TRUTH FIX (W3): this helper previously returned success/EXECUTED with
            // fabricated per-operation results (glPosted, credited, reconciled,
            // blockchainAnchored, SPENDABLE) for operations that touched no ledger,
            // rail, vault, or evidence store. No real backend performs these forced
            // operations, so the only truthful response is a refusal. The operation
            // id, LICK signature and audit record are still produced so the attempt
            // is fully evidenced — but nothing is claimed as executed.
            _logger.LogWarning(
                "[GFO-OP-{OpNumber}] {Operation} refused: no evidenced backend. OpId={OperationId}",
                opNumber, operationName, operationId);

            await _auditTrail.LogAsync($"GFO.{operationName}.Refused", new
            {
                operationId,
                opNumber,
                transactionId,
                koreId,
                uetr,
                amount,
                currency,
                sessionId,
                lickAuthenticated = lickResult.Success,
                refusal = "FORCED_OPERATION_NOT_EVIDENCED",
                timestamp
            });

            return StatusCode(501, new
            {
                success = false,
                operationId,
                operation = operationName,
                opNumber,
                totalOps = 19,
                transactionId,
                koreId,
                uetr,
                amount,
                currency,
                sessionId,
                error = "FORCED_OPERATION_NOT_EVIDENCED",
                message = "No evidenced backend performs this forced operation; no ledger, rail, vault, or visibility state was changed and no settlement/credit/posting/finality is claimed.",
                evidenceClass = "NONE",
                isSimulated = false,
                status = "NOT_WIRED",
                executedAt = (DateTime?)null
            });
        }

        private IActionResult ExecuteForcedOperation(string operationName, int opNumber, JsonElement request, object operationSpecific)
        {
            return ExecuteForcedOperationAsync(operationName, opNumber, request, operationSpecific, HttpContext.RequestAborted).GetAwaiter().GetResult();
        }

        private async Task<bool> PublishSettlementErrorAsync(
            string code,
            string message,
            string correlationId,
            string? koreId,
            string? settlementRail,
            CancellationToken ct)
        {
            try
            {
                await _eventPublisher.PublishAsync("korenet-settlement-errors", new
                {
                    correlationId,
                    causationId = correlationId,
                    tenantId = User.FindFirst("tenantId")?.Value ?? "unknown",
                    severity = "HIGH",
                    topic = "korenet-settlement-errors",
                    source = "KoreNet.API.GfoForcedOperationsController",
                    timestamp = DateTime.UtcNow,
                    error = new { code, message, category = "settlement" },
                    context = new { koreId, settlementRail }
                }, ct);
                return true;
            }
            catch (Exception publishException) when (publishException is not OperationCanceledException)
            {
                _logger.LogCritical(
                    publishException,
                    "{CorrelationId} failed to publish forced-settlement error to korenet-settlement-errors",
                    correlationId);
                return false;
            }
        }

        private async Task<IActionResult> GetPaymentsByStateAsync(string stateName, params string[] statusValues)
        {
            var items = await _dbContext.SettlementTransactions
                .Where(t => statusValues.Contains(t.Status))
                .OrderByDescending(t => t.CreatedAt)
                .Take(500)
                .Select(t => new { t.Id, t.PaymentId, t.Status, t.Amount, t.Currency, t.CreatedAt })
                .ToListAsync();

            return Ok(new
            {
                items,
                total = items.Count,
                state = stateName,
                timestamp = DateTime.UtcNow
            });
        }

        // ==================================================================================
        // HELPER METHODS
        // ==================================================================================

        private static string GenerateOperationId(string prefix)
        {
            var bytes = new byte[4];
            RandomNumberGenerator.Fill(bytes);
            return $"{prefix}-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(bytes).ToUpper()}";
        }

        private static string ComputeHmac(string payload, string variant)
        {
            var key = Encoding.UTF8.GetBytes($"korenet-lick-{variant}-7.7.7");
            using var hmac = new HMACSHA256(key);
            var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToHexString(hash).ToLowerInvariant()[..16];
        }

        private static string ComputeHash(string input)
        {
            var hash = SHA256.HashData(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash).ToLowerInvariant();
        }

        private static string? ExtractString(JsonElement element, string propertyName)
        {
            if (element.TryGetProperty(propertyName, out var prop) && prop.ValueKind == JsonValueKind.String)
                return prop.GetString();
            // Try camelCase and PascalCase variants
            var pascal = char.ToUpper(propertyName[0]) + propertyName[1..];
            if (element.TryGetProperty(pascal, out var pascalProp) && pascalProp.ValueKind == JsonValueKind.String)
                return pascalProp.GetString();
            return null;
        }

        private static decimal ExtractDecimal(JsonElement element, string propertyName)
        {
            if (element.TryGetProperty(propertyName, out var prop))
            {
                if (prop.ValueKind == JsonValueKind.Number)
                    return prop.GetDecimal();
            }
            var pascal = char.ToUpper(propertyName[0]) + propertyName[1..];
            if (element.TryGetProperty(pascal, out var pascalProp))
            {
                if (pascalProp.ValueKind == JsonValueKind.Number)
                    return pascalProp.GetDecimal();
            }
            return 0;
        }

        /// <summary>
        /// Canonical comparison key for a UETR: strips the urn:uuid: envelope and
        /// dashes, lowercases. Equivalent representations (dashed UUID, 32-hex,
        /// urn:uuid:) map to one key. Non-UUID identifiers (e.g. KORE-INT-UETR-*)
        /// fall through to lowercase-raw matching.
        /// </summary>
        private static string? CanonicalUetrKey(string? raw) => KoreReconcile.Core.Validation.UetrValidator.CanonicalKey(raw);

        /// <summary>
        /// All persisted spellings a supplied UETR may take in the ledger, for
        /// SQL-translatable matching (stored Uetr values are dashless hex,
        /// dashed UUID, or internal identifiers).
        /// </summary>
        private static List<string> UetrMatchForms(string? raw) => KoreReconcile.Core.Validation.UetrValidator.MatchForms(raw);
    }
}
