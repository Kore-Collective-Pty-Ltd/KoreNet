using System;
using KoreNet.API.Services;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class FnbIso20022LedgerAckStoreTests
{
    [Theory]
    [InlineData("pain.002.001.10", "pain.002")]
    [InlineData("PAIN.002.001.03", "pain.002")]
    [InlineData("PAIN002", "pain.002")]
    [InlineData("pacs.002.001.10", "pacs.002")]
    [InlineData("PACS002", "pacs.002")]
    public void Family_ClassifiesKnownAcknowledgements(string messageType, string expected)
    {
        Assert.Equal(expected, FnbIso20022LedgerAckStore.Family(messageType));
    }

    [Theory]
    [InlineData("pacs.008.001.08")]
    [InlineData("camt.054")]
    [InlineData("")]
    public void Family_ReturnsNullForUnrecognisedMessageType(string messageType)
    {
        Assert.Null(FnbIso20022LedgerAckStore.Family(messageType));
    }

    [Fact]
    public void TryParseUetr_AcceptsUuid()
    {
        var uetr = "52b6e48f-7ca3-4f6d-ad47-246ba8e9e7b6";
        Assert.Equal(Guid.Parse(uetr), FnbIso20022LedgerAckStore.TryParseUetr(uetr));
    }

    [Fact]
    public void TryParseUetr_ReturnsNullForNonUuid()
    {
        // A non-UUID reference must not parse, so the store falls back to
        // InstructionId rather than silently dropping the acknowledgement.
        Assert.Null(FnbIso20022LedgerAckStore.TryParseUetr("valid-uetr"));
    }

    [Fact]
    public void NextState_RejectionOverridesEverything()
    {
        Assert.Equal("REJECTED",
            FnbIso20022LedgerAckStore.NextState("BANK_CONFIRMED", "pacs.002", "RJCT"));
        Assert.Equal("REJECTED",
            FnbIso20022LedgerAckStore.NextState("SUBMITTED", "pain.002", "RJCT"));
    }

    [Fact]
    public void NextState_Pacs002AcceptedAndSettledConfirms()
    {
        Assert.Equal("BANK_CONFIRMED",
            FnbIso20022LedgerAckStore.NextState("SUBMITTED", "pacs.002", "ACCC"));
    }

    [Fact]
    public void NextState_Pain002AcceptanceDoesNotDowngradeConfirmed()
    {
        // pain.002 can arrive after pacs.002; acceptance must not walk back a confirmation.
        Assert.Equal("BANK_CONFIRMED",
            FnbIso20022LedgerAckStore.NextState("BANK_CONFIRMED", "pain.002", "ACCP"));
        Assert.Equal("BANK_ACCEPTED",
            FnbIso20022LedgerAckStore.NextState("SUBMITTED", "pain.002", "ACCP"));
    }

    [Fact]
    public void NextState_UnknownStatusLeavesStateUnchanged()
    {
        Assert.Equal("SUBMITTED",
            FnbIso20022LedgerAckStore.NextState("SUBMITTED", "pacs.002", "UNKNOWN"));
    }

    [Fact]
    public void ToRecord_ReturnsNullWhenNoAcknowledgementStored()
    {
        Assert.Null(FnbIso20022LedgerAckStore.ToRecord(null));
    }

    [Fact]
    public void ToRecord_ProjectsStoredAcknowledgement()
    {
        var ackAt = DateTime.UtcNow;
        var record = FnbIso20022LedgerAckStore.ToRecord(
            new Fabric.Data.Entities.PostSettlement.BankAckEntity
            {
                MessageType = "pacs.002.001.10",
                AckStatus = "ACCC",
                AckAt = ackAt,
                CreatedBy = "FNB_WEBHOOK",
                MetadataJson = "{\"Source\":\"FNB_WEBHOOK\",\"TransactionStatus\":\"ACSC\"}",
            });

        Assert.NotNull(record);
        Assert.Equal("pacs.002.001.10", record!.MessageType);
        Assert.Equal("ACCC", record.GroupStatus);
        Assert.Equal("ACSC", record.TransactionStatus);
        Assert.Equal("FNB_WEBHOOK", record.Source);
        Assert.Equal(ackAt, record.ReceivedAtUtc);
    }
}
