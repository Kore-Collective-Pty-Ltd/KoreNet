using Xunit;
using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.ValueObjects;

namespace KoreNet.Payments.SA.Tests.Domain;

public class VisibilityPipelineTests
{
    private static Transaction CreateTransaction()
    {
        return Transaction.Create(
            tenantId: Guid.NewGuid(),
            koreId: $"KORE-TXN-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}-{Guid.NewGuid().ToString("N")[..4].ToUpperInvariant()}",
            transactionType: TransactionType.Credit,
            amount: 5000m,
            currency: "ZAR",
            clearingRail: ClearingRail.Bankserv,
            uetr: Guid.NewGuid().ToString("D"),
            debtor: new BankAccount("1234567890", "250655", "Standard Bank", "Sender"),
            creditor: new BankAccount("0987654321", "632005", "FNB", "Receiver"),
            remittanceInformation: "Visibility pipeline test",
            actor: "test");
    }

    [Fact]
    public void FullPipeline_NotVisible_To_Spendable()
    {
        var txn = CreateTransaction();
        Assert.Equal(VisibilityState.NotVisible, txn.VisibilityState);

        txn.AdvanceVisibility(VisibilityState.Visible, "Transaction received", "system");
        Assert.Equal(VisibilityState.Visible, txn.VisibilityState);

        txn.AdvanceVisibility(VisibilityState.Dependable, "Compliance cleared", "compliance");
        Assert.Equal(VisibilityState.Dependable, txn.VisibilityState);

        txn.AdvanceVisibility(VisibilityState.Available, "PASA rail confirmed at node desk", "settlement");
        Assert.Equal(VisibilityState.Available, txn.VisibilityState);

        txn.AdvanceVisibility(VisibilityState.Spendable, "Funds fully cleared", "release");
        Assert.Equal(VisibilityState.Spendable, txn.VisibilityState);
    }

    [Fact]
    public void CannotSkip_Visible_State()
    {
        var txn = CreateTransaction();
        Assert.Throws<InvalidOperationException>(() =>
            txn.AdvanceVisibility(VisibilityState.Dependable, "Skip", "system"));
    }

    [Fact]
    public void CannotSkip_Dependable_State()
    {
        var txn = CreateTransaction();
        txn.AdvanceVisibility(VisibilityState.Visible, "Visible", "system");

        Assert.Throws<InvalidOperationException>(() =>
            txn.AdvanceVisibility(VisibilityState.Available, "Skip dependable", "system"));
    }

    [Fact]
    public void CannotSkip_Available_State()
    {
        var txn = CreateTransaction();
        txn.AdvanceVisibility(VisibilityState.Visible, "Visible", "system");
        txn.AdvanceVisibility(VisibilityState.Dependable, "Dependable", "system");

        Assert.Throws<InvalidOperationException>(() =>
            txn.AdvanceVisibility(VisibilityState.Spendable, "Skip available", "system"));
    }

    [Fact]
    public void CannotReverse_VisibilityState()
    {
        var txn = CreateTransaction();
        txn.AdvanceVisibility(VisibilityState.Visible, "Visible", "system");
        txn.AdvanceVisibility(VisibilityState.Dependable, "Dependable", "system");

        Assert.Throws<InvalidOperationException>(() =>
            txn.AdvanceVisibility(VisibilityState.Visible, "Reverse", "system"));
    }

    [Fact]
    public void Hold_Blocks_Advancement()
    {
        var txn = CreateTransaction();
        txn.AdvanceVisibility(VisibilityState.Visible, "Visible", "system");
        txn.AdvanceVisibility(VisibilityState.Dependable, "Dependable", "system");
        txn.ApplyHold(HoldState.AmlHold, "compliance");

        Assert.Throws<InvalidOperationException>(() =>
            txn.AdvanceVisibility(VisibilityState.Available, "Should fail", "system"));
    }

    [Fact]
    public void HoldRelease_Allows_Advancement()
    {
        var txn = CreateTransaction();
        txn.AdvanceVisibility(VisibilityState.Visible, "Visible", "system");
        txn.ApplyHold(HoldState.AmlHold, "compliance");
        txn.ReleaseHold("compliance-officer");

        txn.AdvanceVisibility(VisibilityState.Dependable, "Compliance passed", "compliance");
        Assert.Equal(VisibilityState.Dependable, txn.VisibilityState);
    }

    [Fact]
    public void Available_RequiresPASA_RailConfirmation()
    {
        var txn = CreateTransaction();
        txn.AdvanceVisibility(VisibilityState.Visible, "Visible", "system");
        txn.AdvanceVisibility(VisibilityState.Dependable, "Dependable", "compliance");
        txn.AdvanceVisibility(VisibilityState.Available, "PASA rail crossed node desk", "settlement");

        Assert.Equal(VisibilityState.Available, txn.VisibilityState);
    }
}
