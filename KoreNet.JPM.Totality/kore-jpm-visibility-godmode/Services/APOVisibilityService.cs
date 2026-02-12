using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.VisibilityGodMode.Models;

namespace KoreNet.JPM.VisibilityGodMode.Services
{
    public interface IAPOVisibilityService
    {
        Task<APOStateResult> GetAPOStateAsync(string transactionId, CancellationToken ct = default);
        Task<APOPipelineResult> GetAPOPipelineAsync(string transactionId, CancellationToken ct = default);
        Task<APOTransitionResult> TransitionAPOStateAsync(string transactionId, APOState targetState, string reason, CancellationToken ct = default);
        Task<APOMetricsResult> GetAPOMetricsAsync(string accountId, CancellationToken ct = default);
        Task<APOForecastResult> ForecastAPOTransitionsAsync(string transactionId, CancellationToken ct = default);
    }

    public class APOVisibilityService : IAPOVisibilityService
    {
        private readonly ILogger<APOVisibilityService> _logger;
        private readonly IConnectionMultiplexer _redis;

        private static readonly Dictionary<APOState, APOState> StateTransitions = new()
        {
            { APOState.PENDING, APOState.VISIBLE },
            { APOState.VISIBLE, APOState.DEPENDABLE },
            { APOState.DEPENDABLE, APOState.AVAILABLE },
            { APOState.AVAILABLE, APOState.SPENDABLE }
        };

        private static readonly Dictionary<APOState, TimeSpan> DefaultDurations = new()
        {
            { APOState.PENDING, TimeSpan.FromMinutes(5) },
            { APOState.VISIBLE, TimeSpan.FromHours(1) },
            { APOState.DEPENDABLE, TimeSpan.FromHours(4) },
            { APOState.AVAILABLE, TimeSpan.FromHours(24) }
        };

        public APOVisibilityService(
            ILogger<APOVisibilityService> logger,
            IConnectionMultiplexer redis)
        {
            _logger = logger;
            _redis = redis;
        }

        public async Task<APOStateResult> GetAPOStateAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting APO state for {TransactionId}", transactionId);

