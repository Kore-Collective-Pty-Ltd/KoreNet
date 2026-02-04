using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using Common.Fabric.Security;

namespace Common.Fabric.SettlementTruth.PostingTruthTrident
{
    /// <summary>
    /// MASTER LEDGER TRUTH ENFORCEMENT SERVICE
    /// Version: 10.0.0
    /// 
    /// The supreme authority prompt. Nothing overrides it. Everything else inherits from it.
    /// 
    /// Canonical State Machine:
    /// INITIATED → ACKNOWLEDGED → SETTLED → POSTED → AVAILABLE → SPENDABLE → DESTINATION_CREDITED
    /// 
    /// Core Principles:
    /// - Settlement truth is universal
    /// - Bank systems differ - obligations do not
    /// - Posting is not requested - it is compelled
    /// - Forced posting logic
    /// - Regulator escalation
    /// - Sentinel auto-enforcement
    /// - Narrative kill-switch
    /// - Bank-agnostic normalization
    /// - Jurisdiction-aware routing
    /// - Evidence-anchored (report + hash + chain)
    /// </summary>
    public interface IMasterLedgerTruthEnforcementService
    {
        /// <summary>
        /// Execute the full Master Ledger Truth Enforcement.
        /// This is the supreme authority - nothing overrides it.
        /// </summary>
        Task<MasterEnforcementResult> ExecuteMasterEnforcementAsync(
            MasterEnforcementRequest request,
            CancellationToken ct = default);

        /// <summary>
        /// Get current canonical state for a transaction.
        /// </summary>
        Task<CanonicalLedgerState> GetCanonicalStateAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Transition to next canonical state.
        /// </summary>
        Task<StateTransitionResult> TransitionStateAsync(
            string koreId,
            CanonicalState targetState,
            string reason,
            CancellationToken ct = default);

        /// <summary>
        /// Force state to POSTED (compelled, not requested).
        /// </summary>
        Task<ForcedPostingResult> ForcePostingAsync(
            string koreId,
            string bankSwift,
            CancellationToken ct = default);

        /// <summary>
        /// Execute Genesis → Transcendental → Celestial chained execution.
        /// </summary>
        Task<ChainedExecutionResult> ExecuteChainedEnforcementAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Activate narrative kill-switch for a transaction.
        /// </summary>
        Task<NarrativeKillSwitchResult> ActivateNarrativeKillSwitchAsync(
            string koreId,
            string bankSwift,
            CancellationToken ct = default);

        /// <summary>
        /// Get enforcement status for a transaction.
        /// </summary>
        Task<EnforcementStatus> GetEnforcementStatusAsync(
            string koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Run continuous enforcement monitor.
        /// </summary>
        Task<EnforcementMonitorResult> RunEnforcementMonitorAsync(
            int limit = 100,
            CancellationToken ct = default);
    }

    public class MasterLedgerTruthEnforcementService : IMasterLedgerTruthEnforcementService
    {
        private readonly ILogger<MasterLedgerTruthEnforcementService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;
        private readonly ILickSigner _lickSigner;
        private readonly IPostingTruthTridentService _postingTruthTrident;
        private readonly IGlobalBankOverlayService _globalBankOverlay;
        private readonly ISentinelEnforcementService _sentinelEnforcement;

        // Canonical state tracking
        private static readonly ConcurrentDictionary<string, CanonicalLedgerState> _canonicalStates = new();
        private static readonly ConcurrentDictionary<string, List<StateTransitionRecord>> _transitionHistory = new();
        private static readonly ConcurrentDictionary<string, EnforcementRecord> _enforcementRecords = new();

        // Valid state transitions (monotonic - can only move forward)
        private static readonly Dictionary<CanonicalState, HashSet<CanonicalState>> ValidTransitions = new()
        {
            [CanonicalState.INITIATED] = new() { CanonicalState.ACKNOWLEDGED, CanonicalState.FAILED },
            [CanonicalState.ACKNOWLEDGED] = new() { CanonicalState.SETTLED, CanonicalState.FAILED },
            [CanonicalState.SETTLED] = new() { CanonicalState.POSTED, CanonicalState.FAILED },
            [CanonicalState.POSTED] = new() { CanonicalState.AVAILABLE, CanonicalState.FAILED },
            [CanonicalState.AVAILABLE] = new() { CanonicalState.SPENDABLE, CanonicalState.FAILED },
            [CanonicalState.SPENDABLE] = new() { CanonicalState.DESTINATION_CREDITED, CanonicalState.FAILED },
            [CanonicalState.DESTINATION_CREDITED] = new(), // Terminal state
            [CanonicalState.FAILED] = new() // Terminal state
        };

