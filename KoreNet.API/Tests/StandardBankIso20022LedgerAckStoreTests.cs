using System;
using KoreNet.API.Services;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class StandardBankIso20022LedgerAckStoreTests
{
    [Theory]
    [InlineData("pain.002.001.10", "pain.002")]
    [InlineData("PAIN.002.001.03", "pain.002")]
    [InlineData("PAIN002", "pain.002")]
    [InlineData("pacs.002.001.10", "pacs.002")]
    [InlineData("PACS002", "pacs.002")]
    public void Family_ClassifiesKnownAcknowledgements(string messageType, string expected)
    {
        Assert.Equal(expected, StandardBankIso20022LedgerAckStore.Family(messageType));
    }

    [Theory]
    [InlineData("pacs.008.001.08")]
    [InlineData("camt.054")]
    [InlineData("")]
    public void Family_ReturnsNullForUnrecognisedMessageType(string messageType)
    {
        Assert.Null(StandardBankIso20022LedgerAckStore.Family(messageType));
    }

    [Fact]
    public void TryParseUetr_AcceptsUuid()
    {
        var uetr = "52b6e48f-7ca3-4f6d-ad47-246ba8e9e7b6";
        Assert.Equal(Guid.Parse(uetr), StandardBankIso20022LedgerAckStore.TryParseUetr(uetr));
    }

    [Fact]
    public void TryParseUetr_ReturnsNullForNonUuid()
    {
        // A non-UUID reference must not parse, so the store falls back to
        // InstructionId rather than silently dropping the acknowledgement.
        Assert.Null(StandardBankIso20022LedgerAckStore.TryParseUetr("SBSA-REF-0001"));
    }

    [Fact]
    public void NextState_RejectionOverridesEverything()
    {
        Assert.Equal("REJECTED",
            StandardBankIso20022LedgerAckStore.NextState("BANK_CONFIRMED", "pacs.002", "RJCT"));
        Assert.Equal("REJECTED",
            StandardBankIso20022LedgerAckStore.NextState("SUBMITTED", "pain.002", "RJCT"));
    }

    [Theory]
    [InlineData("ACCC")]
    [InlineData("ACSC")]
    public void NextState_Pacs002SettlementConfirms(string ackStatus)
    {
        // Standard Bank reports settlement as ACCC or ACSC; StandardBankIso20022AckState
        // treats both as complete, so the ledger state must agree.
        Assert.Equal("BANK_CONFIRMED",
            StandardBankIso20022LedgerAckStore.NextState("SUBMITTED", "pacs.002", ackStatus));
    }

    [Fact]
    public void NextState_Pain002AcceptanceDoesNotDowngradeConfirmed()
    {
        // pain.002 can arrive after pacs.002; acceptance must not walk back a confirmation.
        Assert.Equal("BANK_CONFIRMED",
            StandardBankIso20022LedgerAckStore.NextState("BANK_CONFIRMED", "pain.002", "ACCP"));
        Assert.Equal("BANK_ACCEPTED",
            StandardBankIso20022LedgerAckStore.NextState("SUBMITTED", "pain.002", "ACCP"));
    }

    [Fact]
    public void NextState_UnknownStatusLeavesStateUnchanged()
    {
        Assert.Equal("SUBMITTED",
            StandardBankIso20022LedgerAckStore.NextState("SUBMITTED", "pacs.002", "UNKNOWN"));
    }

    [Fact]
    public void ToRecord_ReturnsNullForMissingAcknowledgement()
    {
        Assert.Null(StandardBankIso20022LedgerAckStore.ToRecord(null));
    }
}
