using System.Reflection;
using Common.Fabric.Services;
using Xunit;

namespace Common.Fabric.Tests.Settlement;

/// <summary>
/// A settlement whose escrow never released is not a completed settlement. These pin the
/// classification, which is what decides whether success may be reported.
/// </summary>
public class SwiftUniversalSettlementCriticalPhaseTests
{
    private static HashSet<string> CriticalPhases()
    {
        var field = typeof(SwiftUniversalSettlementOrchestrator).GetField(
            "CriticalPostSettlementPhases",
            BindingFlags.NonPublic | BindingFlags.Static);

        Assert.NotNull(field);
        var value = field!.GetValue(null) as HashSet<string>;
        Assert.NotNull(value);
        return value!;
    }

    [Theory]
    [InlineData("EscrowRelease")]
    [InlineData("LedgerSync")]
    public void PhasesThatDecideWhereTheMoneyIsAreCritical(string phase)
    {
        Assert.Contains(phase, CriticalPhases());
    }

    [Theory]
    [InlineData("NotificationDispatch")]
    [InlineData("ComplianceReport")]
    [InlineData("BlockchainAnchor")]
    [InlineData("AuditFinalization")]
    public void ReportingPhasesDoNotBlockSuccess(string phase)
    {
        Assert.DoesNotContain(phase, CriticalPhases());
    }

    [Fact]
    public void EscrowReleaseFailureMustNotBeReportableAsSuccess()
    {
        var source = SettlementOrchestratorSource.Read();

        // success is conditional on the critical-phase outcome, not on the rail result alone
        Assert.Contains(
            "result.Success = settlementResult.Success && criticalPostSettlementFailure is null;",
            source);
        Assert.DoesNotContain("result.Success = settlementResult.Success;", source);
    }

    [Fact]
    public void CriticalFailureIsSurfacedRatherThanSwallowed()
    {
        var source = SettlementOrchestratorSource.Read();

        Assert.Contains("CriticalPostSettlementFailure", source);
        Assert.Contains("requires reconciliation", source);
    }

    [Fact]
    public void PostSettlementResultsAreInspectedNotJustRecorded()
    {
        var source = SettlementOrchestratorSource.Read();
        var recorded = source.IndexOf("result.PostSettlementPhases =", StringComparison.Ordinal);
        var inspected = source.IndexOf("failedCriticalPhases", StringComparison.Ordinal);

        Assert.True(recorded >= 0, "post-settlement phases are no longer recorded");
        Assert.True(inspected > recorded, "post-settlement results are recorded but never inspected");
    }
}

internal static class SettlementOrchestratorSource
{
    private const string Relative =
        "Common.Fabric/Services/SwiftUniversalSettlementOrchestrator.cs";

    internal static string Read()
    {
        var dir = new DirectoryInfo(AppContext.BaseDirectory);
        while (dir is not null && !File.Exists(Path.Combine(dir.FullName, Relative)))
        {
            dir = dir.Parent;
        }

        Assert.NotNull(dir);
        return File.ReadAllText(Path.Combine(dir!.FullName, Relative));
    }
}
