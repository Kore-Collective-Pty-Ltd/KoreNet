using Xunit;
using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.ValueObjects;

namespace KoreNet.Payments.SA.Tests.Domain;

public class EscalationTests
{
    private static Transaction CreateTransaction()
    {
        return Transaction.Create(
            tenantId: Guid.NewGuid(),
            koreId: $"KORE-TXN-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}-{Guid.NewGuid().ToString("N")[..4].ToUpperInvariant()}",
            transactionType: TransactionType.Credit,
            amount: 50000m,
            currency: "ZAR",
            clearingRail: ClearingRail.Bankserv,
            uetr: Guid.NewGuid().ToString("D"),
            debtor: new BankAccount("1234567890", "250655", "Standard Bank", "Debtor"),
            creditor: new BankAccount("0987654321", "632005", "FNB", "Creditor"),
            remittanceInformation: "Escalation test",
            actor: "test");
    }

    [Fact]
    public void Escalate_T1_Observation()
    {
        var txn = CreateTransaction();
        txn.Escalate(1, "T1-Observation: pending for 24h", null, "escalation-service");

        Assert.Equal(1, txn.EscalationTier);
    }

    [Fact]
    public void Escalate_T2_TechnicalNudge()
    {
        var txn = CreateTransaction();
        txn.Escalate(1, "T1", null, "escalation-service");
        txn.Escalate(2, "T2-Technical Nudge: automated retry", null, "escalation-service");

        Assert.Equal(2, txn.EscalationTier);
    }

    [Fact]
    public void Escalate_T4_ComplianceNotice()
    {
        var txn = CreateTransaction();
        txn.Escalate(1, "T1", null, "svc");
        txn.Escalate(2, "T2", null, "svc");
        txn.Escalate(3, "T3", null, "svc");
        txn.Escalate(4, "T4-Compliance Notice", "compliance-team@korenet.cloud", "escalation-service");

        Assert.Equal(4, txn.EscalationTier);
    }

    [Fact]
    public void Escalate_T6_RequiresHumanGate()
    {
        var txn = CreateTransaction();
        for (int i = 1; i <= 5; i++)
            txn.Escalate(i, $"T{i}", null, "svc");

        txn.Escalate(6, "T6-Regulatory Readiness: human gate required", "bryan@korenet.cloud", "escalation-service");
        Assert.Equal(6, txn.EscalationTier);
    }

    [Fact]
    public void Escalate_RejectsInvalidTier()
    {
        var txn = CreateTransaction();

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            txn.Escalate(0, "Invalid tier", null, "svc"));

        Assert.Throws<ArgumentOutOfRangeException>(() =>
            txn.Escalate(7, "Invalid tier", null, "svc"));
    }
}
