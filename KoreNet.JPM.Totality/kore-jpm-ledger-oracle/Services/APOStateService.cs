using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.LedgerOracle.Models;

namespace KoreNet.JPM.LedgerOracle.Services
{
    public interface IAPOStateService
    {
        Task<APOStateResult> InitializeAPOStateAsync(string transactionId, string accountId, CancellationToken ct = default);
        Task<APOStateResult> GetAPOStateAsync(string transactionId, CancellationToken ct = default);
        Task<APOStateResult> TransitionStateAsync(string transactionId, APOState targetState, string reason, CancellationToken ct = default);
        Task<APOStateResult> AdvanceToNextStateAsync(string transactionId, CancellationToken ct = default);
        Task<List<APOStateTransition>> GetStateHistoryAsync(string transactionId, CancellationToken ct = default);
        Task<APOStateMetrics> GetAPOMetricsAsync(string accountId, CancellationToken ct = default);
        Task<bool> IsSpendableAsync(string transactionId, CancellationToken ct = default);
    }

    public class APOStateService : IAPOStateService
    {
        private readonly ILogger<APOStateService> _logger;
        private readonly IConnectionMultiplexer _redis;

        private static readonly Dictionary<APOState, APOState> StateTransitions = new()
        {
            { APOState.PENDING, APOState.VISIBLE },
            { APOState.VISIBLE, APOState.DEPENDABLE },
            { APOState.DEPENDABLE, APOState.AVAILABLE },
            { APOState.AVAILABLE, APOState.SPENDABLE }
        };

        private static readonly Dictionary<APOState, TimeSpan> DefaultStateDurations = new()
        {
            { APOState.PENDING, TimeSpan.FromMinutes(5) },
            { APOState.VISIBLE, TimeSpan.FromHours(1) },
            { APOState.DEPENDABLE, TimeSpan.FromHours(4) },
            { APOState.AVAILABLE, TimeSpan.FromHours(24) }
        };

        public APOStateService(
            ILogger<APOStateService> logger,
            IConnectionMultiplexer redis)
        {
            _logger = logger;
            _redis = redis;
        }

        public async Task<APOStateResult> InitializeAPOStateAsync(string transactionId, string accountId, CancellationToken ct = default)
        {
            _logger.LogInformation("Initializing APO state for transaction {TransactionId} on account {AccountId}",
                transactionId, accountId);

            try
            {
                var apoState = new APOStateRecord
                {
                    TransactionId = transactionId,
                    AccountId = accountId,
                    CurrentState = APOState.PENDING,
                    CreatedAt = DateTime.UtcNow,
                    LastTransitionAt = DateTime.UtcNow,
                    EstimatedSpendableAt = CalculateEstimatedSpendableTime(APOState.PENDING),
                    StateHistory = new List<APOStateTransition>
                    {
                        new APOStateTransition
                        {
                            FromState = APOState.PENDING,
                            ToState = APOState.PENDING,
                            TransitionedAt = DateTime.UtcNow,
                            Reason = "Initial state"
                        }
                    }
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"apo:state:{transactionId}",
                    JsonSerializer.Serialize(apoState),
                    TimeSpan.FromDays(30));

                await db.ListRightPushAsync($"apo:account:{accountId}:transactions", transactionId);

                var channel = db.Multiplexer.GetSubscriber();
                await channel.PublishAsync("apo:state:initialized", JsonSerializer.Serialize(new
                {
                    transactionId,
                    accountId,
                    state = APOState.PENDING.ToString(),
                    timestamp = DateTime.UtcNow
                }));

                _ = ScheduleStateAdvancementAsync(transactionId, ct);

                return new APOStateResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    CurrentState = APOState.PENDING,
                    StateRecord = apoState
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initialize APO state for {TransactionId}", transactionId);
                return new APOStateResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<APOStateResult> GetAPOStateAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting APO state for transaction {TransactionId}", transactionId);

            try
            {
                var db = _redis.GetDatabase();
                var stateJson = await db.StringGetAsync($"apo:state:{transactionId}");

                if (!stateJson.HasValue)
                {
                    return new APOStateResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        ErrorMessage = "APO state not found"
                    };
                }

                var stateRecord = JsonSerializer.Deserialize<APOStateRecord>(stateJson!);

                return new APOStateResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    CurrentState = stateRecord?.CurrentState ?? APOState.PENDING,
                    StateRecord = stateRecord
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get APO state for {TransactionId}", transactionId);
                return new APOStateResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<APOStateResult> TransitionStateAsync(string transactionId, APOState targetState, string reason, CancellationToken ct = default)
        {
            _logger.LogInformation("Transitioning APO state for {TransactionId} to {TargetState}: {Reason}",
                transactionId, targetState, reason);

            try
            {
                var db = _redis.GetDatabase();
                var stateJson = await db.StringGetAsync($"apo:state:{transactionId}");

                if (!stateJson.HasValue)
                {
                    return new APOStateResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        ErrorMessage = "APO state not found"
                    };
                }

                var stateRecord = JsonSerializer.Deserialize<APOStateRecord>(stateJson!);
                if (stateRecord == null)
                {
                    return new APOStateResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        ErrorMessage = "Failed to deserialize state record"
                    };
                }

                var previousState = stateRecord.CurrentState;

                if (!IsValidTransition(previousState, targetState))
                {
                    return new APOStateResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        CurrentState = previousState,
                        ErrorMessage = $"Invalid state transition from {previousState} to {targetState}"
                    };
                }

                stateRecord.CurrentState = targetState;
                stateRecord.LastTransitionAt = DateTime.UtcNow;
                stateRecord.EstimatedSpendableAt = CalculateEstimatedSpendableTime(targetState);
                stateRecord.StateHistory ??= new List<APOStateTransition>();
                stateRecord.StateHistory.Add(new APOStateTransition
                {
                    FromState = previousState,
                    ToState = targetState,
                    TransitionedAt = DateTime.UtcNow,
                    Reason = reason
                });

                await db.StringSetAsync(
                    $"apo:state:{transactionId}",
                    JsonSerializer.Serialize(stateRecord),
                    TimeSpan.FromDays(30));

                var channel = db.Multiplexer.GetSubscriber();
                await channel.PublishAsync("apo:state:transitioned", JsonSerializer.Serialize(new
                {
                    transactionId,
                    fromState = previousState.ToString(),
                    toState = targetState.ToString(),
                    reason,
                    timestamp = DateTime.UtcNow
                }));

                return new APOStateResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    CurrentState = targetState,
                    PreviousState = previousState,
                    StateRecord = stateRecord
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to transition APO state for {TransactionId}", transactionId);
                return new APOStateResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<APOStateResult> AdvanceToNextStateAsync(string transactionId, CancellationToken ct = default)
        {
            var currentState = await GetAPOStateAsync(transactionId, ct);
            if (!currentState.Success || currentState.StateRecord == null)
            {
                return currentState;
            }

            if (!StateTransitions.TryGetValue(currentState.CurrentState, out var nextState))
            {
                return new APOStateResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    CurrentState = currentState.CurrentState,
                    ErrorMessage = $"No next state available from {currentState.CurrentState}"
                };
            }

            return await TransitionStateAsync(transactionId, nextState, "Automatic advancement", ct);
        }

