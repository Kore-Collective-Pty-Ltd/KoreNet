using FluentAssertions;
using SATOSHI.Settlement.Core.Domain;
using SATOSHI.Settlement.Core.Enums;
using Xunit;

namespace KoreNation.Genesis.Tests;

/// <summary>
/// Unit tests for the S.A.T.O.S.H.I. settlement engine domain objects.
/// Verifies state machine, amount immutability, FINAL terminal state, and idempotency.
/// </summary>
public sealed class SatoshiSettlementTests
{
    private static SatoshiSettlementTransaction MakeTransaction(
        decimal amount = 100_000.00m,
        string currency = "USD") =>
        new(
            idempotencyKey: $"IK-{Guid.NewGuid():N}",
            correlationId: $"CORR-{Guid.NewGuid():N}",
            amount: amount,
            currency: currency,
            valueDate: DateOnly.FromDateTime(DateTime.UtcNow.AddDays(2)),
            instructingKoreId: "KID-CMD",
            debtorKoreId: "KID-DEBTOR",
            creditorKoreId: "KID-CREDITOR",
            transactionType: SatoshiTransactionType.CORRIDOR_SETTLEMENT
        );

    // ── State machine ─────────────────────────────────────────────────────────

    [Fact]
    public void FullHappyPath_ReachesSettled()
    {
        var tx = MakeTransaction();
        tx.CurrentState.Should().Be(SatoshiTransactionState.CREATED);
        tx.History.Should().HaveCount(1, because: "creation event is recorded");

        tx.ApplyTransition(SatoshiTransactionState.AUTHORIZED, SatoshiTransitionReason.PRINCIPAL_AUTHORIZED,
            "KID-CMD", "CORR-1", "authorized");
        tx.ApplyTransition(SatoshiTransactionState.PENDING_CLEARING, SatoshiTransitionReason.CLEARING_SUBMITTED,
            "KID-CMD", "CORR-1", "pending clear");
        tx.ApplyTransition(SatoshiTransactionState.CLEARING, SatoshiTransitionReason.CLEARING_CONFIRMED,
            "KID-CMD", "CORR-1", "clearing");
        tx.ApplyTransition(SatoshiTransactionState.CLEARED, SatoshiTransitionReason.CLEARING_ACKNOWLEDGED,
            "KID-CMD", "CORR-1", "cleared");
        tx.ApplyTransition(SatoshiTransactionState.PENDING_SETTLEMENT, SatoshiTransitionReason.SETTLEMENT_SUBMITTED,
            "KID-CMD", "CORR-1", "pending settle");
        tx.ApplyTransition(SatoshiTransactionState.SETTLING, SatoshiTransitionReason.SETTLEMENT_ACKNOWLEDGED,
            "KID-CMD", "CORR-1", "settling");
        tx.ApplyTransition(SatoshiTransactionState.SETTLED, SatoshiTransitionReason.BOOKS_UPDATED,
            "KID-CMD", "CORR-1", "settled");

        tx.CurrentState.Should().Be(SatoshiTransactionState.SETTLED);
        tx.IsTerminal.Should().BeFalse(because: "SETTLED is not FINAL yet");
    }

    [Fact]
    public void FinalTransition_RequiresKoreChainTxId()
    {
        var tx = MakeTransaction();
        AdvanceToSettled(tx);

        var act = () => tx.ApplyTransition(SatoshiTransactionState.FINAL, SatoshiTransitionReason.KORECHAIN_SEALED,
            "KID-CMD", "CORR-1", "final", koreChainTxId: null);

        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*KoreChain*");
    }

