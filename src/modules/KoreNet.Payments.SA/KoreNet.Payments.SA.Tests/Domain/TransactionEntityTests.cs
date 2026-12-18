using Xunit;
using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.ValueObjects;

namespace KoreNet.Payments.SA.Tests.Domain;

public class TransactionEntityTests
{
    private static readonly BankAccount Debtor = new(
        accountNumber: "1234567890",
        branchCode: "250655",
        bankName: "Standard Bank",
        accountHolder: "Test Debtor");

    private static readonly BankAccount Creditor = new(
        accountNumber: "0987654321",
        branchCode: "632005",
        bankName: "FNB",
        accountHolder: "Test Creditor");

    private static string GenerateKoreId() =>
        $"KORE-TXN-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}-{Guid.NewGuid().ToString("N")[..4].ToUpperInvariant()}";

    private static Transaction CreateTestTransaction(
        Guid? tenantId = null,
        decimal amount = 1000m,
        string currency = "ZAR",
        string? uetr = null)
    {
        return Transaction.Create(
            tenantId: tenantId ?? Guid.NewGuid(),
            koreId: GenerateKoreId(),
            transactionType: TransactionType.Credit,
            amount: amount,
            currency: currency,
            clearingRail: ClearingRail.Bankserv,
            uetr: uetr ?? Guid.NewGuid().ToString("D"),
            debtor: Debtor,
            creditor: Creditor,
            remittanceInformation: "Test payment",
            actor: "test-user");
    }

    [Fact]
    public void Create_ShouldSetInitialState()
    {
        var tenantId = Guid.NewGuid();
        var txn = CreateTestTransaction(tenantId: tenantId);

        Assert.Equal(tenantId, txn.TenantId);
        Assert.Equal(TransactionStatus.Initiated, txn.Status);
        Assert.Equal(VisibilityState.NotVisible, txn.VisibilityState);
        Assert.Equal(HoldState.None, txn.HoldState);
        Assert.Equal(1000m, txn.Amount);
        Assert.Equal("ZAR", txn.Currency);
        Assert.NotNull(txn.KoreId);
        Assert.StartsWith("KORE-TXN-", txn.KoreId);
        Assert.NotEqual(Guid.Empty, txn.Id);
    }

    [Fact]
    public void Create_ShouldPreserveCallerSuppliedUetr()
    {
        var uetr = Guid.NewGuid().ToString("D");
        var txn = CreateTestTransaction(uetr: uetr);

        Assert.Equal(uetr, txn.Uetr);
    }

    [Theory]
    [InlineData("")]
    [InlineData("not-a-uetr")]
    [InlineData("6ba7b810-9dad-11d1-80b4-00c04fd430c8")]
    public void Create_ShouldRejectMissingOrNonV4Uetr(string uetr)
    {
        Assert.Throws<ArgumentException>(() => CreateTestTransaction(uetr: uetr));
    }

    [Fact]
    public void Create_ShouldEnforceTenantId()
    {
        var tenantId = Guid.NewGuid();
        var txn = CreateTestTransaction(tenantId: tenantId);

        Assert.Equal(tenantId, txn.TenantId);
        Assert.NotEqual(Guid.Empty, txn.TenantId);
    }

    [Fact]
    public void Create_ShouldSetAuditTimestamps()
    {
        var before = DateTime.UtcNow;
        var txn = CreateTestTransaction();
        var after = DateTime.UtcNow;

        Assert.InRange(txn.CreatedAt, before.AddSeconds(-1), after.AddSeconds(1));
        Assert.Equal("test-user", txn.CreatedBy);
    }

    [Fact]
    public void AdvanceVisibility_ShouldFollowPipeline()
    {
        var txn = CreateTestTransaction();

        txn.AdvanceVisibility(VisibilityState.Visible, "Initial visibility", "system");
        Assert.Equal(VisibilityState.Visible, txn.VisibilityState);

        txn.AdvanceVisibility(VisibilityState.Dependable, "Compliance passed", "compliance-service");
        Assert.Equal(VisibilityState.Dependable, txn.VisibilityState);

        txn.AdvanceVisibility(VisibilityState.Available, "Settlement confirmed", "settlement-service");
        Assert.Equal(VisibilityState.Available, txn.VisibilityState);

        txn.AdvanceVisibility(VisibilityState.Spendable, "Funds released", "release-service");
        Assert.Equal(VisibilityState.Spendable, txn.VisibilityState);
    }

