using System;
using System.Linq;
using Fabric.Data.Data;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.EntityFrameworkCore.Storage;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Regression cover for G-P0-005: the Standard Bank acknowledgement store was a
/// ConcurrentDictionary, so settlement.payment and settlement.bank_ack were never
/// written and an acknowledgement was lost on pod restart. These tests exercise the
/// ledger store against a real DbContext rather than its static helpers.
/// </summary>
public sealed class StandardBankIso20022LedgerAckPersistenceTests
{
    private const string KnownUetr = "8b2f1e1c-0f6b-4b4a-9f2a-2f2f5c7d1a01";

    [Fact]
    public void UpsertAck_PersistsAckAgainstAnExistingPaymentRow()
    {
        using var db = new LedgerHarness();
        var store = db.CreateStore();

        store.RegisterInitiation(KnownUetr, "RB-SBSA-TEST-001", "SBSA-PMT-1");
        store.UpsertAck(Ack(KnownUetr, "pacs.002.001.10", "ACSC"));

        using var scope = db.Read();
        var payment = scope.Payments.Single();
        var ack = scope.BankAcks.Single();

        Assert.Equal(payment.Id, ack.PaymentId);
        Assert.Equal("Standard Bank", ack.BankName);
        Assert.Equal("ACSC", ack.AckStatus);
        Assert.Equal("pacs.002.001.10", ack.MessageType);
        Assert.Equal("BANK_CONFIRMED", payment.CurrentState);
        Assert.Equal(Guid.Parse(KnownUetr), payment.UETR);
    }

    [Fact]
    public void Ack_SurvivesProcessRestart_AndIsReadableByAFreshStore()
    {
        using var db = new LedgerHarness();

        db.CreateStore().UpsertAck(Ack(KnownUetr, "pain.002.001.10", "ACCP"));

        // A new store over the same database is what a restarted pod sees. The
        // previous in-memory store returned nothing at all here.
        var afterRestart = db.CreateStore();
        Assert.True(afterRestart.TryGet(KnownUetr, out var state));
        Assert.NotNull(state);
        Assert.NotNull(state!.Pain002);
        Assert.Equal("ACCP", state.Pain002!.GroupStatus);
        Assert.Equal(KnownUetr, state.Uetr);
    }

    [Fact]
    public void UpsertAck_ForUnknownUetr_RecordsUnmatchedPaymentRatherThanDropping()
    {
        using var db = new LedgerHarness();
        var unknown = "3f6c9a21-5d44-4c8e-8b77-9a0f1c2d3e40";

        // No RegisterInitiation: bank_ack.payment_id is an FK, so the ack can only
        // be kept if a payment row is created for it.
        db.CreateStore().UpsertAck(Ack(unknown, "pacs.002.001.10", groupStatus: null));

        using var scope = db.Read();
        var payment = scope.Payments.Single();
        var ack = scope.BankAcks.Single();

        Assert.Equal("ACK_RECEIVED_UNMATCHED", payment.CurrentState);
        Assert.Equal(payment.Id, ack.PaymentId);
        Assert.Equal("UNKNOWN", ack.AckStatus);
        // No amount is known, so ISO 4217 "no currency" rather than a guessed one.
        Assert.Equal("XXX", payment.Currency);
        Assert.Equal(0m, payment.Amount);
        Assert.NotEqual(Guid.Empty, payment.KoreId);
    }

    [Fact]
    public void UpsertAck_WithNonUuidUetr_RetainsTheReferenceViaInstructionId()
    {
        using var db = new LedgerHarness();
        const string reference = "SBSA-REF-0001";

        db.CreateStore().UpsertAck(Ack(reference, "pacs.002.001.10", "ACSC"));

        using var scope = db.Read();
        var payment = scope.Payments.Single();

        // PaymentEntity.UETR is Guid?, so a non-UUID reference cannot live there.
        Assert.Null(payment.UETR);
        Assert.Equal(reference, payment.InstructionId);
        Assert.Single(scope.BankAcks.Where(a => a.PaymentId == payment.Id));

        Assert.True(db.CreateStore().TryGet(reference, out var state));
        Assert.Equal(reference, state!.Uetr);
    }

    [Fact]
    public void UpsertAck_IsIdempotentPerMessageFamily()
    {
        using var db = new LedgerHarness();
        var store = db.CreateStore();

        store.UpsertAck(Ack(KnownUetr, "pacs.002.001.10", "ACCP"));
        store.UpsertAck(Ack(KnownUetr, "pacs.002.001.10", "ACSC"));
        store.UpsertAck(Ack(KnownUetr, "pain.002.001.10", "ACCP"));

        using var scope = db.Read();
        Assert.Single(scope.Payments);
        Assert.Equal(2, scope.BankAcks.Count());
        Assert.Equal("ACSC", scope.BankAcks.Single(a => a.MessageType == "pacs.002.001.10").AckStatus);
    }

    [Fact]
    public void UpsertAck_WithoutUetr_WritesNothing()
    {
        using var db = new LedgerHarness();

        db.CreateStore().UpsertAck(Ack("   ", "pacs.002.001.10", "ACSC"));

        using var scope = db.Read();
        Assert.Empty(scope.Payments);
        Assert.Empty(scope.BankAcks);
    }

    private static StandardBankIso20022InboundAckRequest Ack(
        string uetr, string messageType, string? groupStatus) => new()
        {
            Uetr = uetr,
            MessageType = messageType,
            GroupStatus = groupStatus,
            TransactionStatus = groupStatus,
            Iso20022Xml = $"<Document><MsgId>{messageType}</MsgId></Document>",
            Source = "STANDARD_BANK_WEBHOOK",
            RunbookId = "RB-SBSA-TEST-001",
        };

    private sealed class LedgerHarness : IDisposable
    {
        private readonly ServiceProvider _provider;
        private readonly string _name = Guid.NewGuid().ToString("N");
        private readonly InMemoryDatabaseRoot _root = new();

        public LedgerHarness()
        {
            var services = new ServiceCollection();
            var (name, root) = (_name, _root);
            services.AddDbContext<FabricDbContext>(options => options
                .UseInMemoryDatabase(name, root)
                .ConfigureWarnings(w => w.Ignore(InMemoryEventId.TransactionIgnoredWarning)));
            _provider = services.BuildServiceProvider();
        }

        public StandardBankIso20022LedgerAckStore CreateStore() => new(
            _provider.GetRequiredService<IServiceScopeFactory>(),
            NullLogger<StandardBankIso20022LedgerAckStore>.Instance);

        public FabricDbContext Read()
        {
            var options = new DbContextOptionsBuilder<FabricDbContext>()
                .UseInMemoryDatabase(_name, _root)
                .ConfigureWarnings(w => w.Ignore(InMemoryEventId.TransactionIgnoredWarning))
                .Options;
            return new FabricDbContext(options);
        }

        public void Dispose() => _provider.Dispose();
    }
}
