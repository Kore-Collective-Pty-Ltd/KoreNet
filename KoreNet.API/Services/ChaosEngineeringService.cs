using Microsoft.Extensions.Logging;
using Prometheus;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface IChaosEngineeringService
    {
        Task<bool> ShouldInjectLatencyAsync();
        Task<bool> ShouldInjectExceptionAsync();
        Task<bool> ShouldInjectCircuitBreakerTripAsync();
        Task InjectLatencyAsync(int milliseconds = 1000);
        void InjectException(string message = "Chaos injection");
        Task<T> ExecuteWithChaosAsync<T>(Func<Task<T>> action, ChaosConfig config = null);
    }

    public class ChaosConfig
    {
        public double LatencyProbability { get; set; } = 0.1;
        public double ExceptionProbability { get; set; } = 0.05;
        public int LatencyMilliseconds { get; set; } = 1000;
        public bool Enabled { get; set; } = true;
    }

    // PRODUCTION: Chaos engineering service - disabled in production
    public class ChaosEngineeringService : IChaosEngineeringService
    {
        private static readonly Counter ChaosLatencyInjections = Metrics
            .CreateCounter("korenet_chaos_latency_injections_total",
                "Total latency injections");

        private static readonly Counter ChaosExceptionInjections = Metrics
            .CreateCounter("korenet_chaos_exception_injections_total",
                "Total exception injections");

        private readonly ILogger<ChaosEngineeringService> _logger;
        private readonly ChaosConfig _defaultConfig;

        public ChaosEngineeringService(ILogger<ChaosEngineeringService> logger, IConfiguration configuration)
        {
            _logger = logger;

            _defaultConfig = new ChaosConfig
            {
                LatencyProbability = configuration.GetValue("Chaos:LatencyProbability", 0.1),
                ExceptionProbability = configuration.GetValue("Chaos:ExceptionProbability", 0.05),
                LatencyMilliseconds = configuration.GetValue("Chaos:LatencyMilliseconds", 1000),
                Enabled = configuration.GetValue("Chaos:Enabled", false)
            };
        }

        public async Task<bool> ShouldInjectLatencyAsync()
        {
            // PRODUCTION: Chaos engineering is disabled in production - always return false
            _logger.LogWarning("PRODUCTION: Chaos engineering latency injection is disabled in production");
            return false;
        }

        public async Task<bool> ShouldInjectExceptionAsync()
        {
            // PRODUCTION: Chaos engineering is disabled in production - always return false
            _logger.LogWarning("PRODUCTION: Chaos engineering exception injection is disabled in production");
            return false;
        }

        public async Task<bool> ShouldInjectCircuitBreakerTripAsync()
        {
            // PRODUCTION: Chaos engineering is disabled in production - always return false
            _logger.LogWarning("PRODUCTION: Chaos engineering circuit breaker trip is disabled in production");
            return false;
        }

        public async Task InjectLatencyAsync(int milliseconds = 1000)
        {
            ChaosLatencyInjections.Inc();
            _logger.LogWarning("Chaos: Injecting {Milliseconds}ms latency", milliseconds);
            await Task.Delay(milliseconds);
        }

        public void InjectException(string message = "Chaos injection")
        {
            ChaosExceptionInjections.Inc();
            _logger.LogWarning("Chaos: Injecting exception - {Message}", message);
            throw new InvalidOperationException($"Chaos Engineering: {message}");
        }

        public async Task<T> ExecuteWithChaosAsync<T>(Func<Task<T>> action, ChaosConfig config = null)
        {
            var chaosConfig = config ?? _defaultConfig;

            if (!chaosConfig.Enabled)
            {
                return await action();
            }

            if (await ShouldInjectLatencyAsync())
            {
                await InjectLatencyAsync(chaosConfig.LatencyMilliseconds);
            }

            if (await ShouldInjectExceptionAsync())
            {
                InjectException("Random chaos injection");
            }

            return await action();
        }
    }
}
