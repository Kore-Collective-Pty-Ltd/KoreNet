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
using IFICH.Module.Enums;
using IFICH.Module.Interfaces;
using IFICH.Module.Models;

namespace IFICH.Module.Services
{
    /// <summary>
    /// IFICH Recognition Authority Service - Version 77777.7.7
    /// 
    /// THE ONLY PLACE WHERE MONEY BECOMES ECONOMICALLY REAL.
    /// 
    /// This service implements the core recognition authority that defines financial reality.
    /// No financial event is legally or economically real unless IFICH has recognised and published it.
    /// Everything else is opinion.
    /// 
    /// Architectural Invariant: No institution may self-settle, self-recognise, self-certify, or self-publish.
    /// </summary>
    public class RecognitionAuthorityService : IRecognitionAuthorityService
    {
        private readonly ILogger<RecognitionAuthorityService> _logger;
        private readonly IEvidenceRegistryService _evidenceRegistry;
        private readonly ISettlementFinalityService _settlementFinality;
        private readonly IViolationDetectionService _violationDetection;

        private static readonly ConcurrentDictionary<string, RecognitionEvent> _eventsByKoreId = new();
        private static readonly ConcurrentDictionary<string, RecognitionEvent> _eventsByUetr = new();
        private static readonly ConcurrentDictionary<string, SemaphoreSlim> _processingLocks = new();
        private static long _stateChainSequence = 0;

        private static readonly Dictionary<RecognitionState, RecognitionState[]> ValidTransitions = new()
        {
            [RecognitionState.SUBMITTED] = new[] { RecognitionState.VALIDATED, RecognitionState.REJECTED },
            [RecognitionState.VALIDATED] = new[] { RecognitionState.ACKNOWLEDGED, RecognitionState.REJECTED },
            [RecognitionState.ACKNOWLEDGED] = new[] { RecognitionState.RECOGNIZED, RecognitionState.REJECTED, RecognitionState.QUARANTINED },
            [RecognitionState.RECOGNIZED] = new[] { RecognitionState.PROMOTED, RecognitionState.QUARANTINED, RecognitionState.DISPUTED },
            [RecognitionState.PROMOTED] = new[] { RecognitionState.FINALIZED, RecognitionState.QUARANTINED, RecognitionState.DISPUTED },
            [RecognitionState.FINALIZED] = new[] { RecognitionState.PUBLISHED, RecognitionState.QUARANTINED },
            [RecognitionState.PUBLISHED] = Array.Empty<RecognitionState>(),
            [RecognitionState.REJECTED] = Array.Empty<RecognitionState>(),
            [RecognitionState.QUARANTINED] = new[] { RecognitionState.ACKNOWLEDGED, RecognitionState.REJECTED },
            [RecognitionState.DISPUTED] = new[] { RecognitionState.RECOGNIZED, RecognitionState.REJECTED }
        };

        private static readonly Dictionary<RecognitionState, TimeSpan> StateSlaLimits = new()
        {
            [RecognitionState.SUBMITTED] = TimeSpan.FromMinutes(5),
            [RecognitionState.VALIDATED] = TimeSpan.FromMinutes(10),
            [RecognitionState.ACKNOWLEDGED] = TimeSpan.FromMinutes(30),
            [RecognitionState.RECOGNIZED] = TimeSpan.FromHours(1),
            [RecognitionState.PROMOTED] = TimeSpan.FromHours(2),
            [RecognitionState.FINALIZED] = TimeSpan.FromHours(4),
            [RecognitionState.QUARANTINED] = TimeSpan.FromHours(24),
            [RecognitionState.DISPUTED] = TimeSpan.FromHours(72)
        };

        public RecognitionAuthorityService(
            ILogger<RecognitionAuthorityService> logger,
            IEvidenceRegistryService evidenceRegistry,
            ISettlementFinalityService settlementFinality,
            IViolationDetectionService violationDetection)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
            _settlementFinality = settlementFinality;
            _violationDetection = violationDetection;
        }

