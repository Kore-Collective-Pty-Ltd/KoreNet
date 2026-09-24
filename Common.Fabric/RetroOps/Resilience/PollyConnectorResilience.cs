using System;
using System.Collections.Concurrent;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;
using Polly;
using Polly.CircuitBreaker;
using Polly.Retry;
using Polly.Timeout;

namespace Common.Fabric.RetroOps.Resilience
{
    public class PollyConnectorResilience : IConnectorResilience
    {
        private readonly ILogger<PollyConnectorResilience> _logger;
        private readonly ResilienceConfig _config;
        private readonly ConcurrentDictionary<ConnectorType, ConnectorPipelineState> _pipelineStates = new();
        private readonly ConcurrentDictionary<ConnectorType, ConnectorMetrics> _metrics = new();

        public PollyConnectorResilience(
            ILogger<PollyConnectorResilience> logger,
            ResilienceConfig? config = null)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
            _config = config ?? new ResilienceConfig();
            ValidateConfig(_config);

            InitializePipelines();
        }

        private void InitializePipelines()
        {
            foreach (ConnectorType connectorType in Enum.GetValues<ConnectorType>())
            {
                _metrics[connectorType] = new ConnectorMetrics();
                ReplacePipeline(connectorType);
            }
        }

        private void ReplacePipeline(ConnectorType connectorType)
        {
            var stateProvider = new CircuitBreakerStateProvider();
            var pipelineBuilder = new ResiliencePipelineBuilder<ConnectorResult>()
                .AddTimeout(TimeSpan.FromMilliseconds(_config.TimeoutMs));

            if (_config.MaxRetries > 0)
            {
                pipelineBuilder.AddRetry(new RetryStrategyOptions<ConnectorResult>
                {
                    MaxRetryAttempts = _config.MaxRetries,
                    Delay = TimeSpan.FromMilliseconds(_config.InitialBackoffMs),
                    MaxDelay = TimeSpan.FromMilliseconds(_config.MaxBackoffMs),
                    BackoffType = DelayBackoffType.Exponential,
                    UseJitter = true,
                    ShouldHandle = new PredicateBuilder<ConnectorResult>()
                        .Handle<Exception>()
                        .HandleResult(r => !r.Success && IsRetryable(r.ErrorCode)),
                    OnRetry = args =>
                    {
                        _logger.LogWarning(
                            "Retry {RetryCount} for {ConnectorType} after {Delay}ms. Error: {Error}",
                            args.AttemptNumber,
                            connectorType,
                            args.RetryDelay.TotalMilliseconds,
                            args.Outcome.Exception?.Message ?? args.Outcome.Result?.ErrorMessage);
                        return ValueTask.CompletedTask;
                    }
                });
            }

            var pipeline = pipelineBuilder.AddCircuitBreaker(new CircuitBreakerStrategyOptions<ConnectorResult>
                    {
                        FailureRatio = 0.5,
                        MinimumThroughput = _config.CircuitBreakerThreshold,
                        SamplingDuration = TimeSpan.FromMilliseconds(_config.CircuitBreakerSamplingDurationMs),
                        BreakDuration = TimeSpan.FromMilliseconds(_config.CircuitBreakerDurationMs),
                        ShouldHandle = new PredicateBuilder<ConnectorResult>()
                            .Handle<Exception>()
                            .HandleResult(r => !r.Success),
                        OnOpened = args =>
                        {
                            stateProvider.IsOpen = true;
                            stateProvider.OpenedAt = DateTime.UtcNow;
                            _logger.LogError(
                                "Circuit breaker OPENED for {ConnectorType}. Break duration: {Duration}ms",
                                connectorType,
                                _config.CircuitBreakerDurationMs);
                            return ValueTask.CompletedTask; // Production: value task completed
                        },
                        OnClosed = args =>
                        {
                            stateProvider.IsOpen = false;
                            stateProvider.OpenedAt = null;
                            _logger.LogInformation(
                                "Circuit breaker CLOSED for {ConnectorType}",
                                connectorType);
                            return ValueTask.CompletedTask; // Production: value task completed
                        },
                        OnHalfOpened = args =>
                        {
                            _logger.LogInformation(
                                "Circuit breaker HALF-OPEN for {ConnectorType}",
                                connectorType);
                            return ValueTask.CompletedTask; // Production: value task completed
                        }
                    })
                    .Build();

            _pipelineStates[connectorType] = new ConnectorPipelineState(pipeline, stateProvider);
        }

