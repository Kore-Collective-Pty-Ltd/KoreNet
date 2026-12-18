using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Models;
using Sentinel.LedgerFinality.Services;
using Xunit;

namespace KoreNet.API.Tests
{
    /// <summary>
    /// DEFECT-20261027 — settlement ledger posting lifecycle tests.
    /// The raw-ADO posting steps are substituted by the testable seam (same
    /// pattern as TreasuryReservationServiceTests) so the decision logic —
    /// reserve → commit → in-transit legs → settlement legs → reversal — is
    /// exercised against real reservation semantics on InMemory EF.
    /// </summary>
    public class SettlementLedgerPostingTests : IDisposable
    {
        private readonly FabricDbContext _context;
        private readonly TestableTreasuryReservationService _reservations;
        private readonly TestablePostingService _sut;

        private const string VaultId = "V-POST-1";

        public SettlementLedgerPostingTests()
        {
            var options = new DbContextOptionsBuilder<FabricDbContext>()
                .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
                .ConfigureWarnings(w => w.Ignore(InMemoryEventId.TransactionIgnoredWarning))
                .Options;

            _context = new FabricDbContext(options);
            _context.Vaults.Add(new VaultRecord { Id = VaultId, Currency = "USD", Balance = 10_000 });
            _context.VaultBalances.Add(new VaultBalance
            {
                VaultId = VaultId, Currency = "USD",
                AvailableBalance = 10_000m, ReservedBalance = 0m, UpdatedAt = DateTime.UtcNow
            });
            _context.SaveChanges();

            _reservations = new TestableTreasuryReservationService(
                _context, new Mock<IAuditTrail>().Object,
                NullLogger<TreasuryReservationService>.Instance);

            _sut = new TestablePostingService(
                _context, _reservations, new StubLedgerFinality(),
                new Mock<IAuditTrail>().Object);
        }

        public void Dispose() => _context.Dispose();

        private static TreasuryTransfer Transfer(
            string id, decimal amount = 1_000m, string? reservationId = null)
            => new()
            {
                TransferId = id,
                FromVaultId = VaultId,
                ToRecipientCode = "fnb",
                ReservationId = reservationId,
                Amount = amount,
                Currency = "USD",
                TransferType = "BANK",
                Status = TransferStatus.Pending,
                MovementStatus = "SUBMITTING",
                DestinationDetails = """{"bic":"FNBZAJJ"}""",
                Metadata = """{"koreId":"KORE-TEST-1"}""",
                CreatedAt = DateTime.UtcNow
            };

        // ── Phase 1: reservation ───────────────────────────────────────────────

        [Fact]
        public async Task EnsureReservation_PreparesRailOwnedReservation_AndLocksFunds()
        {
            var result = await _sut.EnsureDispatchReservationAsync(Transfer("T-1"));

            Assert.True(result.Success);
            Assert.False(result.AlreadyCommitted);
            var reservation = await _context.TreasuryReservations
                .SingleAsync(r => r.ReservationId == result.ReservationId);
            Assert.Equal("USETLE-DISPATCH:T-1", reservation.IdempotencyKey);
            Assert.Equal(ReservationStatus.Reserved, reservation.Status);

            var balance = await _context.VaultBalances.SingleAsync(b => b.VaultId == VaultId);
            Assert.Equal(9_000m, balance.AvailableBalance);
            Assert.Equal(1_000m, balance.ReservedBalance);
        }

        [Fact]
        public async Task EnsureReservation_InsufficientFunds_IsRetryableFailure()
        {
            var result = await _sut.EnsureDispatchReservationAsync(Transfer("T-2", amount: 99_000m));

            Assert.False(result.Success);
            Assert.True(result.Retryable);
            Assert.Contains("Insufficient", result.Error);
        }