    [Fact]
    public void FinalTransition_WithKoreChainTxId_Seals()
    {
        var tx = MakeTransaction();
        AdvanceToSettled(tx);

        tx.ApplyTransition(SatoshiTransactionState.FINAL, SatoshiTransitionReason.KORECHAIN_SEALED,
            "KID-CMD", "CORR-1", "final sealed", koreChainTxId: "TXID-KORECHAIN-001");

        tx.CurrentState.Should().Be(SatoshiTransactionState.FINAL);
        tx.KoreChainSealTxId.Should().Be("TXID-KORECHAIN-001");
        tx.IsTerminal.Should().BeTrue();
        tx.FinalizedAtUtc.Should().NotBeNull();
    }

    [Fact]
    public void Final_IsTerminal_NoFurtherTransitionsPermitted()
    {
        var tx = MakeTransaction();
        AdvanceToSettled(tx);
        tx.ApplyTransition(SatoshiTransactionState.FINAL, SatoshiTransitionReason.KORECHAIN_SEALED,
            "KID-CMD", "CORR-1", "final", koreChainTxId: "TXID-001");

        var act = () => tx.ApplyTransition(SatoshiTransactionState.SETTLED, SatoshiTransitionReason.BOOKS_UPDATED,
            "KID-CMD", "CORR-1", "attempt after final");

        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*FINAL*");
    }

    [Theory]
    [InlineData(SatoshiTransactionState.CREATED, SatoshiTransactionState.FINAL)]
    [InlineData(SatoshiTransactionState.CREATED, SatoshiTransactionState.SETTLED)]
    [InlineData(SatoshiTransactionState.AUTHORIZED, SatoshiTransactionState.FINAL)]
    [InlineData(SatoshiTransactionState.CLEARING, SatoshiTransactionState.FINAL)]
    public void InvalidStateSkips_ShouldThrow(SatoshiTransactionState from, SatoshiTransactionState to)
    {
        SatoshiSettlementStateMachine.IsTransitionValid(from, to).Should().BeFalse(
            because: $"{from} → {to} is an illegal skip");
    }

    // ── Amount invariants ─────────────────────────────────────────────────────

    [Theory]
    [InlineData(0)]
    [InlineData(-1)]
    [InlineData(-0.01)]
    public void NegativeOrZeroAmount_Throws(decimal amount)
    {
        var act = () => MakeTransaction(amount: amount);

        act.Should().Throw<ArgumentOutOfRangeException>()
            .WithMessage("*Amount*auto-corrected*");
    }

    [Fact]
    public void Amount_IsImmutable_AfterCreation()
    {
        var tx = MakeTransaction(amount: 999_999.99m);
        tx.Amount.Should().Be(999_999.99m);

        // Advance state should not alter amount
        tx.ApplyTransition(SatoshiTransactionState.AUTHORIZED, SatoshiTransitionReason.PRINCIPAL_AUTHORIZED,
            "KID-CMD", "CORR-1", "auth");

        tx.Amount.Should().Be(999_999.99m, because: "amount must never change after creation");
    }

    [Fact]
    public void Currency_MustBeThreeCharacterIso4217()
    {
        var act = () => MakeTransaction(currency: "US");
        act.Should().Throw<ArgumentException>().WithMessage("*ISO 4217*");
    }

    // ── Void ──────────────────────────────────────────────────────────────────

    [Fact]
    public void Void_FromCreated_Succeeds()
    {
        var tx = MakeTransaction();
        tx.ApplyTransition(SatoshiTransactionState.VOIDED, SatoshiTransitionReason.MANUAL_VOID,
            "KID-CMD", "CORR-1", "voided");

        tx.CurrentState.Should().Be(SatoshiTransactionState.VOIDED);
        tx.IsTerminal.Should().BeTrue();
    }

