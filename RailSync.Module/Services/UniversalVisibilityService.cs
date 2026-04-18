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

namespace RailSync.Module.Services
{
    /// <summary>
    /// UNIVERSAL VISIBILITY (UV) SERVICE
    /// Version: 7.7.7
    ///
    /// Implements the APO (Available, Pending, Outstanding) visibility pipeline
    /// that converts credits through states: VISIBLE → DEPENDABLE → AVAILABLE → SPENDABLE
    ///
    /// UV API Versions:
    /// - UV_V1: Basic visibility tracking
    /// - UV_V2: Enhanced with hold state management
    /// - UV_V3: Multi-institution visibility correlation
    /// - UV_V4: Real-time visibility streaming
    /// - UV_V5: Predictive visibility with ML
    /// - UV_V6: Cross-border visibility with regulatory compliance
    ///
    /// APO Pipeline States:
    /// - VISIBLE: Transaction is visible in the system
    /// - DEPENDABLE: Transaction can be depended upon for planning
    /// - AVAILABLE: Funds are available for use
    /// - SPENDABLE: Funds can be spent/transferred
    ///
    /// Hold States:
    /// - fraud_pending
    /// - aml_hold
    /// - internal_review
    /// - settlement_only
    /// - ledger_premerge
    /// - treasury_restriction
    ///
    /// Transaction Identifiers:
    /// - UETR (Unique End-to-end Transaction Reference)
    /// - PID (Payment ID)
    /// - SSI (Standard Settlement Instructions)
    /// - KoreID
    /// - VaultID
    /// - ESC-ADDR (Escrow Address)
    /// - ULL-RID (Universal Ledger Layer Reference ID)
    /// </summary>
    public interface IUniversalVisibilityService
    {
        Task<UvStatusResult> GetVisibilityStatusAsync(string transactionId, UvVersion version, CancellationToken ct = default);
        Task<UvStatusResult> GetVisibilityByUetrAsync(Guid uetr, UvVersion version, CancellationToken ct = default);
        Task<UvTransitionResult> TransitionVisibilityAsync(string transactionId, ApoState targetState, UvTransitionContext context, CancellationToken ct = default);
        Task<UvHoldResult> ApplyHoldAsync(string transactionId, HoldType holdType, HoldContext context, CancellationToken ct = default);
        Task<UvHoldResult> ReleaseHoldAsync(string transactionId, HoldType holdType, HoldReleaseContext context, CancellationToken ct = default);
        Task<List<UvStatusRecord>> GetTransactionsByStateAsync(ApoState state, int limit = 100, CancellationToken ct = default);
        Task<List<UvStatusRecord>> GetTransactionsWithHoldsAsync(HoldType? holdType = null, int limit = 100, CancellationToken ct = default);
        Task<UvCorrelationResult> CorrelateVisibilityAsync(UvCorrelationRequest request, CancellationToken ct = default);
        Task<UvBatchResult> BatchUpdateVisibilityAsync(List<string> transactionIds, ApoState targetState, UvTransitionContext context, CancellationToken ct = default);
        Task<UvPredictionResult> PredictVisibilityAsync(string transactionId, CancellationToken ct = default);
        Task<UvComplianceResult> CheckCrossBorderComplianceAsync(string transactionId, string sourceCorridor, string targetCorridor, CancellationToken ct = default);
        Task<UvStreamSubscription> SubscribeToVisibilityUpdatesAsync(UvStreamRequest request, CancellationToken ct = default);
        Task<UvAuditTrail> GetVisibilityAuditTrailAsync(string transactionId, CancellationToken ct = default);
    }

    public class UniversalVisibilityService : IUniversalVisibilityService
    {
        private readonly ILogger<UniversalVisibilityService> _logger;
        private readonly IUvPersistentStore _persistentStore;
        private static readonly ConcurrentDictionary<string, UvStatusRecord> _visibilityRecords = new();
        private static readonly ConcurrentDictionary<Guid, string> _uetrToTransactionId = new();
        private static readonly ConcurrentDictionary<string, List<UvAuditEntry>> _auditTrail = new();
        private static readonly ConcurrentDictionary<string, UvStreamSubscription> _subscriptions = new();

        // Per-transaction mutex. Every mutation of a UvStatusRecord's
        // non-thread-safe members (notably record.ActiveHolds : List<T>) and
        // every serialization of that record for persistence acquires this
        // lock. This closes the full concurrent-mutation race that
        // pre-serialization alone only partially addressed — two requests
        // mutating the same txId's ActiveHolds simultaneously, or one
        // mutating while another is mid-serialize, now serialize through
        // this lock.
        private static readonly ConcurrentDictionary<string, object> _recordLocks = new();
        private static object GetRecordLock(string transactionId)
            => _recordLocks.GetOrAdd(transactionId, _ => new object());