        [Fact]
        public async Task EnsureReservation_UsesCallerBoundReservation()
        {
            var bound = (await _reservations.PrepareReservationAsync(
                new PrepareReservationCommand(VaultId, "USD", 500m, "CALLER-KEY-1")))
                .Reservation;

            var result = await _sut.EnsureDispatchReservationAsync(
                Transfer("T-3", amount: 500m, reservationId: bound.ReservationId));

            Assert.True(result.Success);
            Assert.Equal(bound.ReservationId, result.ReservationId);
            Assert.False(result.AlreadyCommitted);
        }

        [Fact]
        public async Task EnsureReservation_MissingBoundReservation_IsNonRetryableFailure()
        {
            var result = await _sut.EnsureDispatchReservationAsync(
                Transfer("T-4", reservationId: "RES-GONE"));

            Assert.False(result.Success);
            Assert.False(result.Retryable);
        }

        // ── Phase 2: commit + dispatch legs ─────────────────────────────────────

        [Fact]
        public async Task CommitFunding_CommitsReservation_PostsInTransitLegs()
        {
            var transfer = Transfer("T-5");
            var ensured = await _sut.EnsureDispatchReservationAsync(transfer);

            var held = await _context.TreasuryReservations.SingleAsync(r => r.ReservationId == ensured.ReservationId);
            Assert.Equal(ReservationStatus.Reserved, held.Status);
            Assert.Empty(_sut.DispatchLegPosts);
            Assert.Empty(_sut.SettlementLegPosts);

            var committed = await _sut.CommitDispatchFundingAsync(
                transfer, ensured.ReservationId!, ensured.AlreadyCommitted,
                "INSTR-US-T-5", "uetr-5", "FNBZAJJ");

            Assert.True(committed.Success);
            var reservation = await _context.TreasuryReservations
                .SingleAsync(r => r.ReservationId == ensured.ReservationId);
            Assert.Equal(ReservationStatus.Committed, reservation.Status);

            var balance = await _context.VaultBalances.SingleAsync(b => b.VaultId == VaultId);
            Assert.Equal(9_000m, balance.AvailableBalance); // funds have left the vault
            Assert.Equal(0m, balance.ReservedBalance);

            Assert.Single(_sut.DispatchLegPosts);
            Assert.True(await _sut.LegExistsAsync("INSTR-US-T-5", "DR"));
            Assert.True(await _sut.LegExistsAsync("INSTR-US-T-5", "CR"));
            // A provisional in-transit debit/credit is not beneficiary posting.
            Assert.Empty(_sut.SettlementLegPosts);
            Assert.False(await _sut.LegExistsAsync("INSTR-US-T-5", "SETTLE-DR"));
            Assert.False(await _sut.LegExistsAsync("INSTR-US-T-5", "SETTLE-CR"));
        }

        [Fact]
        public async Task RetryAfterCommit_ReusesCommittedReservation()
        {
            var transfer = Transfer("T-6");
            var first = await _sut.EnsureDispatchReservationAsync(transfer);
            await _sut.CommitDispatchFundingAsync(
                transfer, first.ReservationId!, first.AlreadyCommitted,
                "INSTR-US-T-6", "uetr-6", "FNBZAJJ");

            // Second dispatch attempt (post-mint failure retry): prepare replays
            // the committed reservation instead of double-locking funds.
            var second = await _sut.EnsureDispatchReservationAsync(transfer);

            Assert.True(second.Success);
            Assert.True(second.AlreadyCommitted);
            Assert.Equal(first.ReservationId, second.ReservationId);
        }

        // ── Phase 3: settlement legs ────────────────────────────────────────────

        [Fact]
        public async Task SettlementLegs_SkippedWhenNoDispatchLegs()
        {
            await _sut.PostSettlementLegsAsync(Transfer("T-7"), "KORE-TEST-1", "uetr-7", "REF", "DIG");

            Assert.Empty(_sut.SettlementLegPosts);
        }

