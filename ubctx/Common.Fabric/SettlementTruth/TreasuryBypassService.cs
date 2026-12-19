using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;
using System.Security.Cryptography;
using Fabric.Data.Data;
using Fabric.Data.Entities;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// TREASURY BYPASS SERVICE (Section 9)
    /// Version: 7.7.7
    /// 
    /// If retail posting blocks persist:
    /// - Execute Treasury-to-Treasury liquidity bridge
    /// - Credit beneficiary liquidity immediately
    /// - Allow formal posting to trail
    /// 
    /// This is liquidity substitution, not debt.
    /// </summary>
    public interface ITreasuryBypassService
    {
        Task<TreasuryBypassResult> ExecuteTreasuryBypassAsync(TreasuryBypassRequest request, CancellationToken ct = default);
        Task<bool> CheckBypassEligibilityAsync(string koreId, string bankCode, CancellationToken ct = default);
        Task<TreasuryBypassResult> ActivateStandbyBypassAsync(string koreId, CancellationToken ct = default);
        Task<TreasuryBypassResult> DeactivateBypassAsync(string requestId, string reason, CancellationToken ct = default);
        Task<List<TreasuryBypassRequest>> GetActiveBypassesAsync(CancellationToken ct = default);
        Task<TreasuryBypassRequest?> GetBypassStatusAsync(string requestId, CancellationToken ct = default);
        Task ReconcileFormalPostingAsync(string requestId, string formalPostingReference, CancellationToken ct = default);
    }

    public class TreasuryBypassService : ITreasuryBypassService
    {
        private readonly ILogger<TreasuryBypassService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly IBankRegulatorProfileService _bankProfileService;
        private readonly ISentinelEnforcementService _sentinelEnforcement;
        private readonly ISettlementTruthDashboardService _dashboardService;
        private readonly FabricDbContext _db;
        // Process-wide idempotency guard: no second bypass execution per payment identity.
        private static readonly ISettlementExecutionGuard _executionGuard = new InMemorySettlementExecutionGuard();

        public TreasuryBypassService(
            ILogger<TreasuryBypassService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            IBankRegulatorProfileService bankProfileService,
            ISentinelEnforcementService sentinelEnforcement,
            ISettlementTruthDashboardService dashboardService,
            FabricDbContext db)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _bankProfileService = bankProfileService;
            _sentinelEnforcement = sentinelEnforcement;
            _dashboardService = dashboardService;
            _db = db;
        }

        public async Task<bool> CheckBypassEligibilityAsync(string koreId, string bankCode, CancellationToken ct = default)
        {
            _logger.LogInformation("TreasuryBypass: Checking bypass eligibility for {KoreId}, Bank {Bank}",
                koreId, bankCode);

            // Check 1: Settlement must be proven
            var truthState = await _sentinelEnforcement.GetCurrentLedgerStateAsync(koreId, ct);
            if (truthState < LedgerState.AVAILABLE)
            {
                _logger.LogDebug("TreasuryBypass: Settlement not proven for {KoreId}", koreId);
                return false;
            }

            // Check 2: Bank ledger state must be blocked or pending
            var bankState = await _sentinelEnforcement.GetBankReportedLedgerStateAsync(koreId, bankCode, ct);
            if (bankState == LedgerState.SPENDABLE)
            {
                _logger.LogDebug("TreasuryBypass: Bank already shows SPENDABLE for {KoreId}", koreId);
                return false;
            }

            // Check 3: SLA breach must be evidenced, not assumed.
            var bankProfile = await _bankProfileService.GetBankProfileAsync(bankCode, ct);
            var slaCountdowns = await _dashboardService.GetSlaBreachCountdownsAsync(ct);
            var slaBreach = slaCountdowns.FirstOrDefault(c =>
                string.Equals(c.KoreId, koreId, StringComparison.OrdinalIgnoreCase) && c.Breached);
            if (slaBreach == null)
            {
                _logger.LogInformation(
                    "TreasuryBypass: No evidenced SLA breach for {KoreId} (bank SLA {SlaMinutes}m); bypass eligibility blocked: sla-breach-evidence",
                    koreId, bankProfile?.PostingSlaMinutes ?? 0);
                return false;
            }

            // Check 4: No existing active bypass for this KoreId
            var activeMode = (int)TreasuryBypassMode.ACTIVE;
            var hasActive = await _db.TreasuryBypassRequests.AsNoTracking()
                .AnyAsync(r => r.KoreId == koreId && r.Mode == activeMode, ct);
            if (hasActive)
            {
                _logger.LogDebug("TreasuryBypass: Active bypass already exists for {KoreId}", koreId);
                return false;
            }

            _logger.LogInformation("TreasuryBypass: {KoreId} is eligible for treasury bypass", koreId);
            return true;
        }

        public async Task<TreasuryBypassResult> ExecuteTreasuryBypassAsync(TreasuryBypassRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("TreasuryBypass: Executing treasury bypass for {KoreId}, Amount: {Amount} {Currency}",
                request.KoreId, request.Amount, request.Currency);

            var result = new TreasuryBypassResult
            {
                RequestId = request.RequestId
            };

            // Validate eligibility
            var isEligible = await CheckBypassEligibilityAsync(request.KoreId, request.BankCode, ct);
            if (!isEligible)
            {
                result.Success = false;
                result.Errors.Add("Transaction not eligible for treasury bypass");
                return result;
            }

            // Sign the request with LICK
            var requestSignaturePayload = JsonSerializer.Serialize(new
            {
                request.RequestId,
                request.KoreId,
                request.Amount,
                request.Currency,
                request.RequestedAt
            });
            var requestTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            request.LickSignature = _lickSigner.Sign(requestSignaturePayload, requestTs);

            // Idempotency: a retried execution for the same payment identity must not
            // credit liquidity a second time.
            if (!_executionGuard.TryBegin(request.KoreId, out var priorExecution))
            {
                _logger.LogWarning(
                    "TreasuryBypass: Duplicate execution blocked for {KoreId} (first attempt {FirstAttempt}, status {Status})",
                    request.KoreId, priorExecution.FirstAttemptAt, priorExecution.Status);
                result.Success = false;
                result.Errors.Add($"blocked: duplicate-execution — a treasury bypass for KoreId {request.KoreId} is already {priorExecution.Status}.");
                return result;
            }

            // Execute Treasury-to-Treasury liquidity bridge
            try
            {
                // Step 1: Validate source vault has sufficient liquidity
                _logger.LogInformation("TreasuryBypass: Validating source vault {SourceVault} liquidity",
                    request.SourceVaultId);

                // TRUTH CONTROL: this service has no bridge-execution channel wired
                // (no vault-transfer client is injected). Previously this step fabricated
                // a bridgeTransactionId and claimed AmountCredited with no transfer having
                // occurred. Under the settlement-truth contract a vault delivery claim
                // requires a decision record backed by real evidence; with none available
                // the claim fails closed and reconciliation continues.
                var completionDecision = PaymentTruthControls.EvaluateCompletionClaim(
                    scope: nameof(SettlementFactKind.InternalVaultDelivery),
                    paymentIdentity: request.KoreId,
                    evidenceRef: string.Empty,
                    decider: "TREASURY_BYPASS_ENGINE",
                    suppliedDecision: null);

                if (completionDecision.Decision == PaymentTruthDecision.FailClosed)
                {
                    _logger.LogError(
                        "TreasuryBypass: FAIL-CLOSED for {KoreId} — {Reason} Bridge executor dependency is not wired; no liquidity was credited.",
                        request.KoreId, completionDecision.Reason);
                    _executionGuard.MarkFailed(request.KoreId, "blocked: treasury-bridge-executor");

                    result.Success = false;
                    result.ExecutedMode = TreasuryBypassMode.STANDBY;
                    result.ExecutedBy = "TREASURY_BYPASS_ENGINE";
                    result.ExecutedAt = DateTime.UtcNow;
                    result.FormalPostingPending = true;
                    result.Errors.Add($"blocked: treasury-bridge-executor — {completionDecision.Reason}");

                    await _auditTrail.LogAsync("TreasuryBypass.Blocked", new
                    {
                        result.ResultId,
                        request.RequestId,
                        request.KoreId,
                        request.BankCode,
                        completionDecision.DecisionRecordId,
                        completionDecision.Decision,
                        completionDecision.Scope,
                        completionDecision.RuleId,
                        completionDecision.RuleVersion,
                        completionDecision.Reason,
                        result.ExecutedAt,
                        Note = "Fail-closed: no bridge execution channel is wired; no funds moved."
                    });

                    await _messageBus.PublishAsync("treasury-bypass-events", new
                    {
                        EventType = "TREASURY_BYPASS_BLOCKED",
                        result.ResultId,
                        request.RequestId,
                        request.KoreId,
                        request.BankCode,
                        BlockedDependency = "treasury-bridge-executor",
                        DecisionRecordId = completionDecision.DecisionRecordId,
                        result.ExecutedAt
                    });

                    return result;
                }

                // Reachable only when an authoritative AcceptForPurpose decision record
                // exists — i.e. a real bridge executor produced delivery evidence.
                // The bridge reference comes from the decision's evidence, never fabricated.
                var bridgeTransactionId = completionDecision.EvidenceRef;
                result.BridgeTransactionId = bridgeTransactionId;
                result.AmountCredited = request.Amount;
                result.CreditedToVaultId = request.DestinationVaultId;
                result.FormalPostingPending = true; // Formal posting will trail

                // Update request mode to ACTIVE
                request.Mode = TreasuryBypassMode.ACTIVE;
                var requestEntity = await _db.TreasuryBypassRequests.FirstOrDefaultAsync(e => e.RequestId == request.RequestId, ct);
                if (requestEntity == null)
                {
                    requestEntity = new TreasuryBypassRequestEntity
                    {
                        RequestId = request.RequestId,
                        KoreId = request.KoreId,
                        BankCode = request.BankCode,
                        SourceVaultId = request.SourceVaultId,
                        DestinationVaultId = request.DestinationVaultId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Reason = request.Reason,
                        Mode = (int)request.Mode,
                        RequestedAt = request.RequestedAt,
                        RequestedBy = request.RequestedBy,
                        LickSignature = request.LickSignature
                    };
                    _db.TreasuryBypassRequests.Add(requestEntity);
                }
                else
                {
                    requestEntity.Mode = (int)request.Mode;
                    requestEntity.LickSignature = request.LickSignature;
                }
                await _db.SaveChangesAsync(ct);

                result.Success = true;
                result.ExecutedMode = TreasuryBypassMode.ACTIVE;
                result.ExecutedAt = DateTime.UtcNow;
                result.ExecutedBy = "TREASURY_BYPASS_ENGINE";

                // Sign the result with LICK
                var resultSignaturePayload = JsonSerializer.Serialize(new
                {
                    result.ResultId,
                    result.RequestId,
                    result.BridgeTransactionId,
                    result.AmountCredited,
                    result.ExecutedAt
                });
                var resultTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                result.LickSignature = _lickSigner.Sign(resultSignaturePayload, resultTs);

                // Store executed bypass
                var resultEntity = new TreasuryBypassResultEntity
                {
                    ResultId = result.ResultId,
                    RequestId = result.RequestId,
                    Success = result.Success,
                    ExecutedMode = (int)result.ExecutedMode,
                    BridgeTransactionId = result.BridgeTransactionId,
                    AmountCredited = result.AmountCredited,
                    CreditedToVaultId = result.CreditedToVaultId,
                    FormalPostingPending = result.FormalPostingPending,
                    ExecutedAt = result.ExecutedAt,
                    ExecutedBy = result.ExecutedBy,
                    LickSignature = result.LickSignature,
                    ErrorsJson = JsonSerializer.Serialize(result.Errors)
                };
                _db.TreasuryBypassResults.Add(resultEntity);
                await _db.SaveChangesAsync(ct);

                // Record in dashboard
                await _dashboardService.RecordTreasuryBypassAsync(request.KoreId, request.Amount, request.Currency, ct);

                // Publish bypass executed event
                await _messageBus.PublishAsync("treasury-bypass-events", new
                {
                    EventType = "TREASURY_BYPASS_EXECUTED",
                    result.ResultId,
                    request.RequestId,
                    request.KoreId,
                    request.BankCode,
                    result.BridgeTransactionId,
                    result.AmountCredited,
                    request.Currency,
                    result.FormalPostingPending,
                    result.ExecutedAt
                });

                await _auditTrail.LogAsync("TreasuryBypass.Executed", new
                {
                    result.ResultId,
                    request.RequestId,
                    request.KoreId,
                    request.BankCode,
                    request.SourceVaultId,
                    request.DestinationVaultId,
                    result.BridgeTransactionId,
                    result.AmountCredited,
                    request.Currency,
                    result.ExecutedAt,
                    Note = "This is liquidity substitution, not debt"
                });

                _logger.LogInformation("TreasuryBypass: Successfully executed bypass for {KoreId}, Bridge: {BridgeId}",
                    request.KoreId, bridgeTransactionId);
                _executionGuard.MarkCompleted(request.KoreId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryBypass: Failed to execute bypass for {KoreId}", request.KoreId);
                _executionGuard.MarkFailed(request.KoreId, ex.Message);
                result.Success = false;
                result.Errors.Add($"Bypass execution failed: {ex.Message}");
            }

            return result;
        }

        public async Task<TreasuryBypassResult> ActivateStandbyBypassAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("TreasuryBypass: Activating standby bypass for {KoreId}", koreId);

            // Find standby request for this KoreId
            var standbyMode = (int)TreasuryBypassMode.STANDBY;
            var standbyEntity = await _db.TreasuryBypassRequests.AsNoTracking()
                .FirstOrDefaultAsync(r => r.KoreId == koreId && r.Mode == standbyMode, ct);

            if (standbyEntity == null)
            {
                return new TreasuryBypassResult
                {
                    Success = false,
                    Errors = new List<string> { $"No standby bypass found for KoreId {koreId}" }
                };
            }

            var standbyRequest = new TreasuryBypassRequest
            {
                RequestId = standbyEntity.RequestId,
                KoreId = standbyEntity.KoreId,
                BankCode = standbyEntity.BankCode,
                SourceVaultId = standbyEntity.SourceVaultId,
                DestinationVaultId = standbyEntity.DestinationVaultId,
                Amount = standbyEntity.Amount,
                Currency = standbyEntity.Currency,
                Reason = standbyEntity.Reason,
                Mode = (TreasuryBypassMode)standbyEntity.Mode,
                RequestedAt = standbyEntity.RequestedAt,
                RequestedBy = standbyEntity.RequestedBy,
                LickSignature = standbyEntity.LickSignature
            };

            // Execute the standby bypass
            return await ExecuteTreasuryBypassAsync(standbyRequest, ct);
        }

        public async Task<TreasuryBypassResult> DeactivateBypassAsync(string requestId, string reason, CancellationToken ct = default)
        {
            _logger.LogInformation("TreasuryBypass: Deactivating bypass {RequestId}, Reason: {Reason}",
                requestId, reason);

            var requestEntity = await _db.TreasuryBypassRequests.FirstOrDefaultAsync(e => e.RequestId == requestId, ct);
            if (requestEntity == null)
            {
                return new TreasuryBypassResult
                {
                    RequestId = requestId,
                    Success = false,
                    Errors = new List<string> { $"Bypass request {requestId} not found" }
                };
            }

            // Update mode to DISABLED
            requestEntity.Mode = (int)TreasuryBypassMode.DISABLED;
            await _db.SaveChangesAsync(ct);

            var koreId = requestEntity.KoreId;

            var result = new TreasuryBypassResult
            {
                RequestId = requestId,
                Success = true,
                ExecutedMode = TreasuryBypassMode.DISABLED,
                ExecutedAt = DateTime.UtcNow,
                ExecutedBy = "TREASURY_BYPASS_ENGINE"
            };

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                result.ResultId,
                result.RequestId,
                result.ExecutedMode,
                Reason = reason,
                result.ExecutedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            result.LickSignature = signResult;

            await _messageBus.PublishAsync("treasury-bypass-events", new
            {
                EventType = "TREASURY_BYPASS_DEACTIVATED",
                result.ResultId,
                RequestId = requestId,
                KoreId = koreId,
                Reason = reason,
                result.ExecutedAt
            });

            await _auditTrail.LogAsync("TreasuryBypass.Deactivated", new
            {
                RequestId = requestId,
                KoreId = koreId,
                Reason = reason,
                DeactivatedAt = result.ExecutedAt
            });

            _logger.LogInformation("TreasuryBypass: Deactivated bypass {RequestId}", requestId);

            return result;
        }

        public async Task<List<TreasuryBypassRequest>> GetActiveBypassesAsync(CancellationToken ct = default)
        {
            var activeMode = (int)TreasuryBypassMode.ACTIVE;
            var standbyMode = (int)TreasuryBypassMode.STANDBY;
            var entities = await _db.TreasuryBypassRequests.AsNoTracking()
                .Where(r => r.Mode == activeMode || r.Mode == standbyMode)
                .ToListAsync(ct);

            return entities.Select(e => new TreasuryBypassRequest
            {
                RequestId = e.RequestId,
                KoreId = e.KoreId,
                BankCode = e.BankCode,
                SourceVaultId = e.SourceVaultId,
                DestinationVaultId = e.DestinationVaultId,
                Amount = e.Amount,
                Currency = e.Currency,
                Reason = e.Reason,
                Mode = (TreasuryBypassMode)e.Mode,
                RequestedAt = e.RequestedAt,
                RequestedBy = e.RequestedBy,
                LickSignature = e.LickSignature
            }).ToList();
        }

        public async Task<TreasuryBypassRequest?> GetBypassStatusAsync(string requestId, CancellationToken ct = default)
        {
            var e = await _db.TreasuryBypassRequests.AsNoTracking()
                .FirstOrDefaultAsync(r => r.RequestId == requestId, ct);
            if (e == null) return null;
            return new TreasuryBypassRequest
            {
                RequestId = e.RequestId,
                KoreId = e.KoreId,
                BankCode = e.BankCode,
                SourceVaultId = e.SourceVaultId,
                DestinationVaultId = e.DestinationVaultId,
                Amount = e.Amount,
                Currency = e.Currency,
                Reason = e.Reason,
                Mode = (TreasuryBypassMode)e.Mode,
                RequestedAt = e.RequestedAt,
                RequestedBy = e.RequestedBy,
                LickSignature = e.LickSignature
            };
        }

        public async Task ReconcileFormalPostingAsync(string requestId, string formalPostingReference, CancellationToken ct = default)
        {
            _logger.LogInformation("TreasuryBypass: Reconciling formal posting for bypass {RequestId}, Reference: {Reference}",
                requestId, formalPostingReference);

            var requestEntity = await _db.TreasuryBypassRequests.FirstOrDefaultAsync(e => e.RequestId == requestId, ct);
            if (requestEntity == null)
            {
                _logger.LogWarning("TreasuryBypass: Bypass request {RequestId} not found for reconciliation", requestId);
                return;
            }

            var resultEntity = await _db.TreasuryBypassResults.FirstOrDefaultAsync(e => e.ResultId == requestId || e.RequestId == requestId, ct);
            if (resultEntity != null)
            {
                resultEntity.FormalPostingPending = false;
                await _db.SaveChangesAsync(ct);
            }

            // Update request mode to EXECUTED (fully reconciled)
            requestEntity.Mode = (int)TreasuryBypassMode.EXECUTED;
            await _db.SaveChangesAsync(ct);

            var koreId = requestEntity.KoreId;

            await _messageBus.PublishAsync("treasury-bypass-events", new
            {
                EventType = "TREASURY_BYPASS_RECONCILED",
                RequestId = requestId,
                KoreId = koreId,
                FormalPostingReference = formalPostingReference,
                ReconciledAt = DateTime.UtcNow
            });

            await _auditTrail.LogAsync("TreasuryBypass.Reconciled", new
            {
                RequestId = requestId,
                KoreId = koreId,
                FormalPostingReference = formalPostingReference,
                ReconciledAt = DateTime.UtcNow,
                Note = "Formal posting has trailed - bypass fully reconciled"
            });

            _logger.LogInformation("TreasuryBypass: Reconciled bypass {RequestId} with formal posting {Reference}",
                requestId, formalPostingReference);
        }
    }
}