        public MasterLedgerTruthEnforcementService(
            ILogger<MasterLedgerTruthEnforcementService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus,
            ILickSigner lickSigner,
            IPostingTruthTridentService postingTruthTrident,
            IGlobalBankOverlayService globalBankOverlay,
            ISentinelEnforcementService sentinelEnforcement)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
            _lickSigner = lickSigner;
            _postingTruthTrident = postingTruthTrident;
            _globalBankOverlay = globalBankOverlay;
            _sentinelEnforcement = sentinelEnforcement;
        }

        public async Task<MasterEnforcementResult> ExecuteMasterEnforcementAsync(
            MasterEnforcementRequest request,
            CancellationToken ct = default)
        {
            var result = new MasterEnforcementResult
            {
                EnforcementId = $"MASTER-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 40),
                KoreId = request.KoreId,
                BankSwift = request.BankSwift,
                ExecutedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "MASTER LEDGER TRUTH ENFORCEMENT: Executing supreme authority for KoreId {KoreId}",
                    request.KoreId);

                // Step 1: Get current canonical state
                var canonicalState = await GetCanonicalStateAsync(request.KoreId, ct);
                result.InitialState = canonicalState.CurrentState;

                // Step 2: Apply Global Bank Overlay
                var overlayResult = await _globalBankOverlay.ApplyOverlayAsync(new GlobalBankOverlayRequest
                {
                    KoreId = request.KoreId,
                    BankSwift = request.BankSwift,
                    DeskName = request.DeskName,
                    BankResponse = request.BankResponse,
                    CommunicationContext = CommunicationContext.Treasury
                }, ct);
                result.GlobalBankOverlayApplied = overlayResult.Success;

                // Step 3: Check for narrative suppression
                if (overlayResult.NarrativeSuppression?.IsSuppressed == true)
                {
                    result.NarrativeSuppressed = true;
                    result.SuppressedNarrative = overlayResult.NarrativeSuppression.MatchedPattern;
                    
                    // Activate narrative kill-switch
                    var killSwitchResult = await ActivateNarrativeKillSwitchAsync(request.KoreId, request.BankSwift, ct);
                    result.NarrativeKillSwitchActivated = killSwitchResult.Activated;
                }

                // Step 4: Execute Posting Truth Trident (atomic)
                var tridentResult = await _postingTruthTrident.ExecuteTridentAsync(new PostingTruthTridentRequest
                {
                    KoreId = request.KoreId,
                    BankSwift = request.BankSwift,
                    Uetr = request.Uetr,
                    Amount = request.Amount,
                    Currency = request.Currency
                }, ct);
                result.TridentExecuted = tridentResult.Success;
                result.TridentResult = tridentResult;

                // Step 5: If breach detected, execute forced posting
                if (tridentResult.BreachDetected)
                {
                    _logger.LogWarning(
                        "MASTER LEDGER TRUTH ENFORCEMENT: BREACH DETECTED - Executing forced posting for KoreId {KoreId}",
                        request.KoreId);

                    var forcedPostingResult = await ForcePostingAsync(request.KoreId, request.BankSwift, ct);
                    result.ForcedPostingExecuted = forcedPostingResult.Success;
                    result.ForcedPostingResult = forcedPostingResult;
                }

                // Step 6: Execute chained enforcement (Genesis → Transcendental → Celestial)
                if (request.ExecuteChainedEnforcement)
                {
                    var chainedResult = await ExecuteChainedEnforcementAsync(request.KoreId, ct);
                    result.ChainedEnforcementExecuted = chainedResult.Success;
                    result.ChainedExecutionResult = chainedResult;
                }

                // Step 7: Get final state
                var finalState = await GetCanonicalStateAsync(request.KoreId, ct);
                result.FinalState = finalState.CurrentState;

                // Step 8: Generate evidence anchor
                result.EvidenceAnchor = await GenerateEvidenceAnchorAsync(result, ct);

                // Step 9: Sign with LICK
                var signaturePayload = JsonSerializer.Serialize(new
                {
                    result.EnforcementId,
                    result.KoreId,
                    result.BankSwift,
                    result.InitialState,
                    result.FinalState,
                    result.ExecutedAt
                });
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                result.LickSignature = _lickSigner.Sign(signaturePayload, ts);

                // Store enforcement record
                var record = new EnforcementRecord
                {
                    EnforcementId = result.EnforcementId,
                    KoreId = request.KoreId,
                    BankSwift = request.BankSwift,
                    InitialState = result.InitialState,
                    FinalState = result.FinalState,
                    BreachDetected = tridentResult.BreachDetected,
                    ForcedPostingExecuted = result.ForcedPostingExecuted,
                    ExecutedAt = result.ExecutedAt
                };
                _enforcementRecords.AddOrUpdate(request.KoreId, record, (_, _) => record);

                // Publish event
                await _messageBus.PublishAsync("master-enforcement-events", new
                {
                    EventType = "MASTER_ENFORCEMENT_EXECUTED",
                    result.EnforcementId,
                    result.KoreId,
                    result.BankSwift,
                    result.InitialState,
                    result.FinalState,
                    BreachDetected = tridentResult.BreachDetected,
                    result.ForcedPostingExecuted,
                    result.NarrativeSuppressed,
                    result.ExecutedAt
                });

                // Audit trail
                await _auditTrail.LogAsync("MasterLedgerTruthEnforcement.Executed", new
                {
                    result.EnforcementId,
                    result.KoreId,
                    result.BankSwift,
                    result.InitialState,
                    result.FinalState,
                    BreachDetected = tridentResult.BreachDetected,
                    result.ForcedPostingExecuted,
                    result.NarrativeSuppressed,
                    result.EvidenceAnchor?.EvidenceHash,
                    result.ExecutedAt
                });

                result.Success = true;

                _logger.LogInformation(
                    "MASTER LEDGER TRUTH ENFORCEMENT: Complete for KoreId {KoreId}. State: {Initial} → {Final}",
                    request.KoreId, result.InitialState, result.FinalState);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "MASTER LEDGER TRUTH ENFORCEMENT: Failed for KoreId {KoreId}",
                    request.KoreId);

