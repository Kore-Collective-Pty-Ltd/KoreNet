using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Common.Fabric.RetroOps.Resilience;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.RetroOps
{
    public class CircuitBreakerTests
    {
        private readonly Mock<ILogger<PollyConnectorResilience>> _loggerMock = new();

        [Fact]
        public async Task ExecuteWithResilienceAsync_SuccessfulOperation_ReturnsSuccess()
        {
            var config = new ResilienceConfig
            {
                MaxRetries = 1,
                TimeoutMs = 5000
            };
            var resilience = new PollyConnectorResilience(_loggerMock.Object, config);

            var result = await resilience.ExecuteWithResilienceAsync(
                ConnectorType.KoreLedger,
                async ct =>
                {
                    await Task.Delay(10, ct);
                    return new ConnectorResult { Success = true };
                },
                "test_operation");

            Assert.True(result.Success);
        }

        [Fact]
        public async Task ExecuteWithResilienceAsync_FailedOperation_ReturnsFailure()
        {
            var config = new ResilienceConfig
            {
                MaxRetries = 0,
                TimeoutMs = 5000
            };
            var resilience = new PollyConnectorResilience(_loggerMock.Object, config);

            var result = await resilience.ExecuteWithResilienceAsync(
                ConnectorType.KoreLedger,
                async ct =>
                {
                    await Task.Delay(10, ct);
                    throw new Exception("Test failure");
                },
                "test_operation");

            Assert.False(result.Success);
            Assert.Contains("Test failure", result.ErrorMessage);
        }

        [Fact]
        public async Task ExecuteWithResilienceAsync_RetriesOnFailure()
        {
            var config = new ResilienceConfig
            {
                MaxRetries = 2,
                InitialBackoffMs = 10,
                MaxBackoffMs = 100,
                TimeoutMs = 5000
            };
            var resilience = new PollyConnectorResilience(_loggerMock.Object, config);
            var attempts = 0;

            var result = await resilience.ExecuteWithResilienceAsync(
                ConnectorType.KoreLedger,
                async ct =>
                {
                    attempts++;
                    await Task.Delay(10, ct);
                    if (attempts < 3)
                        throw new Exception("Retry me");
                    return new ConnectorResult { Success = true };
                },
                "test_operation");

            Assert.True(result.Success);
            Assert.Equal(3, attempts);
        }

        [Fact]
        public async Task ExecuteWithResilienceAsync_Timeout_ReturnsFailure()
        {
            var config = new ResilienceConfig
            {
                MaxRetries = 0,
                TimeoutMs = 1000
            };
            var resilience = new PollyConnectorResilience(_loggerMock.Object, config);

            var result = await resilience.ExecuteWithResilienceAsync(
                ConnectorType.KoreLedger,
                async ct =>
                {
                    await Task.Delay(5000, ct);
                    return new ConnectorResult { Success = true };
                },
                "test_operation");

            Assert.False(result.Success);
        }

        [Fact]
        public void IsCircuitBreakerOpen_InitiallyFalse()
        {
            var config = new ResilienceConfig();
            var resilience = new PollyConnectorResilience(_loggerMock.Object, config);

            var isOpen = resilience.IsCircuitBreakerOpen(ConnectorType.KoreLedger);

            Assert.False(isOpen);
        }

        [Fact]
        public void GetHealthStatus_ReturnsHealthyInitially()
        {
            var config = new ResilienceConfig();
            var resilience = new PollyConnectorResilience(_loggerMock.Object, config);

            var status = resilience.GetHealthStatus(ConnectorType.KoreLedger);

            Assert.True(status.IsHealthy);
            Assert.False(status.CircuitBreakerOpen);
        }

        [Fact]
        public async Task GetHealthStatus_TracksSuccessCount()
        {
            var config = new ResilienceConfig
            {
                MaxRetries = 0,
                TimeoutMs = 5000
            };
            var resilience = new PollyConnectorResilience(_loggerMock.Object, config);

            for (int i = 0; i < 5; i++)
            {
                await resilience.ExecuteWithResilienceAsync(
                    ConnectorType.KoreLedger,
                    async ct =>
                    {
                        await Task.Delay(10, ct);
                        return new ConnectorResult { Success = true };
                    },
                    $"test_operation_{i}");
            }

            var status = resilience.GetHealthStatus(ConnectorType.KoreLedger);
            Assert.Equal(5, status.SuccessCount);
        }

        [Fact]
        public async Task GetHealthStatus_TracksFailureCount()
        {
            var config = new ResilienceConfig
            {
                MaxRetries = 0,
                TimeoutMs = 5000,
                CircuitBreakerThreshold = 100
            };
            var resilience = new PollyConnectorResilience(_loggerMock.Object, config);

            for (int i = 0; i < 5; i++)
            {
                await resilience.ExecuteWithResilienceAsync(
                    ConnectorType.KoreLedger,
                    async ct =>
                    {
                        await Task.Delay(10, ct);
                        throw new Exception("Test failure");
                    },
                    $"test_operation_{i}");
            }

            var status = resilience.GetHealthStatus(ConnectorType.KoreLedger);
            Assert.Equal(5, status.FailureCount);
        }

        [Fact]
        public async Task ResetCircuitBreaker_ReplacesOpenPipelineAndAllowsExecution()
        {
            var config = new ResilienceConfig
            {
                MaxRetries = 0,
                TimeoutMs = 5000,
                CircuitBreakerThreshold = 2,
                CircuitBreakerSamplingDurationMs = 10000,
                CircuitBreakerDurationMs = 60000
            };
            var resilience = new PollyConnectorResilience(_loggerMock.Object, config);
            for (var index = 0; index < 2; index++)
            {
                await resilience.ExecuteWithResilienceAsync(
                    ConnectorType.KoreLedger,
                    _ => Task.FromResult(new ConnectorResult { Success = false, ErrorCode = "TRANSIENT" }),
                    $"fail_{index}");
            }
            Assert.True(resilience.IsCircuitBreakerOpen(ConnectorType.KoreLedger));

            resilience.ResetCircuitBreaker(ConnectorType.KoreLedger);
            var result = await resilience.ExecuteWithResilienceAsync(
                ConnectorType.KoreLedger,
                _ => Task.FromResult(new ConnectorResult { Success = true }),
                "after_reset");

            Assert.False(resilience.IsCircuitBreakerOpen(ConnectorType.KoreLedger));
            Assert.True(result.Success);
        }
    }

    public class RetryBudgetTests
    {
        [Fact]
        public void TryConsume_WithinBudget_ReturnsTrue()
        {
            var budget = new RetryBudget(10);

            var result = budget.TryConsume("run-1", ConnectorType.KoreLedger);

            Assert.True(result);
        }

        [Fact]
        public void TryConsume_ExceedsBudget_ReturnsFalse()
        {
            var budget = new RetryBudget(2);

            Assert.True(budget.TryConsume("run-1", ConnectorType.KoreLedger));
            Assert.True(budget.TryConsume("run-1", ConnectorType.KoreLedger));
            Assert.False(budget.TryConsume("run-1", ConnectorType.KoreLedger));
        }

        [Fact]
        public void GetRemainingBudget_ReturnsCorrectValue()
        {
            var budget = new RetryBudget(10);

            budget.TryConsume("run-1", ConnectorType.KoreLedger);
            budget.TryConsume("run-1", ConnectorType.KoreLedger);
            budget.TryConsume("run-1", ConnectorType.KoreLedger);

            Assert.Equal(7, budget.GetRemainingBudget("run-1", ConnectorType.KoreLedger));
        }

        [Fact]
        public void Reset_RestoresBudget()
        {
            var budget = new RetryBudget(10);

            for (int i = 0; i < 10; i++)
                budget.TryConsume("run-1", ConnectorType.KoreLedger);

            Assert.Equal(0, budget.GetRemainingBudget("run-1", ConnectorType.KoreLedger));

            budget.Reset("run-1");

            Assert.Equal(10, budget.GetRemainingBudget("run-1", ConnectorType.KoreLedger));
        }
    }
}
