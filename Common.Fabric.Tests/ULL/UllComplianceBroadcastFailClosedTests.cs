using System;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Common.Fabric.Services;
using Common.Fabric.SurvivableFinancialOS.Data;
using Common.Fabric.ULL;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace Common.Fabric.Tests.ULL;

/// <summary>
/// Integration-style test: exercises the real Fabric.Data broadcast HTTP path of
/// <see cref="ULLComplianceBroadcastService"/> against an unreachable endpoint and asserts
/// it fails closed (throws) rather than reporting a delivered broadcast that never left
/// the process.
/// </summary>
public class UllComplianceBroadcastFailClosedTests
{
    private const string EnvVar = "FABRIC_DATA_ENDPOINT";

    private static ULLComplianceBroadcastService BuildService() => new(
        NullLogger<ULLComplianceBroadcastService>.Instance,
        Mock.Of<ICISVerificationService>(),
        Mock.Of<IRegulatoryComplianceService>(),
        Mock.Of<IAuditTrail>(),
        Mock.Of<IUccFilingVerificationService>(),
        Mock.Of<ISurvivableDataAccess>());

    [Fact]
    public async Task BroadcastCompletion_FailsClosed_WhenEndpointUnreachable()
    {
        var previous = Environment.GetEnvironmentVariable(EnvVar);
        Environment.SetEnvironmentVariable(EnvVar, "http://127.0.0.1:1"); // connection refused
        try
        {
            var svc = BuildService();
            await Assert.ThrowsAsync<InvalidOperationException>(
                () => svc.BroadcastCompletionAsync("OP-1", "LEDGER_SYNC_COMPLETE"));
        }
        finally
        {
            Environment.SetEnvironmentVariable(EnvVar, previous);
        }
    }

    [Fact]
    public async Task BroadcastEscrowRelease_FailsClosed_WhenEndpointUnreachable()
    {
        var previous = Environment.GetEnvironmentVariable(EnvVar);
        Environment.SetEnvironmentVariable(EnvVar, "http://127.0.0.1:1");
        try
        {
            var svc = BuildService();
            await Assert.ThrowsAsync<InvalidOperationException>(
                () => svc.BroadcastEscrowReleaseAsync("ESC-1", "RELEASE"));
        }
        finally
        {
            Environment.SetEnvironmentVariable(EnvVar, previous);
        }
    }
}