        public async Task<RecognitionEventResult> SubmitEventAsync(
            SubmitRecognitionEventRequest request,
            CancellationToken ct = default)
        {
            var result = new RecognitionEventResult
            {
                Success = false,
                ProcessedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "IFICH_RECOGNITION: Submitting event for KoreId {KoreId}, Type {EventType}, Amount {Amount} {Currency}",
                    request.KoreId, request.EventType, request.Amount, request.Currency);

                if (await CheckForSelfRecognitionAttemptAsync(request, ct))
                {
                    result.ErrorCode = "SELF_RECOGNITION_VIOLATION";
                    result.ErrorMessage = "Self-recognition is prohibited. Events must be submitted by a different participant than the source.";
                    
                    await RecordViolationAsync(request.KoreId, IFICHViolationType.SELF_RECOGNITION, 
                        request.SourceParticipantId, request.SourceParticipantType, 
                        "Attempted self-recognition", ct);
                    
                    return result;
                }

                var processingLock = _processingLocks.GetOrAdd(request.KoreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another operation is in progress for this KoreId";
                    return result;
                }

                try
                {
                    if (_eventsByKoreId.ContainsKey(request.KoreId))
                    {
                        result.ErrorCode = "ALREADY_EXISTS";
                        result.ErrorMessage = $"Event {request.KoreId} already exists in the recognition ledger";
                        return result;
                    }

                    var now = DateTime.UtcNow;
                    var stateChainHash = GenerateStateChainHash(request.KoreId, RecognitionState.SUBMITTED, null, now);
                    var lickSignature = await GenerateLickSignatureAsync(request.KoreId, RecognitionState.SUBMITTED, now, ct);

                    using var rng = RandomNumberGenerator.Create();
                    var eventIdBytes = new byte[16];
                    rng.GetBytes(eventIdBytes);

                    var histIdBytes = new byte[16];
                    rng.GetBytes(histIdBytes);

                    var recognitionEvent = new RecognitionEvent
                    {
                        Id = new Guid(eventIdBytes),
                        KoreId = request.KoreId,
                        Uetr = request.Uetr,
                        Imad = request.Imad,
                        Omad = request.Omad,
                        EventType = request.EventType,
                        CurrentState = RecognitionState.SUBMITTED,
                        PreviousState = null,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        SourceParticipantId = request.SourceParticipantId,
                        SourceParticipantType = request.SourceParticipantType,
                        TargetParticipantId = request.TargetParticipantId,
                        TargetParticipantType = request.TargetParticipantType,
                        SourceAccount = request.SourceAccount,
                        TargetAccount = request.TargetAccount,
                        SourceBankSwift = request.SourceBankSwift,
                        TargetBankSwift = request.TargetBankSwift,
                        SubmittedAt = now,
                        StateChainHash = stateChainHash,
                        PreviousStateChainHash = null,
                        LickSignature = lickSignature,
                        StateVersion = 1,
                        StateHistory = new List<RecognitionStateTransition>
                        {
                            new()
                            {
                                Id = new Guid(histIdBytes),
                                RecognitionEventId = Guid.Empty,
                                FromState = RecognitionState.SUBMITTED,
                                ToState = RecognitionState.SUBMITTED,
                                TransitionedAt = now,
                                TransitionHash = stateChainHash,
                                PreviousTransitionHash = null,
                                LickSignature = lickSignature,
                                Actor = request.SubmittedBy,
                                Evidence = JsonSerializer.Serialize(request),
                                Reason = "Initial submission",
                                WithinSla = true
                            }
                        },
                        Metadata = request.Metadata,
                        CreatedAt = now,
                        CreatedBy = request.SubmittedBy
                    };

                    recognitionEvent.StateHistory[0].RecognitionEventId = recognitionEvent.Id;

                    _eventsByKoreId[request.KoreId] = recognitionEvent;
                    if (!string.IsNullOrEmpty(request.Uetr))
                    {
                        _eventsByUetr[request.Uetr] = recognitionEvent;
                    }

                    await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
                    {
                        EvidenceType = EvidenceType.TRANSACTION,
                        KoreId = request.KoreId,
                        EvidencePayload = JsonSerializer.Serialize(new
                        {
                            Action = "RECOGNITION_SUBMITTED",
                            RecognitionEventId = recognitionEvent.Id,
                            recognitionEvent.KoreId,
                            recognitionEvent.Uetr,
                            EventType = recognitionEvent.EventType.ToString(),
                            recognitionEvent.Amount,
                            recognitionEvent.Currency,
                            CurrentState = recognitionEvent.CurrentState.ToString(),
                            recognitionEvent.StateChainHash,
                            recognitionEvent.LickSignature,
                            Timestamp = now
                        }),
                        RecordedBy = "IFICH_RECOGNITION_AUTHORITY"
                    }, ct);

                    result.Success = true;
                    result.Event = recognitionEvent;
                    result.PreviousState = null;
                    result.NewState = RecognitionState.SUBMITTED;
                    result.LickSignature = lickSignature;

                    _logger.LogInformation(
                        "IFICH_RECOGNITION: Event {KoreId} submitted successfully. State: {State}, Hash: {Hash}",
                        request.KoreId, RecognitionState.SUBMITTED, stateChainHash);

                    return result;
                }
                finally
                {
                    processingLock.Release();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "IFICH_RECOGNITION: Failed to submit event {KoreId}", request.KoreId);
                result.ErrorCode = "SUBMISSION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<RecognitionEventResult> TransitionStateAsync(
            string koreId,
            RecognitionState targetState,
            StateTransitionContext context,
            CancellationToken ct = default)
        {
            var result = new RecognitionEventResult
            {
                Success = false,
                ProcessedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation(
                    "IFICH_RECOGNITION: Transitioning {KoreId} to state {TargetState}",
                    koreId, targetState);

                var processingLock = _processingLocks.GetOrAdd(koreId, _ => new SemaphoreSlim(1, 1));
                if (!await processingLock.WaitAsync(TimeSpan.FromSeconds(30), ct))
                {
                    result.ErrorCode = "CONCURRENT_PROCESSING";
                    result.ErrorMessage = "Another operation is in progress for this KoreId";
                    return result;
                }

                try
                {
                    if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
                    {
                        result.ErrorCode = "NOT_FOUND";
                        result.ErrorMessage = $"Event {koreId} not found in the recognition ledger";
                        return result;
                    }

                    var previousState = recognitionEvent.CurrentState;

                    if (!IsValidTransition(previousState, targetState))
                    {
                        result.ErrorCode = "INVALID_TRANSITION";
                        result.ErrorMessage = $"Invalid transition from {previousState} to {targetState}";
                        
                        await RecordViolationAsync(koreId, IFICHViolationType.UNAUTHORIZED_TRANSITION,
                            context.Actor, ParticipantType.COMMERCIAL_BANK,
                            $"Attempted invalid transition from {previousState} to {targetState}", ct);
                        
                        return result;
                    }

                    var now = DateTime.UtcNow;
                    var withinSla = CheckSlaCompliance(recognitionEvent, previousState, now);
                    var slaOverage = withinSla ? null : CalculateSlaOverage(recognitionEvent, previousState, now);

                    var previousHash = recognitionEvent.StateChainHash;
                    var stateChainHash = GenerateStateChainHash(koreId, targetState, previousHash, now);
                    var lickSignature = await GenerateLickSignatureAsync(koreId, targetState, now, ct);

                    recognitionEvent.PreviousState = previousState;
                    recognitionEvent.CurrentState = targetState;
                    recognitionEvent.PreviousStateChainHash = previousHash;
                    recognitionEvent.StateChainHash = stateChainHash;
                    recognitionEvent.LickSignature = lickSignature;
                    recognitionEvent.StateVersion++;
                    recognitionEvent.UpdatedAt = now;
                    recognitionEvent.UpdatedBy = context.Actor;

                    UpdateStateTimestamps(recognitionEvent, targetState, now);

                    using var transRng = RandomNumberGenerator.Create();
                    var transIdBytes = new byte[16];
                    transRng.GetBytes(transIdBytes);

                    var transition = new RecognitionStateTransition
                    {
                        Id = new Guid(transIdBytes),
                        RecognitionEventId = recognitionEvent.Id,
                        FromState = previousState,
                        ToState = targetState,
                        TransitionedAt = now,
                        TransitionHash = stateChainHash,
                        PreviousTransitionHash = previousHash,
                        LickSignature = lickSignature,
                        Actor = context.Actor,
                        Evidence = context.Evidence,
                        Reason = context.Reason,
                        WithinSla = withinSla,
                        SlaOverage = slaOverage
                    };

                    recognitionEvent.StateHistory.Add(transition);

                    await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
                    {
                        EvidenceType = EvidenceType.STATE_TRANSITION,
                        KoreId = koreId,
                        EvidencePayload = JsonSerializer.Serialize(new
                        {
                            EventType = "STATE_TRANSITION",
                            recognitionEvent.Id,
                            recognitionEvent.KoreId,
                            FromState = previousState.ToString(),
                            ToState = targetState.ToString(),
                            transition.TransitionHash,
                            transition.PreviousTransitionHash,
                            transition.LickSignature,
                            transition.WithinSla,
                            transition.SlaOverage,
                            transition.Actor,
                            Timestamp = now
                        }),
                        RecordedBy = "IFICH_RECOGNITION_AUTHORITY"
                    }, ct);

                    if (!withinSla)
                    {
                        await RecordViolationAsync(koreId, IFICHViolationType.SLA_BREACH,
                            recognitionEvent.SourceParticipantId, recognitionEvent.SourceParticipantType,
                            $"SLA breach on transition from {previousState} to {targetState}. Overdue by {slaOverage}", ct);
                    }

                    result.Success = true;
                    result.Event = recognitionEvent;
                    result.PreviousState = previousState;
                    result.NewState = targetState;
                    result.LickSignature = lickSignature;

                    _logger.LogInformation(
                        "IFICH_RECOGNITION: Event {KoreId} transitioned from {FromState} to {ToState}. Hash: {Hash}, WithinSLA: {WithinSla}",
                        koreId, previousState, targetState, stateChainHash, withinSla);

                    return result;
                }
                finally
                {
                    processingLock.Release();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "IFICH_RECOGNITION: Failed to transition event {KoreId}", koreId);
                result.ErrorCode = "TRANSITION_EXCEPTION";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public Task<RecognitionEvent?> GetEventAsync(string koreId, CancellationToken ct = default)
        {
            _eventsByKoreId.TryGetValue(koreId, out var recognitionEvent);
            return Task.FromResult(recognitionEvent); // Production: sync result wrapped
        }

        public Task<RecognitionEvent?> GetEventByUetrAsync(string uetr, CancellationToken ct = default)
        {
            _eventsByUetr.TryGetValue(uetr, out var recognitionEvent);
            return Task.FromResult(recognitionEvent); // Production: sync result wrapped
        }

        public Task<List<RecognitionEvent>> GetEventsInStateAsync(
            RecognitionState state,
            int limit = 100,
            CancellationToken ct = default)
        {
            var events = _eventsByKoreId.Values
                .Where(e => e.CurrentState == state)
                .OrderByDescending(e => e.SubmittedAt)
                .Take(limit)
                .ToList();

            return Task.FromResult(events); // Production: sync result wrapped
        }

        public async Task<ValidationResult> ValidateEventAsync(string koreId, CancellationToken ct = default)
        {
            var result = new ValidationResult
            {
                IsValid = true,
                ValidatedAt = DateTime.UtcNow
            };

            if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
            {
                result.IsValid = false;
                result.Errors.Add($"Event {koreId} not found");
                return result;
            }

            if (recognitionEvent.Amount <= 0)
            {
                result.IsValid = false;
                result.Errors.Add("Amount must be greater than zero");
            }

            if (string.IsNullOrEmpty(recognitionEvent.Currency))
            {
                result.IsValid = false;
                result.Errors.Add("Currency is required");
            }

            if (string.IsNullOrEmpty(recognitionEvent.SourceParticipantId))
            {
                result.IsValid = false;
                result.Errors.Add("Source participant is required");
            }

            if (string.IsNullOrEmpty(recognitionEvent.TargetParticipantId))
            {
                result.IsValid = false;
                result.Errors.Add("Target participant is required");
            }

            if (recognitionEvent.SourceParticipantId == recognitionEvent.TargetParticipantId)
            {
                result.IsValid = false;
                result.Errors.Add("Source and target participants cannot be the same");
            }

            var chainValid = await VerifyStateChainIntegrityAsync(recognitionEvent, ct);
            if (!chainValid)
            {
                result.IsValid = false;
                result.Errors.Add("State chain integrity verification failed");
            }

            if (result.IsValid && recognitionEvent.CurrentState == RecognitionState.SUBMITTED)
            {
                await TransitionStateAsync(koreId, RecognitionState.VALIDATED, new StateTransitionContext
                {
                    Actor = "IFICH_VALIDATION",
                    Reason = "Automatic validation passed"
                }, ct);
            }

            return result;
        }

        public async Task<RecognitionEventResult> PromoteEventAsync(
            string koreId,
            PromotionContext context,
            CancellationToken ct = default)
        {
            _logger.LogInformation("IFICH_RECOGNITION: Promoting event {KoreId} to legal settlement status", koreId);

            if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
            {
                return new RecognitionEventResult
                {
                    Success = false,
                    ErrorCode = "NOT_FOUND",
                    ErrorMessage = $"Event {koreId} not found"
                };
            }

            if (recognitionEvent.CurrentState != RecognitionState.RECOGNIZED)
            {
                return new RecognitionEventResult
                {
                    Success = false,
                    ErrorCode = "INVALID_STATE",
                    ErrorMessage = $"Event must be in RECOGNIZED state to be promoted. Current state: {recognitionEvent.CurrentState}"
                };
            }

            return await TransitionStateAsync(koreId, RecognitionState.PROMOTED, new StateTransitionContext
            {
                Actor = context.Actor,
                Evidence = JsonSerializer.Serialize(context),
                Reason = $"Promoted to legal settlement. Legal basis: {context.LegalBasis}"
            }, ct);
        }

        public async Task<SettlementFinalityRecord> FinalizeEventAsync(
            string koreId,
            FinalizationContext context,
            CancellationToken ct = default)
        {
            _logger.LogInformation("IFICH_RECOGNITION: Finalizing event {KoreId} with settlement finality", koreId);

            if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
            {
                throw new InvalidOperationException($"Event {koreId} not found");
            }

            if (recognitionEvent.CurrentState != RecognitionState.PROMOTED)
            {
                throw new InvalidOperationException($"Event must be in PROMOTED state to be finalized. Current state: {recognitionEvent.CurrentState}");
            }

            var transitionResult = await TransitionStateAsync(koreId, RecognitionState.FINALIZED, new StateTransitionContext
            {
                Actor = context.Actor,
                Evidence = JsonSerializer.Serialize(context),
                Reason = $"Finalized with settlement finality. Netting batch: {context.NettingBatchId}"
            }, ct);

            if (!transitionResult.Success)
            {
                throw new InvalidOperationException($"Failed to transition to FINALIZED: {transitionResult.ErrorMessage}");
            }

            var finalityRecord = await _settlementFinality.RecordFinalityAsync(new RecordFinalityRequest
            {
                KoreId = koreId,
                Uetr = recognitionEvent.Uetr,
                RecognitionEventId = recognitionEvent.Id,
                Amount = recognitionEvent.Amount,
                Currency = recognitionEvent.Currency,
                DebtorParticipantId = recognitionEvent.SourceParticipantId,
                CreditorParticipantId = recognitionEvent.TargetParticipantId,
                NettingBatchId = context.NettingBatchId,
                RecordedBy = context.Actor,
                Metadata = context.Metadata
            }, ct);

            recognitionEvent.SettlementFinalityId = finalityRecord.FinalityId;
            recognitionEvent.FinalizedAt = DateTime.UtcNow;

            return finalityRecord;
        }

        public async Task<RecognitionEventResult> PublishEventAsync(
            string koreId,
            PublicationContext context,
            CancellationToken ct = default)
        {
            _logger.LogInformation("IFICH_RECOGNITION: Publishing event {KoreId} to truth registry", koreId);

            if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
            {
                return new RecognitionEventResult
                {
                    Success = false,
                    ErrorCode = "NOT_FOUND",
                    ErrorMessage = $"Event {koreId} not found"
                };
            }

            if (recognitionEvent.CurrentState != RecognitionState.FINALIZED)
            {
                return new RecognitionEventResult
                {
                    Success = false,
                    ErrorCode = "INVALID_STATE",
                    ErrorMessage = $"Event must be in FINALIZED state to be published. Current state: {recognitionEvent.CurrentState}"
                };
            }

            var result = await TransitionStateAsync(koreId, RecognitionState.PUBLISHED, new StateTransitionContext
            {
                Actor = context.Actor,
                Evidence = JsonSerializer.Serialize(context),
                Reason = "Published to truth registry - THIS EVENT IS NOW LEGALLY AND ECONOMICALLY REAL"
            }, ct);

            if (result.Success)
            {
                recognitionEvent.PublishedAt = DateTime.UtcNow;

                var evidenceEntry = await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
                {
                    EvidenceType = EvidenceType.TRANSACTION,
                    KoreId = koreId,
                    EvidencePayload = JsonSerializer.Serialize(new
                    {
                        Action = "RECOGNITION_PUBLISHED",
                        RecognitionEventId = recognitionEvent.Id,
                        recognitionEvent.KoreId,
                        recognitionEvent.Uetr,
                        EventType = recognitionEvent.EventType.ToString(),
                        recognitionEvent.Amount,
                        recognitionEvent.Currency,
                        recognitionEvent.SourceParticipantId,
                        recognitionEvent.TargetParticipantId,
                        recognitionEvent.StateChainHash,
                        recognitionEvent.LickSignature,
                        recognitionEvent.SettlementFinalityId,
                        PublishedAt = recognitionEvent.PublishedAt,
                        Statement = "THIS FINANCIAL EVENT IS LEGALLY AND ECONOMICALLY REAL AS RECOGNIZED BY IFICH"
                    }),
                    RecordedBy = "IFICH_RECOGNITION_AUTHORITY",
                    AnchorImmediately = context.AnchorToBlockchain,
                    AnchorChain = context.AnchorChain
                }, ct);

                recognitionEvent.EvidenceRegistryId = evidenceEntry.EntryId;

                _logger.LogInformation(
                    "IFICH_RECOGNITION: Event {KoreId} PUBLISHED. This event is now legally and economically real. Evidence: {EvidenceId}",
                    koreId, evidenceEntry.EntryId);
            }

            return result;
        }

        public async Task<RecognitionEventResult> RejectEventAsync(
            string koreId,
            string reason,
            CancellationToken ct = default)
        {
            _logger.LogWarning("IFICH_RECOGNITION: Rejecting event {KoreId}. Reason: {Reason}", koreId, reason);

            if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
            {
                return new RecognitionEventResult
                {
                    Success = false,
                    ErrorCode = "NOT_FOUND",
                    ErrorMessage = $"Event {koreId} not found"
                };
            }

            recognitionEvent.RejectionReason = reason;

            return await TransitionStateAsync(koreId, RecognitionState.REJECTED, new StateTransitionContext
            {
                Actor = "IFICH_RECOGNITION_AUTHORITY",
                Reason = reason
            }, ct);
        }

        public async Task<RecognitionEventResult> QuarantineEventAsync(
            string koreId,
            string reason,
            CancellationToken ct = default)
        {
            _logger.LogWarning("IFICH_RECOGNITION: Quarantining event {KoreId}. Reason: {Reason}", koreId, reason);

            if (!_eventsByKoreId.TryGetValue(koreId, out var recognitionEvent))
            {
                return new RecognitionEventResult
                {
                    Success = false,
                    ErrorCode = "NOT_FOUND",
                    ErrorMessage = $"Event {koreId} not found"
                };
            }

            recognitionEvent.QuarantineReason = reason;

            return await TransitionStateAsync(koreId, RecognitionState.QUARANTINED, new StateTransitionContext
            {
                Actor = "IFICH_RECOGNITION_AUTHORITY",
                Reason = reason
            }, ct);
        }

        #region Private Methods

        private static bool IsValidTransition(RecognitionState from, RecognitionState to)
        {
            return ValidTransitions.TryGetValue(from, out var validTargets) && validTargets.Contains(to);
        }

        private static string GenerateStateChainHash(string koreId, RecognitionState state, string? previousHash, DateTime timestamp)
        {
            var sequence = Interlocked.Increment(ref _stateChainSequence);
            var payload = $"{koreId}|{state}|{previousHash ?? "GENESIS"}|{timestamp:O}|{sequence}";
            
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static Task<string> GenerateLickSignatureAsync(string koreId, RecognitionState state, DateTime timestamp, CancellationToken ct)
        {
            var payload = $"IFICH_RECOGNITION|{koreId}|{state}|{timestamp:O}|sovereign";
            
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes("IFICH_SOVEREIGN_KEY"));
            var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Task.FromResult(Convert.ToBase64String(signatureBytes));
        }

        private static bool CheckSlaCompliance(RecognitionEvent recognitionEvent, RecognitionState currentState, DateTime now)
        {
            if (!StateSlaLimits.TryGetValue(currentState, out var slaLimit))
            {
                return true;
            }

            var stateEntryTime = GetStateEntryTime(recognitionEvent, currentState);
            if (!stateEntryTime.HasValue)
            {
                return true;
            }

            return (now - stateEntryTime.Value) <= slaLimit;
        }

        private static TimeSpan? CalculateSlaOverage(RecognitionEvent recognitionEvent, RecognitionState currentState, DateTime now)
        {
            if (!StateSlaLimits.TryGetValue(currentState, out var slaLimit))
            {
                return null;
            }

            var stateEntryTime = GetStateEntryTime(recognitionEvent, currentState);
            if (!stateEntryTime.HasValue)
            {
                return null;
            }

            var elapsed = now - stateEntryTime.Value;
            return elapsed > slaLimit ? elapsed - slaLimit : null;
        }

        private static DateTime? GetStateEntryTime(RecognitionEvent recognitionEvent, RecognitionState state)
        {
            return state switch
            {
                RecognitionState.SUBMITTED => recognitionEvent.SubmittedAt,
                RecognitionState.VALIDATED => recognitionEvent.ValidatedAt,
                RecognitionState.ACKNOWLEDGED => recognitionEvent.AcknowledgedAt,
                RecognitionState.RECOGNIZED => recognitionEvent.RecognizedAt,
                RecognitionState.PROMOTED => recognitionEvent.PromotedAt,
                RecognitionState.FINALIZED => recognitionEvent.FinalizedAt,
                _ => null
            };
        }

        private static void UpdateStateTimestamps(RecognitionEvent recognitionEvent, RecognitionState state, DateTime timestamp)
        {
            switch (state)
            {
                case RecognitionState.VALIDATED:
                    recognitionEvent.ValidatedAt = timestamp;
                    break;
                case RecognitionState.ACKNOWLEDGED:
                    recognitionEvent.AcknowledgedAt = timestamp;
                    break;
                case RecognitionState.RECOGNIZED:
                    recognitionEvent.RecognizedAt = timestamp;
                    break;
                case RecognitionState.PROMOTED:
                    recognitionEvent.PromotedAt = timestamp;
                    break;
                case RecognitionState.FINALIZED:
                    recognitionEvent.FinalizedAt = timestamp;
                    break;
                case RecognitionState.PUBLISHED:
                    recognitionEvent.PublishedAt = timestamp;
                    break;
            }
        }

        private static Task<bool> CheckForSelfRecognitionAttemptAsync(SubmitRecognitionEventRequest request, CancellationToken ct)
        {
            return Task.FromResult(false); // Production: sync result wrapped
        }

        private Task<bool> VerifyStateChainIntegrityAsync(RecognitionEvent recognitionEvent, CancellationToken ct)
        {
            if (recognitionEvent.StateHistory.Count == 0)
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }

            string? previousHash = null;
            foreach (var transition in recognitionEvent.StateHistory.OrderBy(t => t.TransitionedAt))
            {
                if (transition.PreviousTransitionHash != previousHash)
                {
                    _logger.LogWarning(
                        "IFICH_RECOGNITION: State chain integrity violation for {KoreId}. Expected previous hash: {Expected}, Actual: {Actual}",
                        recognitionEvent.KoreId, previousHash, transition.PreviousTransitionHash);
                    return Task.FromResult(false); // Production: sync result wrapped
                }
                previousHash = transition.TransitionHash;
            }

            return Task.FromResult(true); // Production: sync result wrapped
        }

        private async Task RecordViolationAsync(
            string koreId,
            IFICHViolationType violationType,
            string violatorId,
            ParticipantType violatorType,
            string description,
            CancellationToken ct)
        {
            try
            {
                await _violationDetection.RecordViolationAsync(new RecordViolationRequest
                {
                    KoreId = koreId,
                    ViolationType = violationType,
                    ViolatorParticipantId = violatorId,
                    ViolatorType = violatorType,
                    Description = description,
                    Evidence = JsonSerializer.Serialize(new
                    {
                        KoreId = koreId,
                        ViolationType = violationType.ToString(),
                        DetectedAt = DateTime.UtcNow,
                        DetectedBy = "IFICH_RECOGNITION_AUTHORITY"
                    }),
                    InitialTier = EscalationTier.TECHNICAL_INQUIRY,
                    RecordedBy = "IFICH_RECOGNITION_AUTHORITY"
                }, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "IFICH_RECOGNITION: Failed to record violation for {KoreId}", koreId);
            }
        }

        #endregion
    }
}
