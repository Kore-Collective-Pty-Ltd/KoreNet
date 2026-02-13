using System;
using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Common.Fabric.FinancialTruthEnforcement.Models;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.FinancialTruthEnforcement.Services
{
    public class DoubleCreditGuard : IDoubleCreditGuard
    {
        private readonly ILogger<DoubleCreditGuard> _logger;
        private readonly ITripleAuditService _tripleAudit;
        private readonly Common.Fabric.Security.ILickSigner _lickSigner;

        private static readonly ConcurrentDictionary<string, TransitionLock> _transitionLocks = new();
        private static readonly ConcurrentDictionary<string, CompletedTransition> _completedTransitions = new();

        public DoubleCreditGuard(
            ILogger<DoubleCreditGuard> logger,
            ITripleAuditService tripleAudit,
            Common.Fabric.Security.ILickSigner lickSigner)
        {
            _logger = logger;
            _tripleAudit = tripleAudit;
            _lickSigner = lickSigner;
        }

        public async Task<DoubleCreditCheckResult> CheckAndReserveTransitionAsync(
            string transactionId,
            APOState targetState,
            CancellationToken ct = default)
        {
            var idempotencyKey = $"{transactionId}:{targetState}";

            if (_completedTransitions.TryGetValue(idempotencyKey, out var completed))
            {
                _logger.LogWarning(
                    "DOUBLE_CREDIT_BLOCKED: Transaction {TransactionId} already transitioned to {State} at {CompletedAt} (TransitionId={TransitionId})",
                    transactionId, targetState, completed.CompletedAt, completed.TransitionId);

                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var body = $"DOUBLE_CREDIT_BLOCKED:{transactionId}:{targetState}";
                var sig = _lickSigner.Sign(body, ts);

                await _tripleAudit.LogToAllChannelsAsync(
                    "DOUBLE_CREDIT_BLOCKED",
                    transactionId,
                    new
                    {
                        TransactionId = transactionId,
                        TargetState = targetState.ToString(),
                        OriginalTransitionId = completed.TransitionId,
                        OriginalCompletedAt = completed.CompletedAt,
                        BlockedAt = DateTime.UtcNow
                    },
                    sig,
                    ts,
                    ct);

                return new DoubleCreditCheckResult
                {
                    IsAllowed = false,
                    Reason = $"Transaction {transactionId} has already been transitioned to {targetState}. Original transition: {completed.TransitionId} at {completed.CompletedAt:O}",
                    ExistingTransitionId = completed.TransitionId
                };
            }

            var transitionId = $"APO-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..20].ToUpperInvariant();

            var lockEntry = new TransitionLock
            {
                TransitionId = transitionId,
                TransactionId = transactionId,
                TargetState = targetState,
                ReservedAt = DateTime.UtcNow
            };

            if (!_transitionLocks.TryAdd(idempotencyKey, lockEntry))
            {
                if (_transitionLocks.TryGetValue(idempotencyKey, out var existingLock))
                {
                    _logger.LogWarning(
                        "DOUBLE_CREDIT_CONCURRENT: Transaction {TransactionId} transition to {State} already in progress (TransitionId={TransitionId})",
                        transactionId, targetState, existingLock.TransitionId);

                    return new DoubleCreditCheckResult
                    {
                        IsAllowed = false,
                        Reason = $"Concurrent transition already in progress for {transactionId} to {targetState}. In-progress transition: {existingLock.TransitionId}",
                        ExistingTransitionId = existingLock.TransitionId
                    };
                }
            }

            _logger.LogInformation(
                "DOUBLE_CREDIT_RESERVED: Transaction {TransactionId} transition to {State} reserved (TransitionId={TransitionId})",
                transactionId, targetState, transitionId);

            return new DoubleCreditCheckResult
            {
                IsAllowed = true,
                TransitionId = transitionId
            };
        }

        public async Task ConfirmTransitionAsync(
            string transactionId,
            APOState targetState,
            string transitionId,
            CancellationToken ct = default)
        {
            var idempotencyKey = $"{transactionId}:{targetState}";

            _completedTransitions[idempotencyKey] = new CompletedTransition
            {
                TransitionId = transitionId,
                TransactionId = transactionId,
                TargetState = targetState,
                CompletedAt = DateTime.UtcNow
            };

            _transitionLocks.TryRemove(idempotencyKey, out _);

            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var body = $"TRANSITION_CONFIRMED:{transactionId}:{targetState}:{transitionId}";
            var sig = _lickSigner.Sign(body, ts);

            await _tripleAudit.LogToAllChannelsAsync(
                "APO_TRANSITION_CONFIRMED",
                transactionId,
                new
                {
                    TransactionId = transactionId,
                    TargetState = targetState.ToString(),
                    TransitionId = transitionId,
                    ConfirmedAt = DateTime.UtcNow
                },
                sig,
                ts,
                ct);

            _logger.LogInformation(
                "DOUBLE_CREDIT_CONFIRMED: Transaction {TransactionId} transition to {State} confirmed (TransitionId={TransitionId})",
                transactionId, targetState, transitionId);
        }

        public async Task RollbackTransitionAsync(
            string transactionId,
            APOState targetState,
            string transitionId,
            CancellationToken ct = default)
        {
            var idempotencyKey = $"{transactionId}:{targetState}";
            _transitionLocks.TryRemove(idempotencyKey, out _);

            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var body = $"TRANSITION_ROLLBACK:{transactionId}:{targetState}:{transitionId}";
            var sig = _lickSigner.Sign(body, ts);

            await _tripleAudit.LogToAllChannelsAsync(
                "APO_TRANSITION_ROLLBACK",
                transactionId,
                new
                {
                    TransactionId = transactionId,
                    TargetState = targetState.ToString(),
                    TransitionId = transitionId,
                    RolledBackAt = DateTime.UtcNow
                },
                sig,
                ts,
                ct);

            _logger.LogInformation(
                "DOUBLE_CREDIT_ROLLBACK: Transaction {TransactionId} transition to {State} rolled back (TransitionId={TransitionId})",
                transactionId, targetState, transitionId);
        }

        public Task<bool> HasBeenCreditedAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            var spendableKey = $"{transactionId}:{APOState.Spendable}";
            var availableKey = $"{transactionId}:{APOState.Available}";

            var credited = _completedTransitions.ContainsKey(spendableKey)
                        || _completedTransitions.ContainsKey(availableKey);

            return Task.FromResult(credited);
        }

        private sealed class TransitionLock
        {
            public string TransitionId { get; set; } = string.Empty;
            public string TransactionId { get; set; } = string.Empty;
            public APOState TargetState { get; set; }
            public DateTime ReservedAt { get; set; }
        }

        private sealed class CompletedTransition
        {
            public string TransitionId { get; set; } = string.Empty;
            public string TransactionId { get; set; } = string.Empty;
            public APOState TargetState { get; set; }
            public DateTime CompletedAt { get; set; }
        }
    }

}
