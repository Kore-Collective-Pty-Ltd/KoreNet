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
    /// CREDIT LINE GOVERNANCE SERVICE (Section 10)
    /// Version: 7.7.7
    /// 
    /// IF Settlement_Status == PROVEN
    /// AND Acceleration_Window &lt; 48h
    /// THEN
    ///   BLOCK Long_Term_Credit
    /// END
    /// 
    /// Bridge credit only:
    /// - Short tenor
    /// - Fully secured
    /// - Auto-cancel on posting
    /// 
    /// Debt-kill strategy preserved.
    /// </summary>
    public interface ICreditLineGovernanceService
    {
        Task<CreditLineEvaluationResult> EvaluateCreditLineAsync(string koreId, CancellationToken ct = default);
        Task<CreditLineGovernanceRule> GetActiveRuleAsync(string koreId, CancellationToken ct = default);
        Task<bool> IsLongTermCreditBlockedAsync(string koreId, CancellationToken ct = default);
        Task<bool> IsBridgeCreditAllowedAsync(string koreId, CancellationToken ct = default);
        Task<BridgeCreditApproval> ApproveBridgeCreditAsync(string koreId, decimal amount, string currency, int tenorHours, CancellationToken ct = default);
        Task<bool> AutoCancelBridgeCreditOnPostingAsync(string koreId, string postingReference, CancellationToken ct = default);
        Task<List<BridgeCreditApproval>> GetActiveBridgeCreditsAsync(CancellationToken ct = default);
        Task<DebtKillStrategyStatus> GetDebtKillStrategyStatusAsync(string koreId, CancellationToken ct = default);
    }

    public class BridgeCreditApproval
    {
        public string ApprovalId { get; set; } = $"BCA-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public int TenorHours { get; set; }
        public string Tenor { get; set; } = "SHORT"; // SHORT, MEDIUM
        public bool FullySecured { get; set; } = true;
        public bool AutoCancelOnPosting { get; set; } = true;
        public bool IsActive { get; set; } = true;
        public DateTime ApprovedAt { get; set; } = DateTime.UtcNow;
        public DateTime ExpiresAt { get; set; }
        public DateTime? CancelledAt { get; set; }
        public string? CancellationReason { get; set; }
        public string LickSignature { get; set; } = string.Empty;
    }

    public class DebtKillStrategyStatus
    {
        public string StatusId { get; set; } = $"DKS-{DateTime.UtcNow:yyyyMMddHHmmss}";
        public string KoreId { get; set; } = string.Empty;
        public bool StrategyActive { get; set; }
        public bool LeveragePreserved { get; set; }
        public bool UnnecessaryDebtKilled { get; set; }
        public decimal TotalDebtAvoided { get; set; }
        public int BridgeCreditsUsed { get; set; }
        public int BridgeCreditsCancelled { get; set; }
        public string StrategyOutcome { get; set; } = string.Empty;
        public DateTime EvaluatedAt { get; set; } = DateTime.UtcNow;
        public string LickSignature { get; set; } = string.Empty;
    }

    public class CreditLineGovernanceService : ICreditLineGovernanceService
    {
        private readonly ILogger<CreditLineGovernanceService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly ISentinelEnforcementService _sentinelEnforcement;
        private readonly FabricDbContext _db;

        private const int DEFAULT_ACCELERATION_WINDOW_HOURS = 48;
        private const int MAX_BRIDGE_CREDIT_TENOR_HOURS = 72;

        public CreditLineGovernanceService(
            ILogger<CreditLineGovernanceService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            ISentinelEnforcementService sentinelEnforcement,
            FabricDbContext db)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _sentinelEnforcement = sentinelEnforcement;
            _db = db;
        }

        public async Task<CreditLineEvaluationResult> EvaluateCreditLineAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("CreditLineGovernance: Evaluating credit line for {KoreId}", koreId);

            var result = new CreditLineEvaluationResult
            {
                KoreId = koreId
            };

            // Get current ledger state to determine settlement status
            var ledgerState = await _sentinelEnforcement.GetCurrentLedgerStateAsync(koreId, ct);

            // Determine settlement status based on ledger state
            if (ledgerState >= LedgerState.AVAILABLE)
            {
                result.SettlementStatus = SettlementStatus.SETTLEMENT_PROVEN;

                // Track settlement proven time
                if (!await _db.SettlementProvenTimes.AsNoTracking().AnyAsync(e => e.KoreId == koreId, ct))
                {
                    _db.SettlementProvenTimes.Add(new SettlementProvenTimeEntity { KoreId = koreId, ProvenAt = DateTime.UtcNow });
                    await _db.SaveChangesAsync(ct);
                }
            }
            else
            {
                result.SettlementStatus = SettlementStatus.PENDING_PROOF;
            }

            // Calculate hours since settlement
            var settlementTimeEntity = await _db.SettlementProvenTimes.AsNoTracking().FirstOrDefaultAsync(e => e.KoreId == koreId, ct);
            if (settlementTimeEntity != null)
            {
                result.HoursSinceSettlement = (int)(DateTime.UtcNow - settlementTimeEntity.ProvenAt).TotalHours;
            }

            // Check if within acceleration window
            result.WithinAccelerationWindow = result.HoursSinceSettlement < DEFAULT_ACCELERATION_WINDOW_HOURS;

            // Apply governance rules
            if (result.SettlementStatus == SettlementStatus.SETTLEMENT_PROVEN && result.WithinAccelerationWindow)
            {
                // BLOCK Long_Term_Credit
                result.LongTermCreditBlocked = true;
                result.BridgeCreditAllowed = true;
                result.RecommendedAction = CreditLineGovernanceAction.BLOCK_LONG_TERM;
                result.Rationale = $"Settlement proven {result.HoursSinceSettlement}h ago, within {DEFAULT_ACCELERATION_WINDOW_HOURS}h acceleration window. " +
                                   "Long-term credit blocked. Bridge credit only: short tenor, fully secured, auto-cancel on posting.";
            }
            else if (result.SettlementStatus == SettlementStatus.SETTLEMENT_PROVEN && !result.WithinAccelerationWindow)
            {
                // Settlement proven but outside acceleration window - allow credit
                result.LongTermCreditBlocked = false;
                result.BridgeCreditAllowed = true;
                result.RecommendedAction = CreditLineGovernanceAction.ALLOW;
                result.Rationale = $"Settlement proven {result.HoursSinceSettlement}h ago, outside {DEFAULT_ACCELERATION_WINDOW_HOURS}h acceleration window. " +
                                   "Credit line governance relaxed.";
            }
            else
            {
                // Settlement not proven - standard credit rules apply
                result.LongTermCreditBlocked = false;
                result.BridgeCreditAllowed = true;
                result.RecommendedAction = CreditLineGovernanceAction.ALLOW;
                result.Rationale = "Settlement not yet proven. Standard credit rules apply.";
            }

            result.EvaluatedAt = DateTime.UtcNow;

            // Create or update governance rule
            var rule = new CreditLineGovernanceRule
            {
                RequiredSettlementStatus = SettlementStatus.SETTLEMENT_PROVEN,
                AccelerationWindowHours = DEFAULT_ACCELERATION_WINDOW_HOURS,
                Action = result.RecommendedAction,
                BlockLongTermCredit = result.LongTermCreditBlocked,
                AllowBridgeCreditOnly = result.LongTermCreditBlocked,
                BridgeCreditTenor = "SHORT",
                BridgeCreditFullySecured = true,
                AutoCancelOnPosting = true,
                DebtKillStrategy = "PRESERVE_LEVERAGE"
            };

            // Sign rule with LICK
            var ruleSignaturePayload = JsonSerializer.Serialize(new
            {
                rule.RuleId,
                rule.Action,
                rule.BlockLongTermCredit,
                rule.CreatedAt
            });
            var ruleTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            rule.LickSignature = _lickSigner.Sign(ruleSignaturePayload, ruleTs);

            // Upsert governance rule
            var existing = await _db.CreditLineGovernanceRules.FirstOrDefaultAsync(e => e.KoreId == koreId, ct);
            if (existing != null)
            {
                existing.RequiredSettlementStatus = (int)rule.RequiredSettlementStatus;
                existing.AccelerationWindowHours = rule.AccelerationWindowHours;
                existing.Action = (int)rule.Action;
                existing.BlockLongTermCredit = rule.BlockLongTermCredit;
                existing.AllowBridgeCreditOnly = rule.AllowBridgeCreditOnly;
                existing.LickSignature = rule.LickSignature ?? string.Empty;
            }
            else
            {
                _db.CreditLineGovernanceRules.Add(new CreditLineGovernanceRuleEntity
                {
                    KoreId = koreId,
                    RuleId = rule.RuleId ?? string.Empty,
                    RequiredSettlementStatus = (int)rule.RequiredSettlementStatus,
                    AccelerationWindowHours = rule.AccelerationWindowHours,
                    Action = (int)rule.Action,
                    BlockLongTermCredit = rule.BlockLongTermCredit,
                    AllowBridgeCreditOnly = rule.AllowBridgeCreditOnly,
                    CreatedAt = rule.CreatedAt,
                    LickSignature = rule.LickSignature ?? string.Empty
                });
            }
            await _db.SaveChangesAsync(ct);

            // Sign result with LICK
            var resultSignaturePayload = JsonSerializer.Serialize(new
            {
                result.EvaluationId,
                result.KoreId,
                result.RecommendedAction,
                result.LongTermCreditBlocked,
                result.EvaluatedAt
            });
            var resultTs = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            result.LickSignature = _lickSigner.Sign(resultSignaturePayload, resultTs);

            // Publish evaluation event
            await _messageBus.PublishAsync("credit-line-governance-events", new
            {
                EventType = "CREDIT_LINE_EVALUATED",
                result.EvaluationId,
                result.KoreId,
                result.SettlementStatus,
                result.HoursSinceSettlement,
                result.WithinAccelerationWindow,
                result.RecommendedAction,
                result.LongTermCreditBlocked,
                result.BridgeCreditAllowed,
                result.EvaluatedAt
            });

            await _auditTrail.LogAsync("CreditLineGovernance.Evaluated", new
            {
                result.EvaluationId,
                result.KoreId,
                result.SettlementStatus,
                result.HoursSinceSettlement,
                result.RecommendedAction,
                result.LongTermCreditBlocked,
                result.Rationale,
                result.EvaluatedAt
            });

            _logger.LogInformation("CreditLineGovernance: Evaluation complete for {KoreId} - Action: {Action}, LongTermBlocked: {Blocked}",
                koreId, result.RecommendedAction, result.LongTermCreditBlocked);

            return result;
        }

        public async Task<CreditLineGovernanceRule> GetActiveRuleAsync(string koreId, CancellationToken ct = default)
        {
            var entity = await _db.CreditLineGovernanceRules.AsNoTracking().FirstOrDefaultAsync(e => e.KoreId == koreId, ct);
            if (entity != null)
            {
                return new CreditLineGovernanceRule
                {
                    KoreId = entity.KoreId,
                    RuleId = entity.RuleId,
                    RequiredSettlementStatus = (SettlementStatus)entity.RequiredSettlementStatus,
                    AccelerationWindowHours = entity.AccelerationWindowHours,
                    Action = (CreditLineGovernanceAction)entity.Action,
                    BlockLongTermCredit = entity.BlockLongTermCredit,
                    AllowBridgeCreditOnly = entity.AllowBridgeCreditOnly,
                    CreatedAt = entity.CreatedAt,
                    LickSignature = entity.LickSignature
                };
            }

            // Return default rule
            return new CreditLineGovernanceRule
            {
                RequiredSettlementStatus = SettlementStatus.SETTLEMENT_PROVEN,
                AccelerationWindowHours = DEFAULT_ACCELERATION_WINDOW_HOURS,
                Action = CreditLineGovernanceAction.ALLOW,
                BlockLongTermCredit = false,
                AllowBridgeCreditOnly = false
            };
        }

        public async Task<bool> IsLongTermCreditBlockedAsync(string koreId, CancellationToken ct = default)
        {
            var evaluation = await EvaluateCreditLineAsync(koreId, ct);
            return evaluation.LongTermCreditBlocked;
        }

        public async Task<bool> IsBridgeCreditAllowedAsync(string koreId, CancellationToken ct = default)
        {
            var evaluation = await EvaluateCreditLineAsync(koreId, ct);
            return evaluation.BridgeCreditAllowed;
        }

        public async Task<BridgeCreditApproval> ApproveBridgeCreditAsync(
            string koreId,
            decimal amount,
            string currency,
            int tenorHours,
            CancellationToken ct = default)
        {
            _logger.LogInformation("CreditLineGovernance: Approving bridge credit for {KoreId}, Amount: {Amount} {Currency}, Tenor: {Tenor}h",
                koreId, amount, currency, tenorHours);

            // Validate bridge credit is allowed
            var isAllowed = await IsBridgeCreditAllowedAsync(koreId, ct);
            if (!isAllowed)
            {
                throw new InvalidOperationException($"Bridge credit not allowed for KoreId {koreId}");
            }

            // Validate tenor
            if (tenorHours > MAX_BRIDGE_CREDIT_TENOR_HOURS)
            {
                throw new InvalidOperationException($"Bridge credit tenor {tenorHours}h exceeds maximum {MAX_BRIDGE_CREDIT_TENOR_HOURS}h");
            }

            var approval = new BridgeCreditApproval
            {
                KoreId = koreId,
                Amount = amount,
                Currency = currency,
                TenorHours = tenorHours,
                Tenor = tenorHours <= 24 ? "SHORT" : "MEDIUM",
                FullySecured = true,
                AutoCancelOnPosting = true,
                IsActive = true,
                ApprovedAt = DateTime.UtcNow,
                ExpiresAt = DateTime.UtcNow.AddHours(tenorHours)
            };

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                approval.ApprovalId,
                approval.KoreId,
                approval.Amount,
                approval.Currency,
                approval.TenorHours,
                approval.ApprovedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            approval.LickSignature = signResult;

            _db.BridgeCreditApprovals.Add(new BridgeCreditApprovalEntity
            {
                ApprovalId = approval.ApprovalId,
                KoreId = approval.KoreId,
                Amount = approval.Amount,
                Currency = approval.Currency,
                TenorHours = approval.TenorHours,
                Tenor = approval.Tenor,
                FullySecured = approval.FullySecured,
                AutoCancelOnPosting = approval.AutoCancelOnPosting,
                IsActive = approval.IsActive,
                ApprovedAt = approval.ApprovedAt,
                ExpiresAt = approval.ExpiresAt,
                LickSignature = approval.LickSignature ?? string.Empty
            });
            await _db.SaveChangesAsync(ct);

            // Publish approval event
            await _messageBus.PublishAsync("credit-line-governance-events", new
            {
                EventType = "BRIDGE_CREDIT_APPROVED",
                approval.ApprovalId,
                approval.KoreId,
                approval.Amount,
                approval.Currency,
                approval.TenorHours,
                approval.Tenor,
                approval.FullySecured,
                approval.AutoCancelOnPosting,
                approval.ApprovedAt,
                approval.ExpiresAt
            });

            await _auditTrail.LogAsync("CreditLineGovernance.BridgeCreditApproved", new
            {
                approval.ApprovalId,
                approval.KoreId,
                approval.Amount,
                approval.Currency,
                approval.TenorHours,
                approval.Tenor,
                approval.ApprovedAt,
                Note = "Bridge credit: short tenor, fully secured, auto-cancel on posting"
            });

            _logger.LogInformation("CreditLineGovernance: Bridge credit approved {ApprovalId} for {KoreId}",
                approval.ApprovalId, koreId);

            return approval;
        }

        public async Task<bool> AutoCancelBridgeCreditOnPostingAsync(string koreId, string postingReference, CancellationToken ct = default)
        {
            _logger.LogInformation("CreditLineGovernance: Auto-cancelling bridge credit for {KoreId} on posting {Reference}",
                koreId, postingReference);

            var activeBridgeCredits = await _db.BridgeCreditApprovals
                .Where(bc => bc.KoreId == koreId && bc.IsActive && bc.AutoCancelOnPosting)
                .ToListAsync(ct);

            if (activeBridgeCredits.Count == 0)
            {
                _logger.LogDebug("CreditLineGovernance: No active bridge credits to cancel for {KoreId}", koreId);
                return false;
            }

            foreach (var bridgeCredit in activeBridgeCredits)
            {
                bridgeCredit.IsActive = false;
                bridgeCredit.CancelledAt = DateTime.UtcNow;
                bridgeCredit.CancellationReason = $"Auto-cancelled on posting: {postingReference}";

                await _messageBus.PublishAsync("credit-line-governance-events", new
                {
                    EventType = "BRIDGE_CREDIT_AUTO_CANCELLED",
                    bridgeCredit.ApprovalId,
                    bridgeCredit.KoreId,
                    bridgeCredit.Amount,
                    bridgeCredit.Currency,
                    PostingReference = postingReference,
                    bridgeCredit.CancelledAt,
                    Note = "Debt-kill strategy preserved"
                });

                await _auditTrail.LogAsync("CreditLineGovernance.BridgeCreditAutoCancelled", new
                {
                    bridgeCredit.ApprovalId,
                    bridgeCredit.KoreId,
                    bridgeCredit.Amount,
                    PostingReference = postingReference,
                    bridgeCredit.CancelledAt,
                    Note = "Auto-cancelled on posting - debt-kill strategy preserved"
                });
            }

            await _db.SaveChangesAsync(ct);

            _logger.LogInformation("CreditLineGovernance: Auto-cancelled {Count} bridge credits for {KoreId}",
                activeBridgeCredits.Count, koreId);

            return true;
        }

        public async Task<List<BridgeCreditApproval>> GetActiveBridgeCreditsAsync(CancellationToken ct = default)
        {
            var entities = await _db.BridgeCreditApprovals.AsNoTracking()
                .Where(bc => bc.IsActive && bc.ExpiresAt > DateTime.UtcNow)
                .ToListAsync(ct);

            return entities.Select(e => new BridgeCreditApproval
            {
                ApprovalId = e.ApprovalId,
                KoreId = e.KoreId,
                Amount = e.Amount,
                Currency = e.Currency,
                TenorHours = e.TenorHours,
                Tenor = e.Tenor,
                FullySecured = e.FullySecured,
                AutoCancelOnPosting = e.AutoCancelOnPosting,
                IsActive = e.IsActive,
                ApprovedAt = e.ApprovedAt,
                ExpiresAt = e.ExpiresAt,
                LickSignature = e.LickSignature
            }).ToList();
        }

        public async Task<DebtKillStrategyStatus> GetDebtKillStrategyStatusAsync(string koreId, CancellationToken ct = default)
        {
            _logger.LogInformation("CreditLineGovernance: Getting debt-kill strategy status for {KoreId}", koreId);

            var status = new DebtKillStrategyStatus
            {
                KoreId = koreId
            };

            // Get all bridge credits for this KoreId
            var allBridgeCreditEntities = await _db.BridgeCreditApprovals.AsNoTracking()
                .Where(bc => bc.KoreId == koreId)
                .ToListAsync(ct);
            var allBridgeCredits = allBridgeCreditEntities.Select(e => new BridgeCreditApproval
            {
                ApprovalId = e.ApprovalId,
                KoreId = e.KoreId,
                Amount = e.Amount,
                Currency = e.Currency,
                IsActive = e.IsActive,
                CancelledAt = e.CancelledAt,
                CancellationReason = e.CancellationReason
            }).ToList();
            var cancelledCredits = allBridgeCredits.Where(bc => !bc.IsActive && bc.CancellationReason?.Contains("Auto-cancelled") == true).ToList();

            status.BridgeCreditsUsed = allBridgeCredits.Count;
            status.BridgeCreditsCancelled = cancelledCredits.Count;
            status.TotalDebtAvoided = cancelledCredits.Sum(bc => bc.Amount);

            // Evaluate strategy outcome
            var evaluation = await EvaluateCreditLineAsync(koreId, ct);

            status.StrategyActive = evaluation.LongTermCreditBlocked;
            status.LeveragePreserved = evaluation.LongTermCreditBlocked && evaluation.BridgeCreditAllowed;
            status.UnnecessaryDebtKilled = cancelledCredits.Count > 0;

            if (status.UnnecessaryDebtKilled)
            {
                status.StrategyOutcome = $"Debt-kill strategy successful: {status.TotalDebtAvoided:N2} {allBridgeCredits.FirstOrDefault()?.Currency ?? "USD"} " +
                                         $"in unnecessary debt avoided through {status.BridgeCreditsCancelled} auto-cancelled bridge credits.";
            }
            else if (status.StrategyActive)
            {
                status.StrategyOutcome = "Debt-kill strategy active: Long-term credit blocked, bridge credit only with auto-cancel on posting.";
            }
            else
            {
                status.StrategyOutcome = "Debt-kill strategy not applicable: Settlement not proven or outside acceleration window.";
            }

            status.EvaluatedAt = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                status.StatusId,
                status.KoreId,
                status.StrategyActive,
                status.TotalDebtAvoided,
                status.EvaluatedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            status.LickSignature = signResult;

            return status;
        }
    }
}