            try
            {
                var db = _redis.GetDatabase();
                var stateKey = $"apo:visibility:{transactionId}";
                var stateJson = await db.StringGetAsync(stateKey);

                if (stateJson.HasValue)
                {
                    var state = JsonSerializer.Deserialize<APOStateRecord>(stateJson!);
                    return new APOStateResult
                    {
                        Success = true,
                        TransactionId = transactionId,
                        CurrentState = state?.CurrentState ?? APOState.PENDING,
                        StateRecord = state
                    };
                }

                return new APOStateResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    CurrentState = APOState.VISIBLE,
                    StateRecord = new APOStateRecord
                    {
                        TransactionId = transactionId,
                        CurrentState = APOState.VISIBLE,
                        CreatedAt = DateTime.UtcNow,
                        LastTransitionAt = DateTime.UtcNow
                    }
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

        public async Task<APOPipelineResult> GetAPOPipelineAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting APO pipeline for {TransactionId}", transactionId);

            try
            {
                var currentState = await GetAPOStateAsync(transactionId, ct);
                
                var pipeline = new APOPipeline
                {
                    TransactionId = transactionId,
                    CurrentState = currentState.CurrentState,
                    Stages = new List<APOStage>
                    {
                        new APOStage
                        {
                            State = APOState.PENDING,
                            Name = "Pending",
                            Description = "Transaction received and awaiting initial processing",
                            Status = GetStageStatus(APOState.PENDING, currentState.CurrentState),
                            Duration = DefaultDurations[APOState.PENDING],
                            CompletedAt = currentState.CurrentState > APOState.PENDING ? DateTime.UtcNow.AddHours(-5) : null
                        },
                        new APOStage
                        {
                            State = APOState.VISIBLE,
                            Name = "Visible",
                            Description = "Transaction visible in system but not yet confirmed",
                            Status = GetStageStatus(APOState.VISIBLE, currentState.CurrentState),
                            Duration = DefaultDurations[APOState.VISIBLE],
                            CompletedAt = currentState.CurrentState > APOState.VISIBLE ? DateTime.UtcNow.AddHours(-4) : null
                        },
                        new APOStage
                        {
                            State = APOState.DEPENDABLE,
                            Name = "Dependable",
                            Description = "Transaction confirmed and can be relied upon",
                            Status = GetStageStatus(APOState.DEPENDABLE, currentState.CurrentState),
                            Duration = DefaultDurations[APOState.DEPENDABLE],
                            CompletedAt = currentState.CurrentState > APOState.DEPENDABLE ? DateTime.UtcNow.AddHours(-1) : null
                        },
                        new APOStage
                        {
                            State = APOState.AVAILABLE,
                            Name = "Available",
                            Description = "Funds available for use but may have restrictions",
                            Status = GetStageStatus(APOState.AVAILABLE, currentState.CurrentState),
                            Duration = DefaultDurations[APOState.AVAILABLE],
                            CompletedAt = currentState.CurrentState > APOState.AVAILABLE ? DateTime.UtcNow : null
                        },
                        new APOStage
                        {
                            State = APOState.SPENDABLE,
                            Name = "Spendable",
                            Description = "Funds fully cleared and available for spending",
                            Status = GetStageStatus(APOState.SPENDABLE, currentState.CurrentState),
                            Duration = TimeSpan.Zero,
                            CompletedAt = currentState.CurrentState == APOState.SPENDABLE ? DateTime.UtcNow : null
                        }
                    },
                    EstimatedCompletionTime = CalculateEstimatedCompletion(currentState.CurrentState),
                    GeneratedAt = DateTime.UtcNow
                };

                return new APOPipelineResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    Pipeline = pipeline
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get APO pipeline for {TransactionId}", transactionId);
                return new APOPipelineResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<APOTransitionResult> TransitionAPOStateAsync(string transactionId, APOState targetState, string reason, CancellationToken ct = default)
        {
            _logger.LogInformation("Transitioning APO state for {TransactionId} to {TargetState}", transactionId, targetState);

            try
            {
                var currentResult = await GetAPOStateAsync(transactionId, ct);
                var currentState = currentResult.CurrentState;

                if (!IsValidTransition(currentState, targetState))
                {
                    return new APOTransitionResult
                    {
                        Success = false,
                        TransactionId = transactionId,
                        ErrorMessage = $"Invalid transition from {currentState} to {targetState}"
                    };
                }

                var stateRecord = currentResult.StateRecord ?? new APOStateRecord
                {
                    TransactionId = transactionId,
                    CreatedAt = DateTime.UtcNow
                };

                stateRecord.CurrentState = targetState;
                stateRecord.LastTransitionAt = DateTime.UtcNow;
                stateRecord.TransitionHistory ??= new List<APOTransition>();
                stateRecord.TransitionHistory.Add(new APOTransition
                {
                    FromState = currentState,
                    ToState = targetState,
                    Reason = reason,
                    TransitionedAt = DateTime.UtcNow
                });

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"apo:visibility:{transactionId}",
                    JsonSerializer.Serialize(stateRecord),
                    TimeSpan.FromDays(30));

                var channel = db.Multiplexer.GetSubscriber();
                await channel.PublishAsync("apo:transitioned", JsonSerializer.Serialize(new
                {
                    transactionId,
                    fromState = currentState.ToString(),
                    toState = targetState.ToString(),
                    reason,
                    timestamp = DateTime.UtcNow
                }));

                return new APOTransitionResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    FromState = currentState,
                    ToState = targetState,
                    TransitionedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to transition APO state for {TransactionId}", transactionId);
                return new APOTransitionResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<APOMetricsResult> GetAPOMetricsAsync(string accountId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting APO metrics for {AccountId}", accountId);

            try
            {
                var metrics = new APOMetrics
                {
                    AccountId = accountId,
                    TotalTransactions = 1000,
                    StateDistribution = new Dictionary<APOState, int>
                    {
                        { APOState.PENDING, 50 },
                        { APOState.VISIBLE, 150 },
                        { APOState.DEPENDABLE, 200 },
                        { APOState.AVAILABLE, 300 },
                        { APOState.SPENDABLE, 300 }
                    },
                    AverageTransitionTimes = new Dictionary<string, TimeSpan>
                    {
                        { "PENDING->VISIBLE", TimeSpan.FromMinutes(3) },
                        { "VISIBLE->DEPENDABLE", TimeSpan.FromMinutes(45) },
                        { "DEPENDABLE->AVAILABLE", TimeSpan.FromHours(3) },
                        { "AVAILABLE->SPENDABLE", TimeSpan.FromHours(20) }
                    },
                    TotalPendingAmount = 5000000m,
                    TotalVisibleAmount = 15000000m,
                    TotalDependableAmount = 20000000m,
                    TotalAvailableAmount = 30000000m,
                    TotalSpendableAmount = 30000000m,
                    GeneratedAt = DateTime.UtcNow
                };

                return new APOMetricsResult
                {
                    Success = true,
                    AccountId = accountId,
                    Metrics = metrics
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get APO metrics for {AccountId}", accountId);
                return new APOMetricsResult
                {
                    Success = false,
                    AccountId = accountId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<APOForecastResult> ForecastAPOTransitionsAsync(string transactionId, CancellationToken ct = default)
        {
            _logger.LogInformation("Forecasting APO transitions for {TransactionId}", transactionId);

            try
            {
                var currentState = await GetAPOStateAsync(transactionId, ct);
                var forecasts = new List<APOForecast>();
                var state = currentState.CurrentState;
                var estimatedTime = DateTime.UtcNow;

                while (StateTransitions.TryGetValue(state, out var nextState))
                {
                    if (DefaultDurations.TryGetValue(state, out var duration))
                    {
                        estimatedTime = estimatedTime.Add(duration);
                    }

                    forecasts.Add(new APOForecast
                    {
                        FromState = state,
                        ToState = nextState,
                        EstimatedTransitionTime = estimatedTime,
                        Confidence = 0.95m - (forecasts.Count * 0.05m)
                    });

                    state = nextState;
                }

                return new APOForecastResult
                {
                    Success = true,
                    TransactionId = transactionId,
                    CurrentState = currentState.CurrentState,
                    Forecasts = forecasts,
                    EstimatedSpendableTime = estimatedTime
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to forecast APO transitions for {TransactionId}", transactionId);
                return new APOForecastResult
                {
                    Success = false,
                    TransactionId = transactionId,
                    ErrorMessage = ex.Message
                };
            }
        }

        private StageStatus GetStageStatus(APOState stageState, APOState currentState)
        {
            if ((int)stageState < (int)currentState) return StageStatus.Completed;
            if (stageState == currentState) return StageStatus.InProgress;
            return StageStatus.Pending;
        }

        private bool IsValidTransition(APOState from, APOState to)
        {
            if (from == to) return true;
            if (StateTransitions.TryGetValue(from, out var expected))
            {
                return expected == to;
            }
            return (int)to > (int)from;
        }

        private DateTime CalculateEstimatedCompletion(APOState currentState)
        {
            var totalTime = TimeSpan.Zero;
            var state = currentState;

            while (StateTransitions.TryGetValue(state, out var nextState))
            {
                if (DefaultDurations.TryGetValue(state, out var duration))
                {
                    totalTime += duration;
                }
                state = nextState;
            }

            return DateTime.UtcNow + totalTime;
        }
    }
}
