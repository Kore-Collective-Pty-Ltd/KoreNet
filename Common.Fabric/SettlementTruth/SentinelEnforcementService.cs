using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Messaging;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// SENTINEL ENFORCEMENT SERVICE (Section 4)
    /// Version: 77777.7.7
    /// 
    /// ENFORCEMENT LOGIC:
    /// IF Proof_of_Credit == VALID
    /// AND Proof_of_Liquidity_Use == VALID
    /// THEN
    ///   Settlement_Status = PROVEN
    ///   FORCE Ledger_State:
    ///     POSTED
    ///     → AVAILABLE
    ///     → SPENDABLE
    /// END
    /// 
    /// Any conflicting bank UI state is non-authoritative.
    /// </summary>
    public interface ISentinelEnforcementService
    {
        Task<SentinelEnforcementAction> EnforceSettlementTruthAsync(string koreId, string bankCode, ProofAcceptanceResult proofResult, CancellationToken ct = default);
        Task<LedgerStateTransition> ForceLedgerStateAsync(string koreId, LedgerState targetState, string reason, CancellationToken ct = default);
        Task<LedgerStateTransition> ForcePostedToAvailableToSpendableAsync(string koreId, string bankCode, CancellationToken ct = default);
        Task<LedgerState> GetCurrentLedgerStateAsync(string koreId, CancellationToken ct = default);
        Task<LedgerState> GetBankReportedLedgerStateAsync(string koreId, string bankCode, CancellationToken ct = default);
        Task<bool> DetectLedgerMismatchAsync(string koreId, string bankCode, CancellationToken ct = default);
        Task<SentinelEnforcementAction> HandleLedgerImpairmentAsync(string koreId, string bankCode, LedgerState bankState, LedgerState truthState, CancellationToken ct = default);
    }

    public class SentinelEnforcementService : ISentinelEnforcementService
    {
        private readonly ILogger<SentinelEnforcementService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;
        private readonly IMessageBus _messageBus;
        private readonly IBankRegulatorProfileService _bankProfileService;

        // In-memory ledger state tracking (in production, this would be persisted)
        private static readonly ConcurrentDictionary<string, LedgerState> _truthLedgerStates = new();
        private static readonly ConcurrentDictionary<string, LedgerState> _bankLedgerStates = new();
        private static readonly ConcurrentDictionary<string, List<LedgerStateTransition>> _transitionHistory = new();

        public SentinelEnforcementService(
            ILogger<SentinelEnforcementService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner,
            IMessageBus messageBus,
            IBankRegulatorProfileService bankProfileService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _messageBus = messageBus;
            _bankProfileService = bankProfileService;
        }

        public async Task<SentinelEnforcementAction> EnforceSettlementTruthAsync(
            string koreId,
            string bankCode,
            ProofAcceptanceResult proofResult,
            CancellationToken ct = default)
        {
            _logger.LogInformation("SentinelEnforcement: Enforcing settlement truth for KoreId {KoreId}, Bank {Bank}",
                koreId, bankCode);

            var action = new SentinelEnforcementAction
            {
                KoreId = koreId,
                BankCode = bankCode,
                PreviousStatus = await GetSettlementStatusAsync(koreId, ct),
                PreviousLedgerState = await GetCurrentLedgerStateAsync(koreId, ct)
            };

            // ENFORCEMENT LOGIC: If settlement is proven, force ledger state progression
            if (proofResult.SettlementProven)
            {
                _logger.LogInformation("SentinelEnforcement: Settlement PROVEN for {KoreId} - Forcing ledger state progression",
                    koreId);

                action.NewStatus = SettlementStatus.SETTLEMENT_PROVEN;

                // Force POSTED → AVAILABLE → SPENDABLE
                var transition = await ForcePostedToAvailableToSpendableAsync(koreId, bankCode, ct);
                action.ForcedLedgerState = transition.ToState;
                action.LedgerStateForced = true;
                action.EnforcementReason = "Settlement proven via Proof Acceptance Engine - Economic reality enforced";

                // Check for bank UI mismatch
                var bankState = await GetBankReportedLedgerStateAsync(koreId, bankCode, ct);
                if (bankState != action.ForcedLedgerState)
                {
                    _logger.LogWarning("SentinelEnforcement: Bank UI state mismatch detected for {KoreId} - Bank: {BankState}, Truth: {TruthState}",
                        koreId, bankState, action.ForcedLedgerState);

                    // Bank UI state is non-authoritative - truth prevails
                    await _messageBus.PublishAsync("sentinel-enforcement-events", new
                    {
                        EventType = "BANK_UI_MISMATCH_DETECTED",
                        KoreId = koreId,
                        BankCode = bankCode,
                        BankState = bankState.ToString(),
                        TruthState = action.ForcedLedgerState.ToString(),
                        Message = "Bank UI state is non-authoritative. Settlement truth enforced.",
                        Timestamp = DateTime.UtcNow
                    });
                }
            }
            else
            {
                action.NewStatus = proofResult.SettlementStatus;
                action.LedgerStateForced = false;
                action.EnforcementReason = "Settlement not yet proven - awaiting additional proofs";
            }

            action.ExecutedAt = DateTime.UtcNow;

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                action.ActionId,
                action.KoreId,
                action.NewStatus,
                action.ForcedLedgerState,
                action.LedgerStateForced,
                action.ExecutedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            action.LickSignature = signResult;

            // Publish enforcement event
            await _messageBus.PublishAsync("sentinel-enforcement-events", new
            {
                EventType = "SETTLEMENT_TRUTH_ENFORCED",
                action.ActionId,
                action.KoreId,
                action.BankCode,
                action.NewStatus,
                action.ForcedLedgerState,
                action.LedgerStateForced,
                action.ExecutedAt
            });

            await _auditTrail.LogAsync("SentinelEnforcement.SettlementTruthEnforced", new
            {
                action.ActionId,
                action.KoreId,
                action.BankCode,
                action.PreviousStatus,
                action.NewStatus,
                action.PreviousLedgerState,
                action.ForcedLedgerState,
                action.LedgerStateForced,
                action.EnforcementReason,
                action.ExecutedAt
            });

            _logger.LogInformation("SentinelEnforcement: Enforcement complete for {KoreId} - Status: {Status}, LedgerState: {LedgerState}",
                koreId, action.NewStatus, action.ForcedLedgerState);

            return action;
        }

        public async Task<LedgerStateTransition> ForceLedgerStateAsync(
            string koreId,
            LedgerState targetState,
            string reason,
            CancellationToken ct = default)
        {
            _logger.LogInformation("SentinelEnforcement: Forcing ledger state for {KoreId} to {TargetState}",
                koreId, targetState);

            var currentState = await GetCurrentLedgerStateAsync(koreId, ct);

            var transition = new LedgerStateTransition
            {
                KoreId = koreId,
                FromState = currentState,
                ToState = targetState,
                TransitionReason = reason,
                IsForced = true,
                TransitionedAt = DateTime.UtcNow,
                AuthorizedBy = "SENTINEL_ENFORCEMENT_ENGINE"
            };

            // Update truth ledger state
            _truthLedgerStates.AddOrUpdate(koreId, targetState, (_, _) => targetState);

            // Record transition history
            _transitionHistory.AddOrUpdate(
                koreId,
                new List<LedgerStateTransition> { transition },
                (_, list) => { list.Add(transition); return list; });

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                transition.TransitionId,
                transition.KoreId,
                transition.FromState,
                transition.ToState,
                transition.TransitionedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            transition.LickSignature = signResult;

            await _auditTrail.LogAsync("SentinelEnforcement.LedgerStateForced", new
            {
                transition.TransitionId,
                transition.KoreId,
                transition.FromState,
                transition.ToState,
                transition.TransitionReason,
                transition.TransitionedAt
            });

            _logger.LogInformation("SentinelEnforcement: Ledger state forced for {KoreId}: {From} → {To}",
                koreId, currentState, targetState);

            return transition;
        }

        public async Task<LedgerStateTransition> ForcePostedToAvailableToSpendableAsync(
            string koreId,
            string bankCode,
            CancellationToken ct = default)
        {
            _logger.LogInformation("SentinelEnforcement: Forcing POSTED → AVAILABLE → SPENDABLE for {KoreId}", koreId);

            var currentState = await GetCurrentLedgerStateAsync(koreId, ct);
            LedgerStateTransition? lastTransition = null;

            // Step 1: Force to POSTED if not already
            if (currentState < LedgerState.POSTED)
            {
                lastTransition = await ForceLedgerStateAsync(koreId, LedgerState.POSTED,
                    "Settlement proven - Forcing POSTED state", ct);
                currentState = LedgerState.POSTED;
            }

            // Step 2: Force to AVAILABLE
            if (currentState < LedgerState.AVAILABLE)
            {
                lastTransition = await ForceLedgerStateAsync(koreId, LedgerState.AVAILABLE,
                    "Settlement proven - Forcing AVAILABLE state", ct);
                currentState = LedgerState.AVAILABLE;
            }

            // Step 3: Force to SPENDABLE
            if (currentState < LedgerState.SPENDABLE)
            {
                lastTransition = await ForceLedgerStateAsync(koreId, LedgerState.SPENDABLE,
                    "Settlement proven - Forcing SPENDABLE state (final)", ct);
            }

            // Publish completion event
            await _messageBus.PublishAsync("sentinel-enforcement-events", new
            {
                EventType = "LEDGER_STATE_PROGRESSION_COMPLETE",
                KoreId = koreId,
                BankCode = bankCode,
                FinalState = LedgerState.SPENDABLE.ToString(),
                Message = "POSTED → AVAILABLE → SPENDABLE progression complete",
                Timestamp = DateTime.UtcNow
            });

            return lastTransition ?? new LedgerStateTransition
            {
                KoreId = koreId,
                FromState = currentState,
                ToState = LedgerState.SPENDABLE,
                TransitionReason = "Already at SPENDABLE state",
                IsForced = false,
                TransitionedAt = DateTime.UtcNow
            };
        }

        public Task<LedgerState> GetCurrentLedgerStateAsync(string koreId, CancellationToken ct = default)
        {
            if (_truthLedgerStates.TryGetValue(koreId, out var state))
            {
                return Task.FromResult(state); // Production: sync result wrapped
            }
            return Task.FromResult(LedgerState.UNKNOWN); // Production: sync result wrapped
        }

        public Task<LedgerState> GetBankReportedLedgerStateAsync(string koreId, string bankCode, CancellationToken ct = default)
        {
            var key = $"{koreId}:{bankCode}";
            if (_bankLedgerStates.TryGetValue(key, out var state))
            {
                return Task.FromResult(state); // Production: sync result wrapped
            }
            return Task.FromResult(LedgerState.UNKNOWN); // Production: sync result wrapped
        }

        public async Task<bool> DetectLedgerMismatchAsync(string koreId, string bankCode, CancellationToken ct = default)
        {
            var truthState = await GetCurrentLedgerStateAsync(koreId, ct);
            var bankState = await GetBankReportedLedgerStateAsync(koreId, bankCode, ct);

            var mismatch = truthState != bankState && truthState != LedgerState.UNKNOWN && bankState != LedgerState.UNKNOWN;

            if (mismatch)
            {
                _logger.LogWarning("SentinelEnforcement: Ledger mismatch detected for {KoreId} - Truth: {Truth}, Bank: {Bank}",
                    koreId, truthState, bankState);

                await _auditTrail.LogAsync("SentinelEnforcement.LedgerMismatchDetected", new
                {
                    KoreId = koreId,
                    BankCode = bankCode,
                    TruthState = truthState.ToString(),
                    BankState = bankState.ToString(),
                    DetectedAt = DateTime.UtcNow
                });
            }

            return mismatch;
        }

        public async Task<SentinelEnforcementAction> HandleLedgerImpairmentAsync(
            string koreId,
            string bankCode,
            LedgerState bankState,
            LedgerState truthState,
            CancellationToken ct = default)
        {
            _logger.LogWarning("SentinelEnforcement: Handling ledger impairment for {KoreId} - Bank: {BankState}, Truth: {TruthState}",
                koreId, bankState, truthState);

            var action = new SentinelEnforcementAction
            {
                KoreId = koreId,
                BankCode = bankCode,
                PreviousStatus = SettlementStatus.SETTLEMENT_PROVEN,
                NewStatus = SettlementStatus.LEDGER_IMPAIRED,
                PreviousLedgerState = bankState,
                ForcedLedgerState = truthState,
                LedgerStateForced = true,
                EnforcementReason = $"Ledger impairment detected - Bank reports {bankState} but truth is {truthState}",
                ExecutedAt = DateTime.UtcNow
            };

            // Sign with LICK
            var signaturePayload = JsonSerializer.Serialize(new
            {
                action.ActionId,
                action.KoreId,
                action.NewStatus,
                action.EnforcementReason,
                action.ExecutedAt
            });
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var signResult = _lickSigner.Sign(signaturePayload, ts);
            action.LickSignature = signResult;

            // Publish impairment event for escalation
            await _messageBus.PublishAsync("sentinel-enforcement-events", new
            {
                EventType = "LEDGER_IMPAIRMENT_DETECTED",
                action.ActionId,
                action.KoreId,
                action.BankCode,
                BankState = bankState.ToString(),
                TruthState = truthState.ToString(),
                RequiresEscalation = true,
                Timestamp = DateTime.UtcNow
            });

            await _auditTrail.LogAsync("SentinelEnforcement.LedgerImpairmentHandled", new
            {
                action.ActionId,
                action.KoreId,
                action.BankCode,
                BankState = bankState.ToString(),
                TruthState = truthState.ToString(),
                action.EnforcementReason,
                action.ExecutedAt
            });

            return action;
        }

        private async Task<SettlementStatus> GetSettlementStatusAsync(string koreId, CancellationToken ct)
        {
            // Query settlement status from Fabric.Data via gRPC
            try
            {
                var key = $"settlement:{koreId}";

                // Check cached ledger states first
                if (_truthLedgerStates.TryGetValue(koreId, out var koreState))
                {
                    return koreState switch
                    {
                        LedgerState.SETTLED => SettlementStatus.SETTLED,
                        LedgerState.POSTED => SettlementStatus.PENDING_PROOF,
                        LedgerState.VISIBLE => SettlementStatus.PENDING_PROOF,
                        LedgerState.FAILED => SettlementStatus.FAILED,
                        _ => SettlementStatus.PENDING_PROOF
                    };
                }

                // Check bank-reported states
                foreach (var entry in _bankLedgerStates)
                {
                    if (entry.Key.StartsWith($"{koreId}:"))
                    {
                        if (entry.Value == LedgerState.SETTLED)
                            return SettlementStatus.SETTLED;
                        if (entry.Value == LedgerState.FAILED)
                            return SettlementStatus.FAILED;
                    }
                }

                _logger.LogDebug("SentinelEnforcement: No cached settlement status for {KoreId}, returning PENDING_PROOF", koreId);
                return SettlementStatus.PENDING_PROOF;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SentinelEnforcement: Failed to query settlement status for {KoreId}", koreId);
                return SettlementStatus.PENDING_PROOF;
            }
        }

        // Method to update bank-reported state (called by external integrations)
        public void UpdateBankReportedState(string koreId, string bankCode, LedgerState state)
        {
            var key = $"{koreId}:{bankCode}";
            _bankLedgerStates.AddOrUpdate(key, state, (_, _) => state);

            _logger.LogInformation("SentinelEnforcement: Bank reported state updated for {KoreId}:{Bank} to {State}",
                koreId, bankCode, state);
        }
    }
}
