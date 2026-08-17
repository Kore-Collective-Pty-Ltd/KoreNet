using KoreOrchestrator.Module.Services;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class NostroSettlementEligibilityPolicyTests
{
    [Fact]
    public void Evaluate_MissingNostroAccount_BlocksSettlement()
    {
        var decision = NostroSettlementEligibilityPolicy.Evaluate(false, false, 0, 0, null);

        Assert.False(decision.IsReconciled);
        Assert.Equal("NoNostroAccount", decision.Status);
    }

    [Fact]
    public void Evaluate_UnmatchedTransactions_BlocksSettlement()
    {
        var decision = NostroSettlementEligibilityPolicy.Evaluate(true, true, 1, 0, "nostro-001");

        Assert.False(decision.IsReconciled);
        Assert.Equal("Mismatched", decision.Status);
    }

    [Fact]
    public void Evaluate_ReconciliationExceptions_BlockSettlement()
    {
        var decision = NostroSettlementEligibilityPolicy.Evaluate(true, true, 0, 1, "nostro-001");

        Assert.False(decision.IsReconciled);
        Assert.Equal("Mismatched", decision.Status);
    }

    [Fact]
    public void Evaluate_CleanReconciliation_AllowsSettlementEligibility()
    {
        var decision = NostroSettlementEligibilityPolicy.Evaluate(true, true, 0, 0, "nostro-001");

        Assert.True(decision.IsReconciled);
        Assert.Equal("Reconciled", decision.Status);
        Assert.Null(decision.Reason);
    }
}