using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.RetroOps.Guards;
using Common.Fabric.RetroOps.Models;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.RetroOps
{
    public class ReplayGuardTests
    {
        private readonly Mock<ILogger<ReplayGuard>> _loggerMock = new();
        private readonly ReplayGuard _guard;

        public ReplayGuardTests()
        {
            _guard = new ReplayGuard(_loggerMock.Object);
        }

        [Fact]
        public void IsHistoricalReplay_WithinSafeWindow_ReturnsFalse()
        {
            var fromDate = DateTime.UtcNow.AddDays(-3);
            
            var result = _guard.IsHistoricalReplay(fromDate, 7);

            Assert.False(result);
        }

        [Fact]
        public void IsHistoricalReplay_OutsideSafeWindow_ReturnsTrue()
        {
            var fromDate = DateTime.UtcNow.AddDays(-10);
            
            var result = _guard.IsHistoricalReplay(fromDate, 7);

            Assert.True(result);
        }

        [Fact]
        public void IsHistoricalReplay_Genesis_ReturnsTrue()
        {
            var fromDate = DateTime.MinValue;
            
            var result = _guard.IsHistoricalReplay(fromDate, 7);

            Assert.True(result);
        }

        [Fact]
        public async Task ValidateReplayRequestAsync_RecentDate_Allowed()
        {
            var config = new RetroOpsRunConfig
            {
                FromDate = DateTime.UtcNow.AddDays(-3),
                ToDate = DateTime.UtcNow,
                OperatorRole = "Operator"
            };

            var result = await _guard.ValidateReplayRequestAsync(config);

            Assert.True(result.Allowed);
        }

        [Fact]
        public async Task ValidateReplayRequestAsync_HistoricalWithoutOverride_Denied()
        {
            var config = new RetroOpsRunConfig
            {
                FromDate = DateTime.UtcNow.AddDays(-30),
                ToDate = DateTime.UtcNow,
                ReplayOverride = false,
                OperatorRole = "Operator"
            };

            var result = await _guard.ValidateReplayRequestAsync(config);

            Assert.False(result.Allowed);
            Assert.True(result.RequiresOverride);
        }

        [Fact]
        public async Task ValidateReplayRequestAsync_HistoricalWithOverrideButWrongRole_Denied()
        {
            var config = new RetroOpsRunConfig
            {
                FromDate = DateTime.UtcNow.AddDays(-30),
                ToDate = DateTime.UtcNow,
                ReplayOverride = true,
                OperatorRole = "Operator"
            };

            var result = await _guard.ValidateReplayRequestAsync(config);

            Assert.False(result.Allowed);
            Assert.Equal("OpsController", result.RequiredRole);
        }

        [Fact]
        public async Task ValidateReplayRequestAsync_HistoricalWithOverrideAndCorrectRole_Allowed()
        {
            var config = new RetroOpsRunConfig
            {
                FromDate = DateTime.UtcNow.AddDays(-30),
                ToDate = DateTime.UtcNow,
                ReplayOverride = true,
                OperatorRole = "OpsController",
                TwoPersonEnabled = true
            };

            var result = await _guard.ValidateReplayRequestAsync(config);

            Assert.True(result.Allowed);
        }

        [Fact]
        public async Task ValidateReplayRequestAsync_GenesisWithoutOverride_Denied()
        {
            var config = new RetroOpsRunConfig
            {
                FromDate = DateTime.MinValue,
                ToDate = DateTime.UtcNow,
                ReplayOverride = false,
                OperatorRole = "OpsController"
            };

            var result = await _guard.ValidateReplayRequestAsync(config);

            Assert.False(result.Allowed);
            Assert.True(result.RequiresOverride);
        }

        [Fact]
        public async Task ValidateReplayRequestAsync_GenesisWithOverrideAndCorrectRole_Allowed()
        {
            var config = new RetroOpsRunConfig
            {
                FromDate = DateTime.MinValue,
                ToDate = DateTime.UtcNow,
                ReplayOverride = true,
                OperatorRole = "OpsController"
            };

            var result = await _guard.ValidateReplayRequestAsync(config);

            Assert.True(result.Allowed);
        }
    }

    public class ReplayGuardWithTwoPersonRuleTests
    {
        private readonly Mock<ILogger<ReplayGuard>> _loggerMock = new();
        private readonly ReplayGuard _guard;

        public ReplayGuardWithTwoPersonRuleTests()
        {
            _guard = new ReplayGuard(_loggerMock.Object);
        }

        [Fact]
        public async Task ValidateReplayRequestAsync_GenesisRequiresTwoPersonRule()
        {
            var config = new RetroOpsRunConfig
            {
                FromDate = DateTime.MinValue,
                ToDate = DateTime.UtcNow,
                ReplayOverride = true,
                OperatorRole = "OpsController",
                TwoPersonEnabled = true
            };

            var result = await _guard.ValidateReplayRequestAsync(config);

            Assert.True(result.RequiresTwoPersonRule);
        }

        [Fact]
        public async Task ValidateReplayRequestAsync_GenesisWithSameOperatorAndApprover_Denied()
        {
            var config = new RetroOpsRunConfig
            {
                FromDate = DateTime.MinValue,
                ToDate = DateTime.UtcNow,
                ReplayOverride = true,
                OperatorRole = "OpsController",
                OperatorId = "user1",
                ApproverId = "user1",
                TwoPersonEnabled = true
            };

            var result = await _guard.ValidateReplayRequestAsync(config);

            Assert.False(result.Allowed);
            Assert.Contains("different", result.DenialReason, StringComparison.OrdinalIgnoreCase);
        }

        [Fact]
        public async Task ValidateReplayRequestAsync_GenesisWithDifferentOperatorAndApprover_Allowed()
        {
            var config = new RetroOpsRunConfig
            {
                FromDate = DateTime.MinValue,
                ToDate = DateTime.UtcNow,
                ReplayOverride = true,
                OperatorRole = "OpsController",
                OperatorId = "user1",
                ApproverId = "user2",
                TwoPersonEnabled = true
            };

            var result = await _guard.ValidateReplayRequestAsync(config);

            Assert.True(result.Allowed);
        }
    }
}