    [Fact]
    public void AdvanceVisibility_ShouldRejectInvalidTransitions()
    {
        var txn = CreateTestTransaction();

        Assert.Throws<InvalidOperationException>(() =>
            txn.AdvanceVisibility(VisibilityState.Dependable, "Skip visible", "system"));
    }

    [Fact]
    public void AdvanceVisibility_ShouldRejectWhenOnHold()
    {
        var txn = CreateTestTransaction();
        txn.AdvanceVisibility(VisibilityState.Visible, "Initial", "system");
        txn.AdvanceVisibility(VisibilityState.Dependable, "Dependable", "system");
        txn.ApplyHold(HoldState.AmlHold, "compliance");

        Assert.Throws<InvalidOperationException>(() =>
            txn.AdvanceVisibility(VisibilityState.Available, "Should fail", "system"));
    }

    [Fact]
    public void ApplyHold_ShouldSetHoldState()
    {
        var txn = CreateTestTransaction();
        txn.ApplyHold(HoldState.FraudPending, "guard-service");

        Assert.Equal(HoldState.FraudPending, txn.HoldState);
    }

    [Fact]
    public void ReleaseHold_ShouldClearHoldState()
    {
        var txn = CreateTestTransaction();
        txn.ApplyHold(HoldState.InternalReview, "ops");
        txn.ReleaseHold("ops-manager");

        Assert.Equal(HoldState.None, txn.HoldState);
    }

    [Fact]
    public void MarkAsSettled_ShouldUpdateStatus()
    {
        var txn = CreateTestTransaction();
        txn.AdvanceVisibility(VisibilityState.Visible, "Visible", "system");
        txn.AdvanceVisibility(VisibilityState.Dependable, "Dependable", "system");

        txn.MarkAsSettled("BANKSERV-REF-001", actor: "settlement-service");

        Assert.Equal(TransactionStatus.Settled, txn.Status);
        Assert.Equal("BANKSERV-REF-001", txn.SettlementReference);
        Assert.NotNull(txn.SettlementDate);
    }

    [Fact]
    public void Escalate_ShouldIncrementTier()
    {
        var txn = CreateTestTransaction();
        txn.Escalate(1, "T1 observation", null, "escalation-service");

        Assert.Equal(1, txn.EscalationTier);

        txn.Escalate(3, "T3 ops escalation", "acbops@korenet.cloud", "escalation-service");
        Assert.Equal(3, txn.EscalationTier);
    }

    [Fact]
    public void Cancel_ShouldSetCancelledStatus()
    {
        var txn = CreateTestTransaction();
        txn.Cancel("Cancelled by user", "user");

        Assert.Equal(TransactionStatus.Cancelled, txn.Status);
    }

    [Fact]
    public void Fail_ShouldSetFailedStatus()
    {
        var txn = CreateTestTransaction();
        txn.Fail("Bank rejected", "bankserv-adapter");

        Assert.Equal(TransactionStatus.Failed, txn.Status);
    }

    [Fact]
    public void Create_ShouldRejectZeroAmount()
    {
        Assert.Throws<ArgumentException>(() => CreateTestTransaction(amount: 0));
    }

    [Fact]
    public void Create_ShouldRejectNegativeAmount()
    {
        Assert.Throws<ArgumentException>(() => CreateTestTransaction(amount: -100));
    }

    [Fact]
    public void Create_ShouldRejectEmptyKoreId()
    {
        Assert.Throws<ArgumentException>(() =>
            Transaction.Create(
                tenantId: Guid.NewGuid(),
                koreId: "",
                transactionType: TransactionType.Credit,
                amount: 1000m,
                currency: "ZAR",
                clearingRail: ClearingRail.Bankserv,
                uetr: Guid.NewGuid().ToString("D"),
                actor: "test"));
    }
}
