using Microsoft.Extensions.Logging;
using Polly;
using Polly.CircuitBreaker;
using Polly.Retry;
using Polly.Timeout;
using Polly.Bulkhead;
using Prometheus;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IResiliencePolicyService
    {
        AsyncRetryPolicy GetRetryPolicy(string policyName);
        AsyncCircuitBreakerPolicy GetCircuitBreakerPolicy(string policyName);
        AsyncTimeoutPolicy GetTimeoutPolicy(string policyName);
        AsyncBulkheadPolicy GetBulkheadPolicy(string policyName);
        Task<T> ExecuteWithResilienceAsync<T>(string policyName, Func<Task<T>> action);
    }

    public class ResiliencePolicyService : IResiliencePolicyService
    {
        private static readonly Counter RetryAttempts = Metrics
            .CreateCounter("korenet_resilience_retry_attempts_total",
                "Total retry attempts across all policies",
                new CounterConfiguration { LabelNames = new[] { "policy_name" } });

        private static readonly Counter CircuitBreakerTrips = Metrics
            .CreateCounter("korenet_resilience_circuit_breaker_trips_total",
                "Total circuit breaker trips",
                new CounterConfiguration { LabelNames = new[] { "policy_name" } });

        private static readonly Counter BulkheadRejections = Metrics
            .CreateCounter("korenet_resilience_bulkhead_rejections_total",
                "Total bulkhead rejections",
                new CounterConfiguration { LabelNames = new[] { "policy_name" } });

        private readonly ILogger<ResiliencePolicyService> _logger;
        private readonly AsyncRetryPolicy _defaultRetryPolicy;
        private readonly AsyncCircuitBreakerPolicy _defaultCircuitBreakerPolicy;
        private readonly AsyncTimeoutPolicy _defaultTimeoutPolicy;
        private readonly AsyncBulkheadPolicy _defaultBulkheadPolicy;

        public ResiliencePolicyService(ILogger<ResiliencePolicyService> logger)
        {
            _logger = logger;

            _defaultRetryPolicy = Policy
                .Handle<Exception>()
                .WaitAndRetryAsync(
                    retryCount: 3,
                    sleepDurationProvider: attempt => TimeSpan.FromSeconds(Math.Pow(2, attempt)),
                    onRetry: (exception, timeSpan, retryCount, context) =>
                    {
                        _logger.LogWarning("Retry {RetryCount} after {Delay}s due to {Exception}",
                            retryCount, timeSpan.TotalSeconds, exception.Message);
                        RetryAttempts.WithLabels("default").Inc();
                    });

            _defaultCircuitBreakerPolicy = Policy
                .Handle<Exception>()
                .CircuitBreakerAsync(
                    exceptionsAllowedBeforeBreaking: 5,
                    durationOfBreak: TimeSpan.FromSeconds(30),
                    onBreak: (exception, duration) =>
                    {
                        _logger.LogError("Circuit breaker opened for {Duration}s due to {Exception}",
                            duration.TotalSeconds, exception.Message);
                        CircuitBreakerTrips.WithLabels("default").Inc();
                    },
                    onReset: () => _logger.LogInformation("Circuit breaker reset"),
                    onHalfOpen: () => _logger.LogInformation("Circuit breaker half-open"));

            _defaultTimeoutPolicy = Policy.TimeoutAsync(TimeSpan.FromSeconds(30));

            _defaultBulkheadPolicy = Policy.BulkheadAsync(
                maxParallelization: 10,
                maxQueuingActions: 20,
                onBulkheadRejectedAsync: context =>
                {
                    _logger.LogWarning("Bulkhead rejected execution");
                    BulkheadRejections.WithLabels("default").Inc();
                    return Task.CompletedTask;
                });
        }

        public AsyncRetryPolicy GetRetryPolicy(string policyName) => _defaultRetryPolicy;
        public AsyncCircuitBreakerPolicy GetCircuitBreakerPolicy(string policyName) => _defaultCircuitBreakerPolicy;
        public AsyncTimeoutPolicy GetTimeoutPolicy(string policyName) => _defaultTimeoutPolicy;
        public AsyncBulkheadPolicy GetBulkheadPolicy(string policyName) => _defaultBulkheadPolicy;

        public async Task<T> ExecuteWithResilienceAsync<T>(string policyName, Func<Task<T>> action)
        {
            var policyWrap = Policy.WrapAsync(
                _defaultRetryPolicy,
                _defaultCircuitBreakerPolicy,
                _defaultTimeoutPolicy,
                _defaultBulkheadPolicy
            );

            return await policyWrap.ExecuteAsync(action);
        }
    }
}