        private static void ValidateConfig(ResilienceConfig config)
        {
            if (config.MaxRetries < 0)
                throw new ArgumentOutOfRangeException(nameof(config.MaxRetries), "MaxRetries cannot be negative");
            if (config.TimeoutMs < 1000 || config.TimeoutMs > 86_400_000)
                throw new ArgumentOutOfRangeException(nameof(config.TimeoutMs), "TimeoutMs must be between 1000 and 86400000");
            if (config.InitialBackoffMs < 0 || config.MaxBackoffMs < config.InitialBackoffMs)
                throw new ArgumentOutOfRangeException(nameof(config.InitialBackoffMs), "Backoff values are invalid");
            if (config.CircuitBreakerThreshold < 2 || config.CircuitBreakerDurationMs <= 0 ||
                config.CircuitBreakerSamplingDurationMs <= 0)
                throw new ArgumentOutOfRangeException(nameof(config.CircuitBreakerThreshold), "Circuit breaker values are invalid");
        }

        private static bool IsRetryable(string? errorCode)
        {
            if (string.IsNullOrEmpty(errorCode)) return true;
            
            var nonRetryableCodes = new[]
            {
                "INVALID_REQUEST",
                "UNAUTHORIZED",
                "FORBIDDEN",
                "NOT_FOUND",
                "VALIDATION_ERROR",
                "DUPLICATE_REQUEST"
            };

            return !Array.Exists(nonRetryableCodes, code => 
                errorCode.Equals(code, StringComparison.OrdinalIgnoreCase));
        }

        public async Task<ConnectorResult> ExecuteWithResilienceAsync(
            ConnectorType connectorType,
            Func<CancellationToken, Task<ConnectorResult>> operation,
            string operationName,
            CancellationToken cancellationToken = default)
        {
            var pipeline = _pipelineStates[connectorType].Pipeline;
            var metrics = _metrics[connectorType];
            var stopwatch = Stopwatch.StartNew();

            try
            {
                var result = await pipeline.ExecuteAsync(async ct =>
                {
                    return await operation(ct);
                }, cancellationToken);

                stopwatch.Stop();
                result.LatencyMs = stopwatch.ElapsedMilliseconds;

                if (result.Success)
                {
                    metrics.RecordSuccess(stopwatch.ElapsedMilliseconds);
                    _logger.LogDebug(
                        "Operation {Operation} on {ConnectorType} succeeded in {Latency}ms",
                        operationName, connectorType, stopwatch.ElapsedMilliseconds);
                }
                else
                {
                    metrics.RecordFailure();
                    _logger.LogWarning(
                        "Operation {Operation} on {ConnectorType} failed: {Error}",
                        operationName, connectorType, result.ErrorMessage);
                }

                return result;
            }
            catch (BrokenCircuitException ex)
            {
                stopwatch.Stop();
                metrics.RecordFailure();
                
                _logger.LogError(
                    "Circuit breaker open for {ConnectorType}. Operation {Operation} rejected.",
                    connectorType, operationName);

                return new ConnectorResult
                {
                    Success = false,
                    ConnectorType = connectorType.ToString(),
                    ErrorCode = "CONNECTOR_DEGRADED",
                    ErrorMessage = $"Circuit breaker open for {connectorType}: {ex.Message}",
                    LatencyMs = stopwatch.ElapsedMilliseconds
                };
            }
            catch (TimeoutRejectedException ex)
            {
                stopwatch.Stop();
                metrics.RecordFailure();
                
                _logger.LogError(
                    "Timeout for {ConnectorType}. Operation {Operation} timed out after {Timeout}ms.",
                    connectorType, operationName, _config.TimeoutMs);

                return new ConnectorResult
                {
                    Success = false,
                    ConnectorType = connectorType.ToString(),
                    ErrorCode = "TIMEOUT",
                    ErrorMessage = $"Operation timed out after {_config.TimeoutMs}ms: {ex.Message}",
                    LatencyMs = stopwatch.ElapsedMilliseconds
                };
            }
            catch (OperationCanceledException) when (cancellationToken.IsCancellationRequested)
            {
                throw;
            }
            catch (Exception ex)
            {
                stopwatch.Stop();
                metrics.RecordFailure();
                _logger.LogError(ex,
                    "Operation {Operation} on {ConnectorType} failed after resilience handling",
                    operationName, connectorType);
                return new ConnectorResult
                {
                    Success = false,
                    ConnectorType = connectorType.ToString(),
                    ErrorCode = "OPERATION_FAILED",
                    ErrorMessage = ex.Message,
                    LatencyMs = stopwatch.ElapsedMilliseconds
                };
            }
        }

