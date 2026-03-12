using System;
using System.Security.Cryptography;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.FinancialTruthEnforcement.Interfaces;
using Common.Fabric.FinancialTruthEnforcement.Models;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace Common.Fabric.FinancialTruthEnforcement.Services
{
    public class DoubleCreditGuard : IDoubleCreditGuard
    {
        private readonly ILogger<DoubleCreditGuard> _logger;
        private readonly ITripleAuditService _tripleAudit;
        private readonly Common.Fabric.Security.ILickSigner _lickSigner;
        private readonly IConnectionMultiplexer _redis;

        private const string LockPrefix = "apo:lock:";
        private const string CompletedPrefix = "apo:completed:";
        private static readonly TimeSpan LockTtl = TimeSpan.FromMinutes(5);
        private const int RetentionDays = 2555;

        public DoubleCreditGuard(
            ILogger<DoubleCreditGuard> logger,
            ITripleAuditService tripleAudit,
            Common.Fabric.Security.ILickSigner lickSigner,
            IConnectionMultiplexer redis)
        {
            _logger = logger;
            _tripleAudit = tripleAudit;
            _lickSigner = lickSigner;
            _redis = redis;
        }

        public async Task<DoubleCreditCheckResult> CheckAndReserveTransitionAsync(
            string transactionId,
            APOState targetState,
            CancellationToken ct = default)
        {
            var idempotencyKey = $"{transactionId}:{targetState}";
            var db = _redis.GetDatabase();

            var completedJson = await db.StringGetAsync($"{CompletedPrefix}{idempotencyKey}");
            if (completedJson.HasValue)
            {
                var completed = JsonSerializer.Deserialize<CompletedTransition>(completedJson.ToString());

                _logger.LogWarning(
                    "DOUBLE_CREDIT_BLOCKED: Transaction {TransactionId} already transitioned to {State} at {CompletedAt} (TransitionId={TransitionId})",
                    transactionId, targetState, completed?.CompletedAt, completed?.TransitionId);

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
                        OriginalTransitionId = completed?.TransitionId ?? "UNKNOWN",
                        OriginalCompletedAt = completed?.CompletedAt,
                        BlockedAt = DateTime.UtcNow
                    },
                    sig,
                    ts,
                    ct);

                return new DoubleCreditCheckResult
                {
                    IsAllowed = false,
                    Reason = $"Transaction {transactionId} has already been transitioned to {targetState}. Original transition: {completed?.TransitionId} at {completed?.CompletedAt:O}",
                    ExistingTransitionId = completed?.TransitionId ?? "UNKNOWN"
                };
            }

            var transitionId = $"APO-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..20].ToUpperInvariant();

            var lockKey = $"{LockPrefix}{idempotencyKey}";
            var lockValue = JsonSerializer.Serialize(new TransitionLock
            {
                TransitionId = transitionId,
                TransactionId = transactionId,
                TargetState = targetState,
                ReservedAt = DateTime.UtcNow
            });

            var acquired = await db.StringSetAsync(lockKey, lockValue, LockTtl, When.NotExists);
            if (!acquired)
            {
                var existingLockJson = await db.StringGetAsync(lockKey);
                var existingLock = existingLockJson.HasValue
                    ? JsonSerializer.Deserialize<TransitionLock>(existingLockJson.ToString())
                    : null;

                _logger.LogWarning(
                    "DOUBLE_CREDIT_CONCURRENT: Transaction {TransactionId} transition to {State} already in progress (TransitionId={TransitionId})",
                    transactionId, targetState, existingLock?.TransitionId);

                return new DoubleCreditCheckResult
                {
                    IsAllowed = false,
                    Reason = $"Concurrent transition already in progress for {transactionId} to {targetState}. In-progress transition: {existingLock?.TransitionId}",
                    ExistingTransitionId = existingLock?.TransitionId ?? "UNKNOWN"
                };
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
            var db = _redis.GetDatabase();

            var completedRecord = new CompletedTransition
            {
                TransitionId = transitionId,
                TransactionId = transactionId,
                TargetState = targetState,
                CompletedAt = DateTime.UtcNow
            };

            await db.StringSetAsync(
                $"{CompletedPrefix}{idempotencyKey}",
                JsonSerializer.Serialize(completedRecord),
                TimeSpan.FromDays(RetentionDays));

            await db.KeyDeleteAsync($"{LockPrefix}{idempotencyKey}");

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
            var db = _redis.GetDatabase();

            await db.KeyDeleteAsync($"{LockPrefix}{idempotencyKey}");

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

        public async Task<bool> HasBeenCreditedAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            var db = _redis.GetDatabase();

            var spendableKey = $"{CompletedPrefix}{transactionId}:{APOState.Spendable}";
            var availableKey = $"{CompletedPrefix}{transactionId}:{APOState.Available}";

            var spendableExists = await db.KeyExistsAsync(spendableKey);
            var availableExists = await db.KeyExistsAsync(availableKey);

            return spendableExists || availableExists;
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
