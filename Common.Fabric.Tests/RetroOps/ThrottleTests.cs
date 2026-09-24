using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Models;
using Common.Fabric.RetroOps.Throttling;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.RetroOps
{
    public class ThrottleTests
    {
        private readonly Mock<ILogger<TokenBucketThrottle>> _loggerMock = new();

        [Fact]
        public async Task TryAcquireAsync_WithinLimit_ReturnsTrue()
        {
            var config = new ThrottleConfig
            {
                KoreLedgerRps = 10,
                KoreLedgerMaxConcurrency = 5
            };
            var throttle = new TokenBucketThrottle(_loggerMock.Object, config);

            var result = await throttle.TryAcquireAsync(ConnectorType.KoreLedger);

            Assert.True(result);
            await throttle.ReleaseAsync(ConnectorType.KoreLedger);
        }

        [Fact]
        public async Task ExecuteWithThrottleAsync_ExecutesOperation()
        {
            var config = new ThrottleConfig
            {
                KoreLedgerRps = 100,
                KoreLedgerMaxConcurrency = 10
            };
            var throttle = new TokenBucketThrottle(_loggerMock.Object, config);
            var executed = false;

            await throttle.ExecuteWithThrottleAsync(
                ConnectorType.KoreLedger,
                async ct =>
                {
                    executed = true;
                    await Task.Delay(10, ct);
                    return true;
                });

            Assert.True(executed);
        }

        [Fact]
        public async Task ExecuteWithThrottleAsync_ReturnsResult()
        {
            var config = new ThrottleConfig
            {
                KoreLedgerRps = 100,
                KoreLedgerMaxConcurrency = 10
            };
            var throttle = new TokenBucketThrottle(_loggerMock.Object, config);

            var result = await throttle.ExecuteWithThrottleAsync(
                ConnectorType.KoreLedger,
                async ct =>
                {
                    await Task.Delay(10, ct);
                    return 42;
                });

            Assert.Equal(42, result);
        }

        [Fact]
        public void GetStatus_ReturnsCorrectConfig()
        {
            var config = new ThrottleConfig
            {
                KoreLedgerRps = 50,
                KoreLedgerMaxConcurrency = 20,
                TreasuryMirrorRps = 10,
                TreasuryMirrorMaxConcurrency = 5,
                BankFacingIndexRps = 2,
                BankFacingIndexMaxConcurrency = 2
            };
            var throttle = new TokenBucketThrottle(_loggerMock.Object, config);

            var coreStatus = throttle.GetStatus(ConnectorType.KoreLedger);
            var treasuryStatus = throttle.GetStatus(ConnectorType.TreasuryMirror);
            var bankStatus = throttle.GetStatus(ConnectorType.BankFacingIndex);

            Assert.Equal(50, coreStatus.MaxRps);
            Assert.Equal(20, coreStatus.MaxConcurrency);
            Assert.Equal(10, treasuryStatus.MaxRps);
            Assert.Equal(5, treasuryStatus.MaxConcurrency);
            Assert.Equal(2, bankStatus.MaxRps);
            Assert.Equal(2, bankStatus.MaxConcurrency);
        }

        [Fact]
        public async Task GetStatus_TracksProcessedRequests()
        {
            var config = new ThrottleConfig
            {
                KoreLedgerRps = 100,
                KoreLedgerMaxConcurrency = 10
            };
            var throttle = new TokenBucketThrottle(_loggerMock.Object, config);

            for (int i = 0; i < 5; i++)
            {
                await throttle.ExecuteWithThrottleAsync(
                    ConnectorType.KoreLedger,
                    async ct =>
                    {
                        await Task.Delay(1, ct);
                        return true;
                    });
            }

            var status = throttle.GetStatus(ConnectorType.KoreLedger);
            Assert.Equal(5, status.TotalRequestsProcessed);
        }

        [Fact]
        public void UpdateConfig_UpdatesLimits()
        {
            var initialConfig = new ThrottleConfig
            {
                KoreLedgerRps = 50,
                KoreLedgerMaxConcurrency = 20
            };
            var throttle = new TokenBucketThrottle(_loggerMock.Object, initialConfig);

            var newConfig = new ThrottleConfig
            {
                KoreLedgerRps = 100,
                KoreLedgerMaxConcurrency = 40
            };
            throttle.UpdateConfig(newConfig);

            var status = throttle.GetStatus(ConnectorType.KoreLedger);
            Assert.Equal(100, status.MaxRps);
        }

        [Fact]
        public async Task ConcurrencyLimit_EnforcesMaxConcurrency()
        {
            var config = new ThrottleConfig
            {
                KoreLedgerRps = 1000,
                KoreLedgerMaxConcurrency = 2
            };
            var throttle = new TokenBucketThrottle(_loggerMock.Object, config);
            var concurrentCount = 0;
            var maxConcurrent = 0;
            var lockObj = new object();

            var tasks = new List<Task>();
            for (int i = 0; i < 10; i++)
            {
                tasks.Add(throttle.ExecuteWithThrottleAsync(
                    ConnectorType.KoreLedger,
                    async ct =>
                    {
                        lock (lockObj)
                        {
                            concurrentCount++;
                            if (concurrentCount > maxConcurrent)
                                maxConcurrent = concurrentCount;
                        }
                        
                        await Task.Delay(50, ct);
                        
                        lock (lockObj)
                        {
                            concurrentCount--;
                        }
                        return true;
                    }));
            }

            await Task.WhenAll(tasks);

            Assert.True(maxConcurrent <= 2, $"Max concurrent was {maxConcurrent}, expected <= 2");
        }
    }
}
