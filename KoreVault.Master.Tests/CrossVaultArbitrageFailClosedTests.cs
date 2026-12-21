using System.Threading.Tasks;
using Common.Fabric.Audit;
using KoreVault.Master.Models;
using KoreVault.Master.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreVault.Master.Tests;

/// <summary>
/// Verifies the cross-vault arbitrage engine never autonomously "completes" an execution
/// (fail-closed / gated) and that liquidity risk is real rather than a fabricated zero.
/// </summary>
public class CrossVaultArbitrageFailClosedTests
{
    private static CrossVaultArbitrageService BuildService()
    {
        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        audit.Setup(a => a.LogComplianceEventAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        return new CrossVaultArbitrageService(NullLogger<CrossVaultArbitrageService>.Instance, audit.Object);
    }

    [Fact]
    public async Task Execute_NeverAutonomouslyCompletes_IsRejected()
    {
        var svc = BuildService();
        // Known vault + tiny amount so the risk gate passes; execution must then be
        // rejected by the fail-closed pre-approval (gated runbook required).
        var result = await svc.ExecuteArbitrageAsync(new ArbitrageExecutionRequest
        {
            SourceVault = "KV-MASTER-EUR-500B",
            TargetVault = "KV-NY-USD",
            Amount = 1000d,
            Currency = "USD",
            ExpectedProfit = 5d
        });

        Assert.NotEqual("COMPLETED", result.Status);
        Assert.Equal("REJECTED", result.Status);
        Assert.False(string.IsNullOrEmpty(result.RejectionReason));
    }

    [Fact]
    public async Task AssessRisk_UnknownVault_IsNotWithinLimits()
    {
        var svc = BuildService();
        // Unknown vault => liquidity risk fails closed to maximum, so it must not be
        // reported as within limits (never a fabricated zero-risk pass).
        var risk = await svc.AssessRiskAsync(new ArbitrageRiskRequest
        {
            VaultId = "KV-DOES-NOT-EXIST",
            Amount = 1_000_000d,
            Currency = "USD"
        });

        Assert.False(risk.IsWithinLimits);
        Assert.NotEmpty(risk.RiskFactors);
    }
}