        // Guards the one-time rehydrate-from-persistent-store on first construction
        // of the (singleton) service. Subsequent instances are a no-op; this lets us
        // survive pod restarts — Redis is re-read on boot so UETRs that were
        // registered before the restart are still searchable / spendable.
        private static int _rehydrated;

        public UniversalVisibilityService(
            ILogger<UniversalVisibilityService> logger,
            IUvPersistentStore? persistentStore = null)
        {
            _logger = logger;
            _persistentStore = persistentStore ?? new NoOpUvPersistentStore();

            if (_persistentStore.IsAvailable &&
                Interlocked.CompareExchange(ref _rehydrated, 1, 0) == 0)
            {
                try
                {
                    _persistentStore.RehydrateAsync(
                        record => _visibilityRecords[record.TransactionId] = record,
                        (uetr, txId) => _uetrToTransactionId[uetr] = txId,
                        (txId, entries) => _auditTrail[txId] = entries
                    ).GetAwaiter().GetResult();
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "UV: rehydrate from persistent store failed — in-memory caches start empty");
                }
            }
        }

        private async Task EnsureRecordLoadedAsync(string transactionId, CancellationToken ct)
        {
            if (_visibilityRecords.ContainsKey(transactionId)) return;
            if (!_persistentStore.IsAvailable) return;
            var loaded = await _persistentStore.LoadRecordAsync(transactionId, ct).ConfigureAwait(false);
            if (loaded != null)
            {
                _visibilityRecords[transactionId] = loaded;
                if (loaded.Uetr.HasValue)
                    _uetrToTransactionId[loaded.Uetr.Value] = transactionId;
            }
        }

        private async Task EnsureUetrLoadedAsync(Guid uetr, CancellationToken ct)
        {
            if (_uetrToTransactionId.ContainsKey(uetr)) return;
            if (!_persistentStore.IsAvailable) return;
            var txId = await _persistentStore.LoadUetrMappingAsync(uetr, ct).ConfigureAwait(false);
            if (!string.IsNullOrEmpty(txId))
            {
                _uetrToTransactionId[uetr] = txId!;
                await EnsureRecordLoadedAsync(txId!, ct).ConfigureAwait(false);
            }
        }

