using Xunit;
using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.ValueObjects;

namespace KoreNet.Payments.SA.Tests.Domain;

public class TenantIsolationTests
{
    private static Transaction CreateTransactionForTenant(Guid tenantId)
    {
        return Transaction.Create(
            tenantId: tenantId,
            koreId: $"KORE-TXN-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}-{Guid.NewGuid().ToString("N")[..4].ToUpperInvariant()}",
            transactionType: TransactionType.Credit,
            amount: 1000m,
            currency: "ZAR",
            clearingRail: ClearingRail.Bankserv,
            uetr: Guid.NewGuid().ToString("D"),
            debtor: new BankAccount("1234567890", "250655", "ABSA", "Debtor"),
            creditor: new BankAccount("0987654321", "632005", "Capitec", "Creditor"),
            remittanceInformation: "Tenant test",
            actor: "test");
    }

    [Fact]
    public void Transaction_MustHaveTenantId()
    {
        var tenantId = Guid.NewGuid();
        var txn = CreateTransactionForTenant(tenantId);

        Assert.Equal(tenantId, txn.TenantId);
        Assert.NotEqual(Guid.Empty, txn.TenantId);
    }

    [Fact]
    public void Transaction_EmptyTenantId_SetsToEmpty()
    {
        var txn = CreateTransactionForTenant(Guid.Empty);
        Assert.Equal(Guid.Empty, txn.TenantId);
    }

    [Fact]
    public void DifferentTenants_GetDifferentTransactions()
    {
        var tenant1 = Guid.NewGuid();
        var tenant2 = Guid.NewGuid();

        var txn1 = CreateTransactionForTenant(tenant1);
        var txn2 = CreateTransactionForTenant(tenant2);

        Assert.NotEqual(txn1.TenantId, txn2.TenantId);
        Assert.NotEqual(txn1.Id, txn2.Id);
        Assert.NotEqual(txn1.KoreId, txn2.KoreId);
    }

    [Fact]
    public void ComplianceEvent_MustHaveTenantId()
    {
        var tenantId = Guid.NewGuid();
        var txnId = Guid.NewGuid();

        var evt = ComplianceEvent.Record(
            tenantId: tenantId,
            transactionId: txnId,
            eventType: ComplianceEventType.AmlScreening,
            outcome: ComplianceOutcome.Passed,
            details: "AML screening passed",
            actor: "compliance-service");

        Assert.Equal(tenantId, evt.TenantId);
    }

    [Fact]
    public void VisibilityStateLog_MustHaveTenantId()
    {
        var tenantId = Guid.NewGuid();
        var txnId = Guid.NewGuid();

        var log = VisibilityStateLog.Record(
            tenantId: tenantId,
            transactionId: txnId,
            previousState: VisibilityState.NotVisible,
            newState: VisibilityState.Visible,
            reason: "Transaction received",
            actor: "system",
            correlationId: Guid.NewGuid().ToString());

        Assert.Equal(tenantId, log.TenantId);
    }
}
