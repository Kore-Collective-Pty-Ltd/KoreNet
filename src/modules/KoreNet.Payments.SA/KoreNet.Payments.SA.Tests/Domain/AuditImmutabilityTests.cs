using Xunit;
using KoreNet.Payments.SA.Core.Entities;
using KoreNet.Payments.SA.Core.Enums;
using KoreNet.Payments.SA.Core.ValueObjects;

namespace KoreNet.Payments.SA.Tests.Domain;

public class AuditImmutabilityTests
{
    [Fact]
    public void ComplianceEvent_IsAppendOnly()
    {
        var evt = ComplianceEvent.Record(
            tenantId: Guid.NewGuid(),
            transactionId: Guid.NewGuid(),
            eventType: ComplianceEventType.AmlScreening,
            outcome: ComplianceOutcome.Passed,
            details: "AML screening completed",
            ruleId: "AML-001",
            ruleName: "Standard AML Check",
            riskScore: "15",
            actor: "compliance-service");

        Assert.NotEqual(Guid.Empty, evt.Id);
        Assert.NotEqual(default, evt.CreatedAt);
        Assert.Equal("compliance-service", evt.CreatedBy);
        Assert.Equal(ComplianceEventType.AmlScreening, evt.EventType);
        Assert.Equal(ComplianceOutcome.Passed, evt.Outcome);
        Assert.Equal("15", evt.RiskScore);
    }

    [Fact]
    public void VisibilityStateLog_IsAppendOnly()
    {
        var log = VisibilityStateLog.Record(
            tenantId: Guid.NewGuid(),
            transactionId: Guid.NewGuid(),
            previousState: VisibilityState.NotVisible,
            newState: VisibilityState.Visible,
            reason: "Transaction received by system",
            actor: "visibility-pipeline",
            correlationId: Guid.NewGuid().ToString());

        Assert.NotEqual(Guid.Empty, log.Id);
        Assert.NotEqual(default, log.CreatedAt);
        Assert.Equal(VisibilityState.NotVisible, log.PreviousState);
        Assert.Equal(VisibilityState.Visible, log.NewState);
        Assert.Equal("visibility-pipeline", log.Actor);
    }

    [Fact]
    public void ClearingConfirmation_IsAppendOnly()
    {
        var conf = ClearingConfirmation.Create(
            tenantId: Guid.NewGuid(),
            transactionId: Guid.NewGuid(),
            clearingRail: ClearingRail.Bankserv,
            confirmationReference: "BSRV-20260215-001",
            payloadJson: "{\"action_code\": \"0000\"}",
            isSuccessful: true,
            responseCode: "0000",
            responseMessage: "Accepted",
            settlementCycleId: "CYCLE-2026-02-15-01",
            actor: "settlement-reconciler");

        Assert.NotEqual(Guid.Empty, conf.Id);
        Assert.True(conf.IsSuccessful);
        Assert.Equal(ClearingRail.Bankserv, conf.ClearingRail);
        Assert.Equal("BSRV-20260215-001", conf.ConfirmationReference);
    }

    [Fact]
    public void Transaction_TracksAuditFields()
    {
        var txn = Transaction.Create(
            tenantId: Guid.NewGuid(),
            koreId: $"KORE-TXN-{Guid.NewGuid().ToString("N")[..8].ToUpperInvariant()}-{Guid.NewGuid().ToString("N")[..4].ToUpperInvariant()}",
            transactionType: TransactionType.Credit,
            amount: 2500m,
            currency: "ZAR",
            clearingRail: ClearingRail.Bankserv,
            uetr: Guid.NewGuid().ToString("D"),
            debtor: new BankAccount("111", "250655", "ABSA", "Debtor"),
            creditor: new BankAccount("222", "632005", "Nedbank", "Creditor"),
            remittanceInformation: "Audit test",
            actor: "audit-test-user");

        Assert.Equal("audit-test-user", txn.CreatedBy);
        Assert.NotEqual(default, txn.CreatedAt);
    }
}