        public bool IsCircuitBreakerOpen(ConnectorType connectorType)
        {
            return _pipelineStates.TryGetValue(connectorType, out var state) && state.BreakerState.IsOpen;
        }

        public void ResetCircuitBreaker(ConnectorType connectorType)
        {
            ReplacePipeline(connectorType);
            _logger.LogInformation("Circuit breaker manually reset for {ConnectorType}", connectorType);
        }

        public ConnectorHealthStatus GetHealthStatus(ConnectorType connectorType)
        {
            var metrics = _metrics.GetOrAdd(connectorType, _ => new ConnectorMetrics());
            var circuitState = _pipelineStates[connectorType].BreakerState;

            TimeSpan? remainingTime = null;
            if (circuitState.IsOpen && circuitState.OpenedAt.HasValue)
            {
                var elapsed = DateTime.UtcNow - circuitState.OpenedAt.Value;
                var breakDuration = TimeSpan.FromMilliseconds(_config.CircuitBreakerDurationMs);
                if (elapsed < breakDuration)
                {
                    remainingTime = breakDuration - elapsed;
                }
            }

            return new ConnectorHealthStatus
            {
                ConnectorType = connectorType,
                IsHealthy = !circuitState.IsOpen && metrics.FailureRate < 0.5,
                CircuitBreakerOpen = circuitState.IsOpen,
                FailureCount = metrics.FailureCount,
                SuccessCount = metrics.SuccessCount,
                FailureRate = metrics.FailureRate,
                LastFailureAt = metrics.LastFailureAt,
                LastSuccessAt = metrics.LastSuccessAt,
                CircuitBreakerRemainingTime = remainingTime
            };
        }

        private class CircuitBreakerStateProvider
        {
            public bool IsOpen { get; set; }
            public DateTime? OpenedAt { get; set; }
        }

        private sealed record ConnectorPipelineState(
            ResiliencePipeline<ConnectorResult> Pipeline,
            CircuitBreakerStateProvider BreakerState);

        private class ConnectorMetrics
        {
            private int _successCount;
            private int _failureCount;
            private long _totalLatencyMs;
            
            public int SuccessCount => _successCount;
            public int FailureCount => _failureCount;
            public DateTime? LastSuccessAt { get; private set; }
            public DateTime? LastFailureAt { get; private set; }
            
            public double FailureRate
            {
                get
                {
                    var total = _successCount + _failureCount;
                    return total == 0 ? 0 : (double)_failureCount / total;
                }
            }

            public double AverageLatencyMs
            {
                get
                {
                    return _successCount == 0 ? 0 : (double)_totalLatencyMs / _successCount;
                }
            }

            public void RecordSuccess(long latencyMs)
            {
                Interlocked.Increment(ref _successCount);
                Interlocked.Add(ref _totalLatencyMs, latencyMs);
                LastSuccessAt = DateTime.UtcNow;
            }

            public void RecordFailure()
            {
                Interlocked.Increment(ref _failureCount);
                LastFailureAt = DateTime.UtcNow;
            }
        }
    }

    public class RetryBudget : IRetryBudget
    {
        private readonly ConcurrentDictionary<string, ConcurrentDictionary<ConnectorType, int>> _budgets = new();
        private readonly int _maxRetriesPerConnector;

        public RetryBudget(int maxRetriesPerConnector = 10)
        {
            _maxRetriesPerConnector = maxRetriesPerConnector;
        }

        public bool TryConsume(string runId, ConnectorType connectorType)
        {
            var runBudget = _budgets.GetOrAdd(runId, _ => new ConcurrentDictionary<ConnectorType, int>());
            var currentCount = runBudget.AddOrUpdate(connectorType, 1, (_, count) => count + 1);
            return currentCount <= _maxRetriesPerConnector;
        }

        public int GetRemainingBudget(string runId, ConnectorType connectorType)
        {
            if (_budgets.TryGetValue(runId, out var runBudget) &&
                runBudget.TryGetValue(connectorType, out var count))
            {
                return Math.Max(0, _maxRetriesPerConnector - count);
            }
            return _maxRetriesPerConnector;
        }

        public void Reset(string runId)
        {
            _budgets.TryRemove(runId, out _);
        }
    }
}