    [Fact]
    public void Void_FromClearing_ShouldThrow()
    {
        var tx = MakeTransaction();
        tx.ApplyTransition(SatoshiTransactionState.AUTHORIZED, SatoshiTransitionReason.PRINCIPAL_AUTHORIZED, "KID-CMD", "C1", "a");
        tx.ApplyTransition(SatoshiTransactionState.PENDING_CLEARING, SatoshiTransitionReason.CLEARING_SUBMITTED, "KID-CMD", "C1", "pc");
        tx.ApplyTransition(SatoshiTransactionState.CLEARING, SatoshiTransitionReason.CLEARING_CONFIRMED, "KID-CMD", "C1", "c");

        var act = () => tx.ApplyTransition(SatoshiTransactionState.VOIDED, SatoshiTransitionReason.MANUAL_VOID,
            "KID-CMD", "C1", "cannot void from clearing");

        act.Should().Throw<InvalidOperationException>();
    }

    // ── Idempotency ───────────────────────────────────────────────────────────

    [Fact]
    public void DuplicateIdempotencyKey_ProducesSameTransactionId()
    {
        var key = $"IK-FIXED-{Guid.NewGuid():N}";
        var corrId = "CORR-FIXED";
        var tx1 = new SatoshiSettlementTransaction(key, corrId, 500m, "EUR",
            DateOnly.FromDateTime(DateTime.UtcNow), "KID-A", "KID-B", "KID-C",
            SatoshiTransactionType.INSTITUTIONAL_PAYMENT);
        var tx2 = new SatoshiSettlementTransaction(key, corrId, 500m, "EUR",
            DateOnly.FromDateTime(DateTime.UtcNow), "KID-A", "KID-B", "KID-C",
            SatoshiTransactionType.INSTITUTIONAL_PAYMENT);

        tx1.TransactionId.Should().Be(tx2.TransactionId,
            because: "same idempotency inputs must yield same deterministic TransactionId");
    }

    [Fact]
    public void DifferentAmounts_ProduceDifferentTransactionIds()
    {
        var key = $"IK-{Guid.NewGuid():N}";
        var tx1 = new SatoshiSettlementTransaction(key, "C1", 100m, "USD",
            DateOnly.FromDateTime(DateTime.UtcNow), "KID-A", "KID-B", "KID-C",
            SatoshiTransactionType.CORRIDOR_SETTLEMENT);
        var tx2 = new SatoshiSettlementTransaction(key, "C1", 101m, "USD",
            DateOnly.FromDateTime(DateTime.UtcNow), "KID-A", "KID-B", "KID-C",
            SatoshiTransactionType.CORRIDOR_SETTLEMENT);

        tx1.TransactionId.Should().NotBe(tx2.TransactionId,
            because: "different amounts must yield different TransactionIds — amount tampering must be detectable");
    }

    // ── Helpers ───────────────────────────────────────────────────────────────

    private static void AdvanceToSettled(SatoshiSettlementTransaction tx)
    {
        tx.ApplyTransition(SatoshiTransactionState.AUTHORIZED, SatoshiTransitionReason.PRINCIPAL_AUTHORIZED, "KID-CMD", "C", "a");
        tx.ApplyTransition(SatoshiTransactionState.PENDING_CLEARING, SatoshiTransitionReason.CLEARING_SUBMITTED, "KID-CMD", "C", "b");
        tx.ApplyTransition(SatoshiTransactionState.CLEARING, SatoshiTransitionReason.CLEARING_CONFIRMED, "KID-CMD", "C", "c");
        tx.ApplyTransition(SatoshiTransactionState.CLEARED, SatoshiTransitionReason.CLEARING_ACKNOWLEDGED, "KID-CMD", "C", "d");
        tx.ApplyTransition(SatoshiTransactionState.PENDING_SETTLEMENT, SatoshiTransitionReason.SETTLEMENT_SUBMITTED, "KID-CMD", "C", "e");
        tx.ApplyTransition(SatoshiTransactionState.SETTLING, SatoshiTransitionReason.SETTLEMENT_ACKNOWLEDGED, "KID-CMD", "C", "f");
        tx.ApplyTransition(SatoshiTransactionState.SETTLED, SatoshiTransitionReason.BOOKS_UPDATED, "KID-CMD", "C", "g");
    }
}