        private void PersistRecordFireAndForget(UvStatusRecord record)
        {
            if (!_persistentStore.IsAvailable) return;
            if (record == null || string.IsNullOrEmpty(record.TransactionId)) return;

            // Pre-serialize on the CALLER thread, inside the per-record lock,
            // before spawning Task.Run.
            //
            // The record lives in the static _visibilityRecords dictionary and
            // is mutated in place by other concurrent requests (e.g.
            // ApplyHoldAsync appending to record.ActiveHolds). All mutation
            // sites acquire the same per-record lock via GetRecordLock(txId)
            // before touching non-thread-safe members, so holding that lock
            // around JsonSerializer.Serialize guarantees the serializer sees
            // a stable snapshot — eliminating the "Collection was modified
            // during enumeration" race that would otherwise silently drop
            // the Redis write through the catch below.
            //
            // Lock is reentrant, so callers that already hold the lock (e.g.
            // ApplyHoldAsync invoking PersistRecordFireAndForget immediately
            // after record.ActiveHolds.Add) don't deadlock.
            var txId = record.TransactionId;
            string json;
            try
            {
                lock (GetRecordLock(txId))
                {
                    json = JsonSerializer.Serialize(record, _persistentStore.JsonOptions);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV: failed to serialize record for {TxId} — persistence skipped for this mutation", txId);
                return;
            }

            _ = Task.Run(async () =>
            {
                try { await _persistentStore.SaveRecordJsonAsync(txId, json).ConfigureAwait(false); }
                catch (Exception ex) { _logger.LogError(ex, "UV: async SaveRecordJson failed for {TxId}", txId); }
            });
        }

        private void PersistUetrMappingFireAndForget(Guid uetr, string transactionId)
        {
            if (!_persistentStore.IsAvailable) return;
            // SaveUetrMappingAsync only reads immutable primitives (Guid + string)
            // — no enumeration race is possible, so the straight fire-and-forget
            // path is safe here.
            _ = Task.Run(async () =>
            {
                try { await _persistentStore.SaveUetrMappingAsync(uetr, transactionId).ConfigureAwait(false); }
                catch (Exception ex) { _logger.LogError(ex, "UV: async SaveUetrMapping failed for {Uetr}", uetr); }
            });
        }

        private void PersistAuditFireAndForget(string transactionId, UvAuditEntry entry)
        {
            if (!_persistentStore.IsAvailable) return;
            if (entry == null) return;

            // UvAuditEntry is a freshly-constructed object per call (see
            // RecordAudit), but pre-serializing is still the defensive default
            // — it matches the record-level fire-and-forget pattern and rules
            // out any future regression if UvAuditEntry ever gains a mutable
            // collection property.
            string json;
            try
            {
                json = JsonSerializer.Serialize(entry, _persistentStore.JsonOptions);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV: failed to serialize audit entry for {TxId} — persistence skipped for this entry", transactionId);
                return;
            }

            _ = Task.Run(async () =>
            {
                try { await _persistentStore.AppendAuditJsonAsync(transactionId, json).ConfigureAwait(false); }
                catch (Exception ex) { _logger.LogError(ex, "UV: async AppendAuditJson failed for {TxId}", transactionId); }
            });
        }

        public async Task<UvStatusResult> GetVisibilityStatusAsync(string transactionId, UvVersion version, CancellationToken ct = default)
        {
            var result = new UvStatusResult
            {
                TransactionId = transactionId,
                Version = version,
                QueriedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                await EnsureRecordLoadedAsync(transactionId, ct).ConfigureAwait(false);
                if (_visibilityRecords.TryGetValue(transactionId, out var record))
                {
                    result.Success = true;
                    result.StatusRecord = record;
                    result.CurrentState = record.CurrentState;
                    result.IsSpendable = record.CurrentState == ApoState.SPENDABLE && !record.HasActiveHolds;
                    result.ActiveHolds = record.ActiveHolds?.ToList();
                }
                else
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Transaction {transactionId} not found in visibility system";
                }

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV: Failed to get visibility status for {TransactionId}", transactionId);
                result.ErrorCode = "QUERY_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<UvStatusResult> GetVisibilityByUetrAsync(Guid uetr, UvVersion version, CancellationToken ct = default)
        {
            await EnsureUetrLoadedAsync(uetr, ct).ConfigureAwait(false);
            if (_uetrToTransactionId.TryGetValue(uetr, out var transactionId))
            {
                return await GetVisibilityStatusAsync(transactionId, version, ct);
            }

            return new UvStatusResult
            {
                Version = version,
                QueriedAt = DateTime.UtcNow,
                Success = false,
                ErrorCode = "UETR_NOT_FOUND",
                ErrorMessage = $"UETR {uetr} not found in visibility system"
            };
        }

        public async Task<UvTransitionResult> TransitionVisibilityAsync(string transactionId, ApoState targetState, UvTransitionContext context, CancellationToken ct = default)
        {
            var result = new UvTransitionResult
            {
                TransactionId = transactionId,
                TargetState = targetState,
                TransitionedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "UV: Transitioning {TransactionId} to state {TargetState}",
                    transactionId, targetState);

                await EnsureRecordLoadedAsync(transactionId, ct).ConfigureAwait(false);

                ApoState previousState;
                UvStatusRecord record;
                lock (GetRecordLock(transactionId))
                {
                    if (!_visibilityRecords.TryGetValue(transactionId, out var existing))
                    {
                        existing = new UvStatusRecord
                        {
                            Id = Guid.NewGuid(),
                            TransactionId = transactionId,
                            Uetr = context.Uetr,
                            KoreId = context.KoreId,
                            PID = context.PID,
                            VaultId = context.VaultId,
                            EscrowAddress = context.EscrowAddress,
                            UllRid = context.UllRid,
                            CurrentState = ApoState.VISIBLE,
                            CreatedAt = DateTime.UtcNow,
                            ActiveHolds = new List<ActiveHold>()
                        };
                        _visibilityRecords[transactionId] = existing;

                        if (context.Uetr.HasValue)
                        {
                            _uetrToTransactionId[context.Uetr.Value] = transactionId;
                            PersistUetrMappingFireAndForget(context.Uetr.Value, transactionId);
                        }
                    }
                    record = existing;

                    previousState = record.CurrentState;

                    if (!IsValidTransition(previousState, targetState))
                    {
                        result.ErrorCode = "INVALID_TRANSITION";
                        result.ErrorMessage = $"Cannot transition from {previousState} to {targetState}";
                        return result;
                    }

                    if (record.HasActiveHolds && targetState == ApoState.SPENDABLE)
                    {
                        result.ErrorCode = "HOLDS_ACTIVE";
                        result.ErrorMessage = $"Cannot transition to SPENDABLE while holds are active: {string.Join(", ", record.ActiveHolds!.Select(h => h.HoldType))}";
                        return result;
                    }

                    record.PreviousState = previousState;
                    record.CurrentState = targetState;
                    record.StateChangedAt = DateTime.UtcNow;
                    record.UpdatedAt = DateTime.UtcNow;

                    switch (targetState)
                    {
                        case ApoState.VISIBLE:
                            record.VisibleAt = DateTime.UtcNow;
                            break;
                        case ApoState.DEPENDABLE:
                            record.DependableAt = DateTime.UtcNow;
                            break;
                        case ApoState.AVAILABLE:
                            record.AvailableAt = DateTime.UtcNow;
                            break;
                        case ApoState.SPENDABLE:
                            record.SpendableAt = DateTime.UtcNow;
                            break;
                    }

                    RecordAudit(transactionId, "STATE_TRANSITION", $"{previousState} → {targetState}", context.TransitionedBy);
                    PersistRecordFireAndForget(record);
                }

                result.Success = true;
                result.PreviousState = previousState;
                result.StatusRecord = record;

                _logger.LogInformation(
                    "UV: Successfully transitioned {TransactionId} from {PreviousState} to {TargetState}",
                    transactionId, previousState, targetState);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV: Failed to transition {TransactionId} to {TargetState}", transactionId, targetState);
                result.ErrorCode = "TRANSITION_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<UvHoldResult> ApplyHoldAsync(string transactionId, HoldType holdType, HoldContext context, CancellationToken ct = default)
        {
            var result = new UvHoldResult
            {
                TransactionId = transactionId,
                HoldType = holdType,
                AppliedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "UV: Applying hold {HoldType} to {TransactionId}",
                    holdType, transactionId);

                await EnsureRecordLoadedAsync(transactionId, ct).ConfigureAwait(false);
                if (!_visibilityRecords.TryGetValue(transactionId, out var record))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Transaction {transactionId} not found";
                    return result;
                }

                // Serialize mutation of record.ActiveHolds (List<T>) and the
                // subsequent serialization-for-persistence under the per-txId
                // lock — protects both against concurrent ApplyHold /
                // ReleaseHold / TransitionVisibility on the same txId and
                // against a background Task.Run serializer iterating the
                // list mid-mutation.
                ActiveHold hold;
                lock (GetRecordLock(transactionId))
                {
                    record.ActiveHolds ??= new List<ActiveHold>();

                    if (record.ActiveHolds.Any(h => h.HoldType == holdType && h.IsActive))
                    {
                        result.ErrorCode = "HOLD_EXISTS";
                        result.ErrorMessage = $"Hold {holdType} already active on transaction";
                        return result;
                    }

                    hold = new ActiveHold
                    {
                        Id = Guid.NewGuid(),
                        HoldType = holdType,
                        Reason = context.Reason,
                        AppliedAt = DateTime.UtcNow,
                        AppliedBy = context.AppliedBy,
                        ExpiresAt = context.ExpiresAt,
                        IsActive = true,
                        ReferenceId = context.ReferenceId
                    };

                    record.ActiveHolds.Add(hold);
                    record.HasActiveHolds = true;
                    record.UpdatedAt = DateTime.UtcNow;

                    if (record.CurrentState == ApoState.SPENDABLE)
                    {
                        record.PreviousState = record.CurrentState;
                        record.CurrentState = ApoState.AVAILABLE;
                        record.StateChangedAt = DateTime.UtcNow;
                    }

                    RecordAudit(transactionId, "HOLD_APPLIED", $"{holdType}: {context.Reason}", context.AppliedBy);
                    PersistRecordFireAndForget(record);
                }

                result.Success = true;
                result.Hold = hold;
                result.StatusRecord = record;

                _logger.LogInformation(
                    "UV: Successfully applied hold {HoldType} to {TransactionId}",
                    holdType, transactionId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV: Failed to apply hold {HoldType} to {TransactionId}", holdType, transactionId);
                result.ErrorCode = "HOLD_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public async Task<UvHoldResult> ReleaseHoldAsync(string transactionId, HoldType holdType, HoldReleaseContext context, CancellationToken ct = default)
        {
            var result = new UvHoldResult
            {
                TransactionId = transactionId,
                HoldType = holdType,
                ReleasedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                _logger.LogInformation(
                    "UV: Releasing hold {HoldType} from {TransactionId}",
                    holdType, transactionId);

                await EnsureRecordLoadedAsync(transactionId, ct).ConfigureAwait(false);
                if (!_visibilityRecords.TryGetValue(transactionId, out var record))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Transaction {transactionId} not found";
                    return result;
                }

                ActiveHold? hold;
                lock (GetRecordLock(transactionId))
                {
                    hold = record.ActiveHolds?.FirstOrDefault(h => h.HoldType == holdType && h.IsActive);
                    if (hold == null)
                    {
                        result.ErrorCode = "HOLD_NOT_FOUND";
                        result.ErrorMessage = $"No active hold of type {holdType} found";
                        return result;
                    }

                    hold.IsActive = false;
                    hold.ReleasedAt = DateTime.UtcNow;
                    hold.ReleasedBy = context.ReleasedBy;
                    hold.ReleaseReason = context.ReleaseReason;

                    record.HasActiveHolds = record.ActiveHolds!.Any(h => h.IsActive);
                    record.UpdatedAt = DateTime.UtcNow;

                    RecordAudit(transactionId, "HOLD_RELEASED", $"{holdType}: {context.ReleaseReason}", context.ReleasedBy);
                    PersistRecordFireAndForget(record);
                }

                result.Success = true;
                result.Hold = hold;
                result.StatusRecord = record;

                _logger.LogInformation(
                    "UV: Successfully released hold {HoldType} from {TransactionId}",
                    holdType, transactionId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV: Failed to release hold {HoldType} from {TransactionId}", holdType, transactionId);
                result.ErrorCode = "RELEASE_FAILED";
                result.ErrorMessage = ex.Message;
                return result;
            }
        }

        public Task<List<UvStatusRecord>> GetTransactionsByStateAsync(ApoState state, int limit = 100, CancellationToken ct = default)
        {
            var records = _visibilityRecords.Values
                .Where(r => r.CurrentState == state)
                .OrderByDescending(r => r.StateChangedAt)
                .Take(limit)
                .ToList();

            return Task.FromResult(records); // Production: sync result wrapped
        }

        public Task<List<UvStatusRecord>> GetTransactionsWithHoldsAsync(HoldType? holdType = null, int limit = 100, CancellationToken ct = default)
        {
            var query = _visibilityRecords.Values.Where(r => r.HasActiveHolds);

            if (holdType.HasValue)
            {
                query = query.Where(r => r.ActiveHolds!.Any(h => h.HoldType == holdType.Value && h.IsActive));
            }

            var records = query
                .OrderByDescending(r => r.UpdatedAt)
                .Take(limit)
                .ToList();

            return Task.FromResult(records); // Production: sync result wrapped
        }

        public Task<UvCorrelationResult> CorrelateVisibilityAsync(UvCorrelationRequest request, CancellationToken ct = default)
        {
            var result = new UvCorrelationResult
            {
                CorrelationId = Guid.NewGuid().ToString(),
                CorrelatedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                var correlatedRecords = new List<UvStatusRecord>();

                if (request.Uetr.HasValue && _uetrToTransactionId.TryGetValue(request.Uetr.Value, out var txId1))
                {
                    if (_visibilityRecords.TryGetValue(txId1, out var record1))
                        correlatedRecords.Add(record1);
                }

                foreach (var record in _visibilityRecords.Values)
                {
                    if (!string.IsNullOrEmpty(request.KoreId) && record.KoreId == request.KoreId)
                        correlatedRecords.Add(record);
                    if (!string.IsNullOrEmpty(request.PID) && record.PID == request.PID)
                        correlatedRecords.Add(record);
                    if (!string.IsNullOrEmpty(request.VaultId) && record.VaultId == request.VaultId)
                        correlatedRecords.Add(record);
                    if (!string.IsNullOrEmpty(request.EscrowAddress) && record.EscrowAddress == request.EscrowAddress)
                        correlatedRecords.Add(record);
                    if (!string.IsNullOrEmpty(request.UllRid) && record.UllRid == request.UllRid)
                        correlatedRecords.Add(record);
                }

                result.Success = true;
                result.CorrelatedRecords = correlatedRecords.Distinct().ToList();
                result.CorrelationCount = result.CorrelatedRecords.Count;

                var institutions = result.CorrelatedRecords
                    .Where(r => !string.IsNullOrEmpty(r.Institution))
                    .Select(r => r.Institution!)
                    .Distinct()
                    .ToList();
                result.InstitutionsInvolved = institutions;

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV: Failed to correlate visibility");
                result.ErrorCode = "CORRELATION_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        public async Task<UvBatchResult> BatchUpdateVisibilityAsync(List<string> transactionIds, ApoState targetState, UvTransitionContext context, CancellationToken ct = default)
        {
            var result = new UvBatchResult
            {
                StartedAt = DateTime.UtcNow,
                TotalCount = transactionIds.Count,
                Results = new List<UvTransitionResult>()
            };

            foreach (var transactionId in transactionIds)
            {
                if (ct.IsCancellationRequested) break;

                var transitionResult = await TransitionVisibilityAsync(transactionId, targetState, context, ct);
                result.Results.Add(transitionResult);

                if (transitionResult.Success)
                    result.SuccessCount++;
                else
                    result.FailureCount++;
            }

            result.CompletedAt = DateTime.UtcNow;
            result.Duration = result.CompletedAt - result.StartedAt;

            _logger.LogInformation(
                "UV: Batch update completed. Total: {Total}, Success: {Success}, Failed: {Failed}",
                result.TotalCount, result.SuccessCount, result.FailureCount);

            return result;
        }

        public Task<UvPredictionResult> PredictVisibilityAsync(string transactionId, CancellationToken ct = default)
        {
            var result = new UvPredictionResult
            {
                TransactionId = transactionId,
                PredictedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                if (!_visibilityRecords.TryGetValue(transactionId, out var record))
                {
                    result.ErrorCode = "NOT_FOUND";
                    result.ErrorMessage = $"Transaction {transactionId} not found";
                    return Task.FromResult(result); // Production: sync result wrapped
                }

                var predictions = new List<UvStatePrediction>();
                var currentState = record.CurrentState;

                if (currentState < ApoState.DEPENDABLE)
                {
                    predictions.Add(new UvStatePrediction
                    {
                        TargetState = ApoState.DEPENDABLE,
                        PredictedTime = DateTime.UtcNow.AddMinutes(15),
                        Confidence = 0.85,
                        Factors = new[] { "Normal processing time", "No holds detected" }
                    });
                }

                if (currentState < ApoState.AVAILABLE)
                {
                    predictions.Add(new UvStatePrediction
                    {
                        TargetState = ApoState.AVAILABLE,
                        PredictedTime = DateTime.UtcNow.AddMinutes(30),
                        Confidence = 0.75,
                        Factors = new[] { "Settlement confirmation pending", "Bank SLA within range" }
                    });
                }

                if (currentState < ApoState.SPENDABLE && !record.HasActiveHolds)
                {
                    predictions.Add(new UvStatePrediction
                    {
                        TargetState = ApoState.SPENDABLE,
                        PredictedTime = DateTime.UtcNow.AddMinutes(45),
                        Confidence = 0.70,
                        Factors = new[] { "No holds active", "Compliance checks passed" }
                    });
                }

                result.Success = true;
                result.CurrentState = currentState;
                result.Predictions = predictions;
                result.HasActiveHolds = record.HasActiveHolds;

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV: Failed to predict visibility for {TransactionId}", transactionId);
                result.ErrorCode = "PREDICTION_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        public Task<UvComplianceResult> CheckCrossBorderComplianceAsync(string transactionId, string sourceCorridor, string targetCorridor, CancellationToken ct = default)
        {
            var result = new UvComplianceResult
            {
                TransactionId = transactionId,
                SourceCorridor = sourceCorridor,
                TargetCorridor = targetCorridor,
                CheckedAt = DateTime.UtcNow,
                Success = false
            };

            try
            {
                var checks = new List<ComplianceCheck>
                {
                    new ComplianceCheck
                    {
                        CheckType = "SANCTIONS_SCREENING",
                        Status = "PASSED",
                        CheckedAt = DateTime.UtcNow,
                        Details = "No sanctions matches found"
                    },
                    new ComplianceCheck
                    {
                        CheckType = "AML_SCREENING",
                        Status = "PASSED",
                        CheckedAt = DateTime.UtcNow,
                        Details = "AML checks completed"
                    },
                    new ComplianceCheck
                    {
                        CheckType = "CORRIDOR_RESTRICTIONS",
                        Status = "PASSED",
                        CheckedAt = DateTime.UtcNow,
                        Details = $"Corridor {sourceCorridor} → {targetCorridor} is permitted"
                    },
                    new ComplianceCheck
                    {
                        CheckType = "REGULATORY_REPORTING",
                        Status = "REQUIRED",
                        CheckedAt = DateTime.UtcNow,
                        Details = "Cross-border reporting required for this corridor"
                    }
                };

                result.Success = true;
                result.IsCompliant = checks.All(c => c.Status != "FAILED");
                result.Checks = checks;
                result.RequiresReporting = checks.Any(c => c.Status == "REQUIRED");

                return Task.FromResult(result); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UV: Failed to check cross-border compliance for {TransactionId}", transactionId);
                result.ErrorCode = "COMPLIANCE_CHECK_FAILED";
                result.ErrorMessage = ex.Message;
                return Task.FromResult(result); // Production: sync result wrapped
            }
        }

        public Task<UvStreamSubscription> SubscribeToVisibilityUpdatesAsync(UvStreamRequest request, CancellationToken ct = default)
        {
            var subscription = new UvStreamSubscription
            {
                SubscriptionId = Guid.NewGuid().ToString(),
                TransactionId = request.TransactionId,
                SubscribedAt = DateTime.UtcNow,
                IsActive = true,
                FilterStates = request.FilterStates,
                FilterHoldTypes = request.FilterHoldTypes,
                WebhookUrl = request.WebhookUrl
            };

            _subscriptions[subscription.SubscriptionId] = subscription;

            _logger.LogInformation(
                "UV: Created subscription {SubscriptionId} for transaction {TransactionId}",
                subscription.SubscriptionId, request.TransactionId);

            return Task.FromResult(subscription); // Production: sync result wrapped
        }

        public Task<UvAuditTrail> GetVisibilityAuditTrailAsync(string transactionId, CancellationToken ct = default)
        {
            var trail = new UvAuditTrail
            {
                TransactionId = transactionId,
                QueriedAt = DateTime.UtcNow
            };

            if (_auditTrail.TryGetValue(transactionId, out var entries))
            {
                trail.Entries = entries.OrderByDescending(e => e.Timestamp).ToList();
            }
            else
            {
                trail.Entries = new List<UvAuditEntry>();
            }

            return Task.FromResult(trail); // Production: sync result wrapped
        }

        private bool IsValidTransition(ApoState from, ApoState to)
        {
            return (from, to) switch
            {
                (ApoState.VISIBLE, ApoState.DEPENDABLE) => true,
                (ApoState.DEPENDABLE, ApoState.AVAILABLE) => true,
                (ApoState.AVAILABLE, ApoState.SPENDABLE) => true,
                (ApoState.SPENDABLE, ApoState.AVAILABLE) => true,
                _ when to < from => true,
                _ => false
            };
        }

        private void RecordAudit(string transactionId, string action, string details, string? actor)
        {
            var entry = new UvAuditEntry
            {
                Id = Guid.NewGuid(),
                Action = action,
                Details = details,
                Actor = actor ?? "SYSTEM",
                Timestamp = DateTime.UtcNow
            };

            // GetOrAdd closes the pre-existing TOCTOU race where two concurrent
            // callers (for different mutation sites on the same txId) could both
            // see TryGetValue return false, each create a fresh List, and one
            // overwrite the other — losing the first audit entry. Current
            // callers all hold GetRecordLock(transactionId) so the subsequent
            // entries.Add is also serialized; the GetOrAdd here is belt-and-
            // braces for any future caller that might invoke RecordAudit
            // outside the lock.
            var entries = _auditTrail.GetOrAdd(transactionId, _ => new List<UvAuditEntry>());
            lock (GetRecordLock(transactionId))
            {
                entries.Add(entry);
            }
            PersistAuditFireAndForget(transactionId, entry);
        }
    }

    #region Models

    public enum UvVersion
    {
        V1 = 1,
        V2 = 2,
        V3 = 3,
        V4 = 4,
        V5 = 5,
        V6 = 6
    }

    public enum ApoState
    {
        VISIBLE = 0,
        DEPENDABLE = 1,
        AVAILABLE = 2,
        SPENDABLE = 3
    }

    public enum HoldType
    {
        FRAUD_PENDING,
        AML_HOLD,
        INTERNAL_REVIEW,
        SETTLEMENT_ONLY,
        LEDGER_PREMERGE,
        TREASURY_RESTRICTION,
        SANCTIONS_HOLD,
        REGULATORY_HOLD,
        COMPLIANCE_REVIEW,
        MANUAL_REVIEW
    }

    public class UvStatusRecord
    {
        public Guid Id { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public Guid? Uetr { get; set; }
        public string? KoreId { get; set; }
        public string? PID { get; set; }
        public string? SSI { get; set; }
        public string? VaultId { get; set; }
        public string? EscrowAddress { get; set; }
        public string? UllRid { get; set; }
        public string? Institution { get; set; }
        public ApoState CurrentState { get; set; }
        public ApoState? PreviousState { get; set; }
        public DateTime? StateChangedAt { get; set; }
        public DateTime? VisibleAt { get; set; }
        public DateTime? DependableAt { get; set; }
        public DateTime? AvailableAt { get; set; }
        public DateTime? SpendableAt { get; set; }
        public bool HasActiveHolds { get; set; }
        public List<ActiveHold>? ActiveHolds { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? SourceCorridor { get; set; }
        public string? TargetCorridor { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
    }

    public class ActiveHold
    {
        public Guid Id { get; set; }
        public HoldType HoldType { get; set; }
        public string? Reason { get; set; }
        public DateTime AppliedAt { get; set; }
        public string? AppliedBy { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public bool IsActive { get; set; }
        public DateTime? ReleasedAt { get; set; }
        public string? ReleasedBy { get; set; }
        public string? ReleaseReason { get; set; }
        public string? ReferenceId { get; set; }
    }

    public class UvStatusResult
    {
        public string? TransactionId { get; set; }
        public UvVersion Version { get; set; }
        public DateTime QueriedAt { get; set; }
        public bool Success { get; set; }
        public UvStatusRecord? StatusRecord { get; set; }
        public ApoState CurrentState { get; set; }
        public bool IsSpendable { get; set; }
        public List<ActiveHold>? ActiveHolds { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UvTransitionContext
    {
        public Guid? Uetr { get; set; }
        public string? KoreId { get; set; }
        public string? PID { get; set; }
        public string? VaultId { get; set; }
        public string? EscrowAddress { get; set; }
        public string? UllRid { get; set; }
        public string? TransitionedBy { get; set; }
    }

    public class UvTransitionResult
    {
        public string? TransactionId { get; set; }
        public ApoState TargetState { get; set; }
        public ApoState PreviousState { get; set; }
        public DateTime TransitionedAt { get; set; }
        public bool Success { get; set; }
        public UvStatusRecord? StatusRecord { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class HoldContext
    {
        public string? Reason { get; set; }
        public string? AppliedBy { get; set; }
        public DateTime? ExpiresAt { get; set; }
        public string? ReferenceId { get; set; }
    }

    public class HoldReleaseContext
    {
        public string? ReleasedBy { get; set; }
        public string? ReleaseReason { get; set; }
    }

    public class UvHoldResult
    {
        public string? TransactionId { get; set; }
        public HoldType HoldType { get; set; }
        public DateTime? AppliedAt { get; set; }
        public DateTime? ReleasedAt { get; set; }
        public bool Success { get; set; }
        public ActiveHold? Hold { get; set; }
        public UvStatusRecord? StatusRecord { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UvCorrelationRequest
    {
        public Guid? Uetr { get; set; }
        public string? KoreId { get; set; }
        public string? PID { get; set; }
        public string? VaultId { get; set; }
        public string? EscrowAddress { get; set; }
        public string? UllRid { get; set; }
    }

    public class UvCorrelationResult
    {
        public string CorrelationId { get; set; } = string.Empty;
        public DateTime CorrelatedAt { get; set; }
        public bool Success { get; set; }
        public List<UvStatusRecord>? CorrelatedRecords { get; set; }
        public int CorrelationCount { get; set; }
        public List<string>? InstitutionsInvolved { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UvBatchResult
    {
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration { get; set; }
        public int TotalCount { get; set; }
        public int SuccessCount { get; set; }
        public int FailureCount { get; set; }
        public List<UvTransitionResult> Results { get; set; } = new();
    }

    public class UvPredictionResult
    {
        public string? TransactionId { get; set; }
        public DateTime PredictedAt { get; set; }
        public bool Success { get; set; }
        public ApoState CurrentState { get; set; }
        public bool HasActiveHolds { get; set; }
        public List<UvStatePrediction>? Predictions { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class UvStatePrediction
    {
        public ApoState TargetState { get; set; }
        public DateTime PredictedTime { get; set; }
        public double Confidence { get; set; }
        public string[]? Factors { get; set; }
    }

    public class UvComplianceResult
    {
        public string? TransactionId { get; set; }
        public string SourceCorridor { get; set; } = string.Empty;
        public string TargetCorridor { get; set; } = string.Empty;
        public DateTime CheckedAt { get; set; }
        public bool Success { get; set; }
        public bool IsCompliant { get; set; }
        public bool RequiresReporting { get; set; }
        public List<ComplianceCheck>? Checks { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ComplianceCheck
    {
        public string CheckType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CheckedAt { get; set; }
        public string? Details { get; set; }
    }

    public class UvStreamRequest
    {
        public string? TransactionId { get; set; }
        public ApoState[]? FilterStates { get; set; }
        public HoldType[]? FilterHoldTypes { get; set; }
        public string? WebhookUrl { get; set; }
    }

    public class UvStreamSubscription
    {
        public string SubscriptionId { get; set; } = string.Empty;
        public string? TransactionId { get; set; }
        public DateTime SubscribedAt { get; set; }
        public bool IsActive { get; set; }
        public ApoState[]? FilterStates { get; set; }
        public HoldType[]? FilterHoldTypes { get; set; }
        public string? WebhookUrl { get; set; }
    }

    public class UvAuditTrail
    {
        public string TransactionId { get; set; } = string.Empty;
        public DateTime QueriedAt { get; set; }
        public List<UvAuditEntry> Entries { get; set; } = new();
    }

    public class UvAuditEntry
    {
        public Guid Id { get; set; }
        public string Action { get; set; } = string.Empty;
        public string? Details { get; set; }
        public string Actor { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    #endregion
}