        public async Task<List<APOStateTransition>> GetStateHistoryAsync(string transactionId, CancellationToken ct = default)
        {
            var stateResult = await GetAPOStateAsync(transactionId, ct);
            return stateResult.StateRecord?.StateHistory ?? new List<APOStateTransition>();
        }

        public async Task<APOStateMetrics> GetAPOMetricsAsync(string accountId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting APO metrics for account {AccountId}", accountId);

            try
            {
                var db = _redis.GetDatabase();
                var transactionIds = await db.ListRangeAsync($"apo:account:{accountId}:transactions");

                var metrics = new APOStateMetrics
                {
                    AccountId = accountId,
                    TotalTransactions = (int)transactionIds.Length,
                    StateDistribution = new Dictionary<APOState, int>
                    {
                        { APOState.PENDING, 0 },
                        { APOState.VISIBLE, 0 },
                        { APOState.DEPENDABLE, 0 },
                        { APOState.AVAILABLE, 0 },
                        { APOState.SPENDABLE, 0 }
                    },
                    GeneratedAt = DateTime.UtcNow
                };

                foreach (var txId in transactionIds)
                {
                    var stateResult = await GetAPOStateAsync(txId!, ct);
                    if (stateResult.Success)
                    {
                        metrics.StateDistribution[stateResult.CurrentState]++;
                    }
                }

                return metrics;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get APO metrics for {AccountId}", accountId);
                return new APOStateMetrics { AccountId = accountId };
            }
        }

        public async Task<bool> IsSpendableAsync(string transactionId, CancellationToken ct = default)
        {
            var stateResult = await GetAPOStateAsync(transactionId, ct);
            return stateResult.Success && stateResult.CurrentState == APOState.SPENDABLE;
        }

        private bool IsValidTransition(APOState from, APOState to)
        {
            if (from == to) return true;

            if (StateTransitions.TryGetValue(from, out var expectedNext))
            {
                return expectedNext == to;
            }

            return (int)to > (int)from;
        }

        private DateTime CalculateEstimatedSpendableTime(APOState currentState)
        {
            var totalTime = TimeSpan.Zero;
            var state = currentState;

            while (StateTransitions.TryGetValue(state, out var nextState))
            {
                if (DefaultStateDurations.TryGetValue(state, out var duration))
                {
                    totalTime += duration;
                }
                state = nextState;
            }

            return DateTime.UtcNow + totalTime;
        }

        private async Task ScheduleStateAdvancementAsync(string transactionId, CancellationToken ct)
        {
            try
            {
                await Task.Delay(TimeSpan.FromMinutes(5), ct);
                await AdvanceToNextStateAsync(transactionId, ct);

                await Task.Delay(TimeSpan.FromHours(1), ct);
                await AdvanceToNextStateAsync(transactionId, ct);

                await Task.Delay(TimeSpan.FromHours(4), ct);
                await AdvanceToNextStateAsync(transactionId, ct);

                await Task.Delay(TimeSpan.FromHours(24), ct);
                await AdvanceToNextStateAsync(transactionId, ct);
            }
            catch (OperationCanceledException)
            {
                _logger.LogInformation("State advancement cancelled for {TransactionId}", transactionId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in scheduled state advancement for {TransactionId}", transactionId);
            }
        }
    }
}