        [Fact]
        public async Task SettlementLegs_PostedAfterDispatchLegs()
        {
            var transfer = Transfer("T-8");
            var ensured = await _sut.EnsureDispatchReservationAsync(transfer);
            await _sut.CommitDispatchFundingAsync(
                transfer, ensured.ReservationId!, ensured.AlreadyCommitted,
                "INSTR-US-T-8", "uetr-8", "FNBZAJJ");

            await _sut.PostSettlementLegsAsync(transfer, "KORE-TEST-1", "uetr-8", "MT910-X", "sha256:z");

            Assert.Single(_sut.SettlementLegPosts);
            Assert.True(await _sut.LegExistsAsync("INSTR-US-T-8", "SETTLE-DR"));
        }

        // ── Phase 4: reversal ───────────────────────────────────────────────────

        [Fact]
        public async Task Reversal_RefusedOnceSettlementLegsExist()
        {
            var transfer = Transfer("T-9");
            var ensured = await _sut.EnsureDispatchReservationAsync(transfer);
            await _sut.CommitDispatchFundingAsync(
                transfer, ensured.ReservationId!, ensured.AlreadyCommitted,
                "INSTR-US-T-9", "uetr-9", "FNBZAJJ");
            await _sut.PostSettlementLegsAsync(transfer, "KORE-TEST-1", "uetr-9", "REF", "DIG");

            await _sut.PostReversalLegsAsync(transfer, "late rejection", rejected: true);

            Assert.Empty(_sut.ReversalPosts);
        }

        [Fact]
        public async Task Reversal_PostsWhenDispatchLegsExist_NotSettled()
        {
            var transfer = Transfer("T-10");
            var ensured = await _sut.EnsureDispatchReservationAsync(transfer);
            await _sut.CommitDispatchFundingAsync(
                transfer, ensured.ReservationId!, ensured.AlreadyCommitted,
                "INSTR-US-T-10", "uetr-10", "FNBZAJJ");

            await _sut.PostReversalLegsAsync(transfer, "Settlement timeout after 48h", rejected: false);

            Assert.Single(_sut.ReversalPosts);
            Assert.True(await _sut.LegExistsAsync("INSTR-US-T-10", "REV-DR"));
        }

        [Fact]
        public async Task Reversal_ReleasesReservedOnlyReservation()
        {
            // DLQ before commit: reservation RESERVED, no dispatch legs.
            var transfer = Transfer("T-11");
            await _sut.EnsureDispatchReservationAsync(transfer);

            await _sut.PostReversalLegsAsync(transfer, "DLQ: no rail matched", rejected: false);

            var plan = Assert.Single(_sut.ReversalPosts);
            Assert.False(plan.HasDispatchLegs);
            Assert.Equal(1, plan.ReservationCount);
        }

        [Fact]
        public async Task Reversal_IsNoOp_WhenNothingWasPosted()
        {
            await _sut.PostReversalLegsAsync(Transfer("T-12"), "rejection", rejected: true);

            Assert.Empty(_sut.ReversalPosts);
        }

        // ── test doubles ────────────────────────────────────────────────────────

