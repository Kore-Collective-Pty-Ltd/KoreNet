using KoreNetMobileApp.Models;
using Xunit;

namespace KoreNetMobileApp.Tests;

public class PaymentLifecycleTests
{
    [Theory]
    [InlineData("Draft", PaymentLifecycleStatus.Draft)]
    [InlineData("Pending", PaymentLifecycleStatus.AwaitingApproval)]
    [InlineData("awaiting_approval", PaymentLifecycleStatus.AwaitingApproval)]
    [InlineData("Approved", PaymentLifecycleStatus.Approved)]
    [InlineData("Dispatched", PaymentLifecycleStatus.Dispatched)]
    [InlineData("sent", PaymentLifecycleStatus.Dispatched)]
    [InlineData("credited-internal", PaymentLifecycleStatus.CreditedInternalEvidence)]
    [InlineData("BankConfirmed", PaymentLifecycleStatus.CreditedBankConfirmed)]
    [InlineData("settled", PaymentLifecycleStatus.Settled)]
    [InlineData("completed", PaymentLifecycleStatus.Settled)]
    [InlineData("RECONCILED", PaymentLifecycleStatus.Reconciled)]
    [InlineData("final", PaymentLifecycleStatus.Final)]
    [InlineData("rejected", PaymentLifecycleStatus.Rejected)]
    [InlineData("FAILED", PaymentLifecycleStatus.Failed)]
    [InlineData("exception", PaymentLifecycleStatus.Exception)]
    public void FromWire_MapsKnownStatuses(string wire, PaymentLifecycleStatus expected)
    {
        Assert.Equal(expected, PaymentStatusCatalog.FromWire(wire));
    }

    [Theory]
    [InlineData(null)]
    [InlineData("")]
    [InlineData("   ")]
    [InlineData("quantum-entangled")]
    [InlineData("definitely-a-real-status")]
    public void FromWire_UnknownInputMapsToUnknown(string? wire)
    {
        // A status string the backend never sent must never become a
        // fabricated status in the UI.
        Assert.Equal(PaymentLifecycleStatus.Unknown, PaymentStatusCatalog.FromWire(wire));
    }

    [Fact]
    public void CreditedInternalEvidence_IsNotExternallyVerified()
    {
        // The critical semantic: internal credit is NOT bank confirmation.
        var descriptor = PaymentStatusCatalog.Describe(PaymentLifecycleStatus.CreditedInternalEvidence);
        Assert.False(descriptor.IsExternallyVerified);
        Assert.False(descriptor.IsSuccess);
    }

    [Fact]
    public void CreditedBankConfirmed_IsExternallyVerified()
    {
        var descriptor = PaymentStatusCatalog.Describe(PaymentLifecycleStatus.CreditedBankConfirmed);
        Assert.True(descriptor.IsExternallyVerified);
        Assert.True(descriptor.IsSuccess);
    }

    [Theory]
    [InlineData(PaymentLifecycleStatus.Final)]
    [InlineData(PaymentLifecycleStatus.Rejected)]
    [InlineData(PaymentLifecycleStatus.Failed)]
    [InlineData(PaymentLifecycleStatus.Cancelled)]
    public void TerminalStatuses_AreTerminal(PaymentLifecycleStatus status)
    {
        Assert.True(PaymentStatusCatalog.Describe(status).IsTerminal);
    }

    [Theory]
    [InlineData(PaymentLifecycleStatus.AwaitingApproval)]
    [InlineData(PaymentLifecycleStatus.InProcessing)]
    [InlineData(PaymentLifecycleStatus.SettlementPending)]
    public void NonTerminalStatuses_AreNotTerminal(PaymentLifecycleStatus status)
    {
        Assert.False(PaymentStatusCatalog.Describe(status).IsTerminal);
    }
}