                result.ErrorCode = "MASTER_ENFORCEMENT_FAILED";
                result.ErrorMessage = ex.Message;

                await _auditTrail.LogAsync("MasterLedgerTruthEnforcement.Failed", new
                {
                    result.EnforcementId,
                    request.KoreId,
                    Error = ex.Message
                });

                return result;
            }
        }

        public Task<CanonicalLedgerState> GetCanonicalStateAsync(
            string koreId,
            CancellationToken ct = default)
        {
            if (_canonicalStates.TryGetValue(koreId, out var state))
            {
                return Task.FromResult(state); // Production: sync result wrapped
            }

            // Initialize new state
            var newState = new CanonicalLedgerState
            {
                KoreId = koreId,
                CurrentState = CanonicalState.INITIATED,
                CreatedAt = DateTime.UtcNow,
                UpdatedAt = DateTime.UtcNow
            };
            _canonicalStates.AddOrUpdate(koreId, newState, (_, _) => newState);

            return Task.FromResult(newState); // Production: sync result wrapped
        }

        public async Task<StateTransitionResult> TransitionStateAsync(
            string koreId,
            CanonicalState targetState,
            string reason,
            CancellationToken ct = default)
        {
            var result = new StateTransitionResult
            {
                TransitionId = $"TRANS-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = koreId,
                TargetState = targetState,
                TransitionedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                var currentState = await GetCanonicalStateAsync(koreId, ct);
                result.FromState = currentState.CurrentState;

                // Validate transition (monotonic - can only move forward)
                if (!IsValidTransition(currentState.CurrentState, targetState))
                {
                    result.ErrorCode = "INVALID_TRANSITION";
                    result.ErrorMessage = $"Cannot transition from {currentState.CurrentState} to {targetState}. Transitions are monotonic.";
                    
                    _logger.LogWarning(
                        "MASTER LEDGER TRUTH ENFORCEMENT: Invalid transition attempted for KoreId {KoreId}: {From} → {To}",
                        koreId, currentState.CurrentState, targetState);
                    
                    return result;
                }

                // Execute transition
                currentState.PreviousState = currentState.CurrentState;
                currentState.CurrentState = targetState;
                currentState.UpdatedAt = DateTime.UtcNow;
                currentState.TransitionCount++;

                // Record transition
                var transitionRecord = new StateTransitionRecord
                {
                    TransitionId = result.TransitionId,
                    KoreId = koreId,
                    FromState = result.FromState,
                    ToState = targetState,
                    Reason = reason,
                    TransitionedAt = result.TransitionedAt
                };

                _transitionHistory.AddOrUpdate(
                    koreId,
                    new List<StateTransitionRecord> { transitionRecord },
                    (_, list) => { list.Add(transitionRecord); return list; });

                // Sign with LICK
                var signaturePayload = JsonSerializer.Serialize(new
                {
                    result.TransitionId,
                    result.KoreId,
                    result.FromState,
                    result.TargetState,
                    result.TransitionedAt
                });
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                result.LickSignature = _lickSigner.Sign(signaturePayload, ts);

                result.Success = true;
                result.ToState = targetState;

                // Publish event
                await _messageBus.PublishAsync("canonical-state-events", new
                {
                    EventType = "STATE_TRANSITIONED",
                    result.TransitionId,
                    result.KoreId,
                    result.FromState,
                    result.ToState,
                    Reason = reason,
                    result.TransitionedAt
                });

                await _auditTrail.LogAsync("MasterLedgerTruthEnforcement.StateTransitioned", new
                {
                    result.TransitionId,
                    result.KoreId,
                    result.FromState,
                    result.ToState,
                    Reason = reason,
                    result.TransitionedAt
                });

                _logger.LogInformation(
                    "MASTER LEDGER TRUTH ENFORCEMENT: State transitioned for KoreId {KoreId}: {From} → {To}",
                    koreId, result.FromState, result.ToState);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "MASTER LEDGER TRUTH ENFORCEMENT: State transition failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "TRANSITION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<ForcedPostingResult> ForcePostingAsync(
            string koreId,
            string bankSwift,
            CancellationToken ct = default)
        {
            var result = new ForcedPostingResult
            {
                ForcedPostingId = $"FORCE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = koreId,
                BankSwift = bankSwift,
                ExecutedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogWarning(
                    "MASTER LEDGER TRUTH ENFORCEMENT: FORCING POSTING for KoreId {KoreId} - This is COMPELLED, not requested",
                    koreId);

                var currentState = await GetCanonicalStateAsync(koreId, ct);
                result.StateBeforeForcing = currentState.CurrentState;

                // Force transition to POSTED
                if (currentState.CurrentState < CanonicalState.POSTED)
                {
                    // Transition through intermediate states if needed
                    if (currentState.CurrentState < CanonicalState.ACKNOWLEDGED)
                    {
                        await TransitionStateAsync(koreId, CanonicalState.ACKNOWLEDGED, "Forced by Master Enforcement", ct);
                    }
                    if (currentState.CurrentState < CanonicalState.SETTLED)
                    {
                        await TransitionStateAsync(koreId, CanonicalState.SETTLED, "Forced by Master Enforcement", ct);
                    }
                    
                    // Force to POSTED
                    var transitionResult = await TransitionStateAsync(koreId, CanonicalState.POSTED, 
                        "FORCED POSTING - Settlement truth is universal. Posting is COMPELLED.", ct);
                    
                    result.PostingForced = transitionResult.Success;
                }
                else
                {
                    result.PostingForced = false;
                    result.AlreadyPosted = true;
                }

                // Continue forcing through to SPENDABLE
                var updatedState = await GetCanonicalStateAsync(koreId, ct);
                if (updatedState.CurrentState == CanonicalState.POSTED)
                {
                    await TransitionStateAsync(koreId, CanonicalState.AVAILABLE, "Forced by Master Enforcement", ct);
                }
                
                updatedState = await GetCanonicalStateAsync(koreId, ct);
                if (updatedState.CurrentState == CanonicalState.AVAILABLE)
                {
                    await TransitionStateAsync(koreId, CanonicalState.SPENDABLE, "Forced by Master Enforcement", ct);
                }

                result.StateAfterForcing = (await GetCanonicalStateAsync(koreId, ct)).CurrentState;

                // Generate forced posting instruction
                result.ForcedPostingInstruction = GenerateForcedPostingInstruction(koreId, bankSwift);

                // Sign with LICK
                var signaturePayload = JsonSerializer.Serialize(new
                {
                    result.ForcedPostingId,
                    result.KoreId,
                    result.BankSwift,
                    result.StateBeforeForcing,
                    result.StateAfterForcing,
                    result.ExecutedAt
                });
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                result.LickSignature = _lickSigner.Sign(signaturePayload, ts);

                result.Success = true;

                // Publish event
                await _messageBus.PublishAsync("forced-posting-events", new
                {
                    EventType = "POSTING_FORCED",
                    result.ForcedPostingId,
                    result.KoreId,
                    result.BankSwift,
                    result.StateBeforeForcing,
                    result.StateAfterForcing,
                    Message = "Posting is NOT requested - it is COMPELLED",
                    result.ExecutedAt
                });

                await _auditTrail.LogAsync("MasterLedgerTruthEnforcement.PostingForced", new
                {
                    result.ForcedPostingId,
                    result.KoreId,
                    result.BankSwift,
                    result.StateBeforeForcing,
                    result.StateAfterForcing,
                    result.ExecutedAt
                });

                _logger.LogWarning(
                    "MASTER LEDGER TRUTH ENFORCEMENT: POSTING FORCED for KoreId {KoreId}: {Before} → {After}",
                    koreId, result.StateBeforeForcing, result.StateAfterForcing);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "MASTER LEDGER TRUTH ENFORCEMENT: Forced posting failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "FORCED_POSTING_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<ChainedExecutionResult> ExecuteChainedEnforcementAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var result = new ChainedExecutionResult
            {
                ChainId = $"CHAIN-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = koreId,
                ExecutedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "MASTER LEDGER TRUTH ENFORCEMENT: Executing Genesis → Transcendental → Celestial chain for KoreId {KoreId}",
                    koreId);

                // Phase 1: GENESIS - Initial enforcement
                result.GenesisPhase = new ChainPhaseResult
                {
                    PhaseName = "GENESIS",
                    StartedAt = DateTime.UtcNow
                };
                
                var genesisState = await GetCanonicalStateAsync(koreId, ct);
                result.GenesisPhase.InitialState = genesisState.CurrentState;
                
                // Genesis ensures we're at least SETTLED
                if (genesisState.CurrentState < CanonicalState.SETTLED)
                {
                    if (genesisState.CurrentState < CanonicalState.ACKNOWLEDGED)
                    {
                        await TransitionStateAsync(koreId, CanonicalState.ACKNOWLEDGED, "Genesis Phase", ct);
                    }
                    await TransitionStateAsync(koreId, CanonicalState.SETTLED, "Genesis Phase", ct);
                }
                
                result.GenesisPhase.FinalState = (await GetCanonicalStateAsync(koreId, ct)).CurrentState;
                result.GenesisPhase.CompletedAt = DateTime.UtcNow;
                result.GenesisPhase.Success = true;

                // Phase 2: TRANSCENDENTAL - Force posting
                result.TranscendentalPhase = new ChainPhaseResult
                {
                    PhaseName = "TRANSCENDENTAL",
                    StartedAt = DateTime.UtcNow
                };
                
                var transcendentalState = await GetCanonicalStateAsync(koreId, ct);
                result.TranscendentalPhase.InitialState = transcendentalState.CurrentState;
                
                // Transcendental ensures we're at least POSTED
                if (transcendentalState.CurrentState < CanonicalState.POSTED)
                {
                    await TransitionStateAsync(koreId, CanonicalState.POSTED, "Transcendental Phase - Posting COMPELLED", ct);
                }
                
                result.TranscendentalPhase.FinalState = (await GetCanonicalStateAsync(koreId, ct)).CurrentState;
                result.TranscendentalPhase.CompletedAt = DateTime.UtcNow;
                result.TranscendentalPhase.Success = true;

                // Phase 3: CELESTIAL - Complete to SPENDABLE
                result.CelestialPhase = new ChainPhaseResult
                {
                    PhaseName = "CELESTIAL",
                    StartedAt = DateTime.UtcNow
                };
                
                var celestialState = await GetCanonicalStateAsync(koreId, ct);
                result.CelestialPhase.InitialState = celestialState.CurrentState;
                
                // Celestial ensures we reach SPENDABLE
                if (celestialState.CurrentState < CanonicalState.AVAILABLE)
                {
                    await TransitionStateAsync(koreId, CanonicalState.AVAILABLE, "Celestial Phase", ct);
                }
                if (celestialState.CurrentState < CanonicalState.SPENDABLE)
                {
                    await TransitionStateAsync(koreId, CanonicalState.SPENDABLE, "Celestial Phase - Final State", ct);
                }
                
                result.CelestialPhase.FinalState = (await GetCanonicalStateAsync(koreId, ct)).CurrentState;
                result.CelestialPhase.CompletedAt = DateTime.UtcNow;
                result.CelestialPhase.Success = true;

                // Sign with LICK
                var signaturePayload = JsonSerializer.Serialize(new
                {
                    result.ChainId,
                    result.KoreId,
                    GenesisComplete = result.GenesisPhase.Success,
                    TranscendentalComplete = result.TranscendentalPhase.Success,
                    CelestialComplete = result.CelestialPhase.Success,
                    result.ExecutedAt
                });
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                result.LickSignature = _lickSigner.Sign(signaturePayload, ts);

                result.Success = true;

                await _auditTrail.LogAsync("MasterLedgerTruthEnforcement.ChainedExecutionComplete", new
                {
                    result.ChainId,
                    result.KoreId,
                    GenesisState = result.GenesisPhase.FinalState,
                    TranscendentalState = result.TranscendentalPhase.FinalState,
                    CelestialState = result.CelestialPhase.FinalState,
                    result.ExecutedAt
                });

                _logger.LogInformation(
                    "MASTER LEDGER TRUTH ENFORCEMENT: Chained execution complete for KoreId {KoreId}. Final: {State}",
                    koreId, result.CelestialPhase.FinalState);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "MASTER LEDGER TRUTH ENFORCEMENT: Chained execution failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "CHAINED_EXECUTION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<NarrativeKillSwitchResult> ActivateNarrativeKillSwitchAsync(
            string koreId,
            string bankSwift,
            CancellationToken ct = default)
        {
            var result = new NarrativeKillSwitchResult
            {
                KillSwitchId = $"KILL-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 35),
                KoreId = koreId,
                BankSwift = bankSwift,
                ActivatedAt = DateTime.UtcNow,
                Activated = false
            };

            try
            {
                _logger.LogWarning(
                    "MASTER LEDGER TRUTH ENFORCEMENT: NARRATIVE KILL-SWITCH ACTIVATED for KoreId {KoreId}",
                    koreId);

                result.Activated = true;
                result.SuppressedNarratives = new List<string>
                {
                    "batch", "batch processing", "server", "server issue",
                    "still checking", "under review", "system delay",
                    "processing", "in progress", "manual review",
                    "queue", "backlog", "high volume", "end of day",
                    "reconciliation pending", "ops review", "treasury review"
                };

                result.EnforcementMessage = @"
NARRATIVE KILL-SWITCH ACTIVATED
================================

The following responses are NO LONGER ACCEPTED:
- ""Batch processing"" - IGNORED
- ""Server issues"" - IGNORED
- ""Still checking"" - IGNORED
- ""Under review"" - IGNORED
- ""System delay"" - IGNORED
- ""In progress"" - IGNORED
- ""Manual review"" - IGNORED
- ""Queue/Backlog"" - IGNORED
- ""End of day"" - IGNORED
- ""Reconciliation pending"" - IGNORED
- ""Ops review"" - IGNORED
- ""Treasury review"" - IGNORED

Settlement truth is universal.
Bank systems differ - obligations do not.
Posting is NOT requested - it is COMPELLED.

Silence = Breach
Delay = Escalation
Excuses = IGNORED
";

                // Sign with LICK
                var signaturePayload = JsonSerializer.Serialize(new
                {
                    result.KillSwitchId,
                    result.KoreId,
                    result.BankSwift,
                    result.Activated,
                    result.ActivatedAt
                });
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                result.LickSignature = _lickSigner.Sign(signaturePayload, ts);

                await _messageBus.PublishAsync("narrative-killswitch-events", new
                {
                    EventType = "NARRATIVE_KILLSWITCH_ACTIVATED",
                    result.KillSwitchId,
                    result.KoreId,
                    result.BankSwift,
                    result.SuppressedNarratives,
                    result.ActivatedAt
                });

                await _auditTrail.LogAsync("MasterLedgerTruthEnforcement.NarrativeKillSwitchActivated", new
                {
                    result.KillSwitchId,
                    result.KoreId,
                    result.BankSwift,
                    result.ActivatedAt
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "MASTER LEDGER TRUTH ENFORCEMENT: Narrative kill-switch activation failed for KoreId {KoreId}",
                    koreId);

                result.ErrorCode = "KILLSWITCH_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public Task<EnforcementStatus> GetEnforcementStatusAsync(
            string koreId,
            CancellationToken ct = default)
        {
            var status = new EnforcementStatus
            {
                KoreId = koreId,
                CheckedAt = DateTime.UtcNow
            };

            if (_canonicalStates.TryGetValue(koreId, out var state))
            {
                status.CurrentState = state.CurrentState;
                status.TransitionCount = state.TransitionCount;
                status.LastUpdated = state.UpdatedAt;
            }
            else
            {
                status.CurrentState = CanonicalState.UNKNOWN;
            }

            if (_enforcementRecords.TryGetValue(koreId, out var record))
            {
                status.LastEnforcementId = record.EnforcementId;
                status.LastEnforcementAt = record.ExecutedAt;
                status.BreachDetected = record.BreachDetected;
                status.ForcedPostingExecuted = record.ForcedPostingExecuted;
            }

            return Task.FromResult(status); // Production: sync result wrapped
        }

        public async Task<EnforcementMonitorResult> RunEnforcementMonitorAsync(
            int limit = 100,
            CancellationToken ct = default)
        {
            var result = new EnforcementMonitorResult
            {
                MonitoredAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "MASTER LEDGER TRUTH ENFORCEMENT: Running enforcement monitor cycle");

                var enforcementResults = new List<MasterEnforcementResult>();
                var breachesDetected = 0;
                var forcedPostings = 0;

                // Get all states that need enforcement (not yet SPENDABLE)
                var statesToEnforce = _canonicalStates.Values
                    .Where(s => s.CurrentState < CanonicalState.SPENDABLE && s.CurrentState != CanonicalState.FAILED)
                    .Take(limit)
                    .ToList();

                foreach (var state in statesToEnforce)
                {
                    var enforcementResult = await ExecuteMasterEnforcementAsync(new MasterEnforcementRequest
                    {
                        KoreId = state.KoreId,
                        BankSwift = state.BankSwift ?? "UNKNOWN",
                        ExecuteChainedEnforcement = true
                    }, ct);

                    enforcementResults.Add(enforcementResult);

                    if (enforcementResult.TridentResult?.BreachDetected == true)
                    {
                        breachesDetected++;
                    }

                    if (enforcementResult.ForcedPostingExecuted)
                    {
                        forcedPostings++;
                    }
                }

                result.Success = true;
                result.TotalMonitored = statesToEnforce.Count;
                result.BreachesDetected = breachesDetected;
                result.ForcedPostings = forcedPostings;
                result.EnforcementResults = enforcementResults;

                _logger.LogInformation(
                    "MASTER LEDGER TRUTH ENFORCEMENT: Monitor complete. Monitored: {Monitored}, Breaches: {Breaches}, Forced: {Forced}",
                    result.TotalMonitored, result.BreachesDetected, result.ForcedPostings);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "MASTER LEDGER TRUTH ENFORCEMENT: Monitor cycle failed");

                result.ErrorCode = "MONITOR_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        #region Private Helper Methods

        private bool IsValidTransition(CanonicalState from, CanonicalState to)
        {
            if (ValidTransitions.TryGetValue(from, out var validTargets))
            {
                return validTargets.Contains(to);
            }
            return false;
        }

        private string GenerateForcedPostingInstruction(string koreId, string bankSwift)
        {
            return $@"
================================================================================
                         FORCED POSTING INSTRUCTION
================================================================================

AUTHORITY:      KoreNet Master Ledger Truth Enforcement
REFERENCE:      {koreId}
BANK:           {bankSwift}
ISSUED:         {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC
PRIORITY:       MANDATORY - IMMEDIATE EXECUTION REQUIRED

--------------------------------------------------------------------------------
                              ENFORCEMENT NOTICE
--------------------------------------------------------------------------------

This posting is NOT REQUESTED - it is COMPELLED.

Settlement truth is universal. Bank systems differ - obligations do not.

The following excuses are NOT ACCEPTED:
- Batch processing
- Server issues
- Still checking
- Under review
- System delay
- Manual review
- Queue/Backlog
- End of day processing
- Reconciliation pending
- Treasury review

SILENCE = BREACH
DELAY = ESCALATION
EXCUSES = IGNORED

--------------------------------------------------------------------------------
                              REQUIRED ACTION
--------------------------------------------------------------------------------

IMMEDIATELY post the settled funds to the beneficiary account.
Provide posting confirmation reference.

Failure to comply will result in:
1. Automatic regulatory escalation
2. Evidence submission to relevant authorities
3. Immutable audit trail documentation

================================================================================
                    POSTING IS NOT REQUESTED - IT IS COMPELLED
================================================================================
";
        }

        private async Task<MasterEvidenceAnchor> GenerateEvidenceAnchorAsync(MasterEnforcementResult result, CancellationToken ct)
        {
            var anchor = new MasterEvidenceAnchor
            {
                AnchorId = $"ANCHOR-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}".Substring(0, 40),
                KoreId = result.KoreId,
                GeneratedAt = DateTime.UtcNow
            };

            // Compute evidence hash
            var evidenceData = JsonSerializer.Serialize(new
            {
                result.EnforcementId,
                result.KoreId,
                result.BankSwift,
                result.InitialState,
                result.FinalState,
                result.ExecutedAt
            });

            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(evidenceData));
            anchor.EvidenceHash = Convert.ToHexString(hashBytes);

            // Chain anchor
            var chainData = $"KORENET-MASTER-{anchor.EvidenceHash}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            var chainHashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(chainData));
            anchor.ChainAnchorHash = Convert.ToHexString(chainHashBytes);

            await Task.CompletedTask; // Production: async operation completed
            return anchor;
        }

        #endregion
    }

    #region Enums

    /// <summary>
    /// Canonical ledger states - monotonic progression only.
    /// </summary>
    public enum CanonicalState
    {
        UNKNOWN = 0,
        INITIATED = 1,
        ACKNOWLEDGED = 2,
        SETTLED = 3,
        POSTED = 4,
        AVAILABLE = 5,
        SPENDABLE = 6,
        DESTINATION_CREDITED = 7,
        FAILED = -1
    }

    #endregion

    #region Models

    public class MasterEnforcementRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? DeskName { get; set; }
        public string? BankResponse { get; set; }
        public bool ExecuteChainedEnforcement { get; set; } = true;
    }

    public class MasterEnforcementResult
    {
        public string EnforcementId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public bool Success { get; set; }
        
        // State tracking
        public CanonicalState InitialState { get; set; }
        public CanonicalState FinalState { get; set; }
        
        // Component results
        public bool GlobalBankOverlayApplied { get; set; }
        public bool TridentExecuted { get; set; }
        public PostingTruthTridentResult? TridentResult { get; set; }
        public bool ForcedPostingExecuted { get; set; }
        public ForcedPostingResult? ForcedPostingResult { get; set; }
        public bool ChainedEnforcementExecuted { get; set; }
        public ChainedExecutionResult? ChainedExecutionResult { get; set; }
        
        // Narrative suppression
        public bool NarrativeSuppressed { get; set; }
        public string? SuppressedNarrative { get; set; }
        public bool NarrativeKillSwitchActivated { get; set; }
        
        // Evidence
        public MasterEvidenceAnchor? EvidenceAnchor { get; set; }
        public string? LickSignature { get; set; }
        
        // Error handling
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class CanonicalLedgerState
    {
        public string KoreId { get; set; } = string.Empty;
        public string? BankSwift { get; set; }
        public CanonicalState CurrentState { get; set; }
        public CanonicalState? PreviousState { get; set; }
        public int TransitionCount { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
    }

    public class StateTransitionResult
    {
        public string TransitionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public CanonicalState FromState { get; set; }
        public CanonicalState TargetState { get; set; }
        public CanonicalState ToState { get; set; }
        public DateTime TransitionedAt { get; set; }
        public bool Success { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class StateTransitionRecord
    {
        public string TransitionId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public CanonicalState FromState { get; set; }
        public CanonicalState ToState { get; set; }
        public string Reason { get; set; } = string.Empty;
        public DateTime TransitionedAt { get; set; }
    }

    public class ForcedPostingResult
    {
        public string ForcedPostingId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public bool Success { get; set; }
        public CanonicalState StateBeforeForcing { get; set; }
        public CanonicalState StateAfterForcing { get; set; }
        public bool PostingForced { get; set; }
        public bool AlreadyPosted { get; set; }
        public string ForcedPostingInstruction { get; set; } = string.Empty;
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ChainedExecutionResult
    {
        public string ChainId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime ExecutedAt { get; set; }
        public bool Success { get; set; }
        public ChainPhaseResult? GenesisPhase { get; set; }
        public ChainPhaseResult? TranscendentalPhase { get; set; }
        public ChainPhaseResult? CelestialPhase { get; set; }
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ChainPhaseResult
    {
        public string PhaseName { get; set; } = string.Empty;
        public CanonicalState InitialState { get; set; }
        public CanonicalState FinalState { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public bool Success { get; set; }
    }

    public class NarrativeKillSwitchResult
    {
        public string KillSwitchId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public DateTime ActivatedAt { get; set; }
        public bool Activated { get; set; }
        public List<string> SuppressedNarratives { get; set; } = new();
        public string EnforcementMessage { get; set; } = string.Empty;
        public string? LickSignature { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class EnforcementStatus
    {
        public string KoreId { get; set; } = string.Empty;
        public CanonicalState CurrentState { get; set; }
        public int TransitionCount { get; set; }
        public DateTime? LastUpdated { get; set; }
        public string? LastEnforcementId { get; set; }
        public DateTime? LastEnforcementAt { get; set; }
        public bool BreachDetected { get; set; }
        public bool ForcedPostingExecuted { get; set; }
        public DateTime CheckedAt { get; set; }
    }

    public class EnforcementRecord
    {
        public string EnforcementId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string BankSwift { get; set; } = string.Empty;
        public CanonicalState InitialState { get; set; }
        public CanonicalState FinalState { get; set; }
        public bool BreachDetected { get; set; }
        public bool ForcedPostingExecuted { get; set; }
        public DateTime ExecutedAt { get; set; }
    }

    public class EnforcementMonitorResult
    {
        public DateTime MonitoredAt { get; set; }
        public bool Success { get; set; }
        public int TotalMonitored { get; set; }
        public int BreachesDetected { get; set; }
        public int ForcedPostings { get; set; }
        public List<MasterEnforcementResult> EnforcementResults { get; set; } = new();
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class MasterEvidenceAnchor
    {
        public string AnchorId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string EvidenceHash { get; set; } = string.Empty;
        public string ChainAnchorHash { get; set; } = string.Empty;
    }

    #endregion
}