        private sealed class StubLedgerFinality : ILedgerStateMachineService
        {
            public Task<LedgerFinalityTransaction> CreateTransactionAsync(CreateTransactionRequest request)
                => Task.FromResult(new LedgerFinalityTransaction
                {
                    KoreId = request.KoreId,
                    Currency = request.Currency,
                    SenderBankCode = request.SenderBankCode,
                    ReceiverBankCode = request.ReceiverBankCode,
                    Corridor = request.Corridor,
                    AccountType = request.AccountType,
                    RailType = request.RailType
                });
            public Task<LedgerFinalityTransaction> TransitionStateAsync(
                Guid transactionId, LedgerState newState, StateTransitionEvidence evidence)
                => Task.FromResult(new LedgerFinalityTransaction
                {
                    KoreId = "STUB",
                    Currency = "USD",
                    SenderBankCode = "KORENET",
                    ReceiverBankCode = "BANK",
                    Corridor = "USD-BANK",
                    AccountType = "TREASURY_VAULT",
                    RailType = "UNIVERSAL_SETTLEMENT"
                });
            public Task<LedgerFinalityTransaction?> GetTransactionAsync(Guid transactionId)
                => Task.FromResult<LedgerFinalityTransaction?>(null);
            public Task<LedgerFinalityTransaction?> GetTransactionByKoreIdAsync(string koreId)
                => Task.FromResult<LedgerFinalityTransaction?>(null);
            public Task<IEnumerable<LedgerFinalityTransaction>> GetTransactionsInStateAsync(LedgerState state)
                => Task.FromResult(Enumerable.Empty<LedgerFinalityTransaction>());
            public Task<IEnumerable<LedgerFinalityTransaction>> GetTransactionsInViolationAsync()
                => Task.FromResult(Enumerable.Empty<LedgerFinalityTransaction>());
            public Task ValidateInvariantsAsync(Guid transactionId) => Task.CompletedTask;
            public Task<bool> IsValidTransitionAsync(LedgerState fromState, LedgerState toState)
                => Task.FromResult(true);
        }

        private sealed class TestablePostingService : SettlementLedgerPostingService
        {
            private readonly HashSet<string> _legs = new(StringComparer.Ordinal);
            private readonly Dictionary<string, string> _bics = new(StringComparer.Ordinal);

            public List<string> DispatchLegPosts { get; } = new();
            public List<string> SettlementLegPosts { get; } = new();
            public List<(bool HasDispatchLegs, int ReservationCount)> ReversalPosts { get; } = new();

            public TestablePostingService(
                FabricDbContext context,
                ITreasuryReservationService reservations,
                ILedgerStateMachineService ledgerFinality,
                IAuditTrail auditTrail)
                : base(context, reservations, ledgerFinality, auditTrail,
                    NullLogger<SettlementLedgerPostingService>.Instance)
            {
            }

            public Task<bool> LegExistsAsync(string instructionId, string leg)
                => Task.FromResult(_legs.Contains($"LE-{instructionId}-{leg}"));

            protected override Task<bool> LedgerLegExistsAsync(
                string instructionId, string leg, CancellationToken ct)
                => LegExistsAsync(instructionId, leg);

            protected override Task<string?> ResolveCreditorBicAsync(
                string instructionId, CancellationToken ct)
                => Task.FromResult(_bics.TryGetValue(instructionId, out var bic) ? bic : null);

            protected override Task PostDispatchLegsAsync(
                TreasuryTransfer transfer, string instructionId, string uetr,
                string creditorBic, string? reservationId, long amountCents, CancellationToken ct)
            {
                DispatchLegPosts.Add(instructionId);
                _legs.Add($"LE-{instructionId}-DR");
                _legs.Add($"LE-{instructionId}-CR");
                return Task.CompletedTask;
            }

            protected override Task PostSettlementLegsCoreAsync(
                TreasuryTransfer transfer, string instructionId, string uetr,
                string creditorBic, string? bankReference, string? upstreamDigest,
                long amountCents, CancellationToken ct)
            {
                SettlementLegPosts.Add(instructionId);
                _legs.Add($"LE-{instructionId}-SETTLE-DR");
                _legs.Add($"LE-{instructionId}-SETTLE-CR");
                return Task.CompletedTask;
            }

            protected override Task PostReversalLegsCoreAsync(ReversalPlan plan, CancellationToken ct)
            {
                ReversalPosts.Add((plan.HasDispatchLegs, plan.Reservations.Count));
                if (plan.HasDispatchLegs)
                {
                    _legs.Add($"LE-{plan.InstructionId}-REV-DR");
                    _legs.Add($"LE-{plan.InstructionId}-REV-CR");
                }
                return Task.CompletedTask;
            }
        }
    }
}
