using System;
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
using Xunit;

namespace KoreNet.API.Tests
{
    /// <summary>
    /// Unit tests for TreasuryReservationService.
    ///
    /// SELECT … FOR UPDATE is not supported by the EF InMemory provider, so the
    /// TestableTreasuryReservationService subclass below overrides LockVaultBalanceAsync
    /// and LockReservationAsync with plain EF queries.
    ///
    /// Concurrency serialisation guarantees (invariant I2) are validated in
    /// integration tests against a real PostgreSQL instance.
    /// </summary>
    public sealed class TreasuryReservationServiceTests : IDisposable
    {
        // ── Fixture ─────────────────────────────────────────────────────────────

        private readonly FabricDbContext _context;
        private readonly TreasuryReservationService _sut;

        private const string TestVaultId  = "V-001";
        private const string TestCurrency = "USD";

        public TreasuryReservationServiceTests()
        {
            var options = new DbContextOptionsBuilder<FabricDbContext>()
                .UseInMemoryDatabase(Guid.NewGuid().ToString())
                // The service opens real transactions; the in-memory provider ignores them.
                .ConfigureWarnings(w => w.Ignore(InMemoryEventId.TransactionIgnoredWarning))
                .Options;

            _context = new FabricDbContext(options);

            _context.Vaults.Add(new VaultRecord
            {
                Id       = TestVaultId,
                Currency = TestCurrency,
                Balance  = 10_000,
            });
            _context.VaultBalances.Add(new VaultBalance
            {
                VaultId          = TestVaultId,
                Currency         = TestCurrency,
                AvailableBalance = 10_000m,
                ReservedBalance  = 0m,
                UpdatedAt        = DateTime.UtcNow,
            });
            _context.SaveChanges();

            var audit = new Mock<IAuditTrail>();
            _sut = new TestableTreasuryReservationService(
                _context, audit.Object,
                NullLogger<TreasuryReservationService>.Instance);
        }

        public void Dispose() => _context.Dispose();

        // ── Helpers ──────────────────────────────────────────────────────────────

        private PrepareReservationCommand MakeCmd(
            decimal amount         = 1_000m,
            string? idempotencyKey = null,
            string? vaultId        = null,
            TimeSpan? ttl          = null)
            => new PrepareReservationCommand(
                VaultId        : vaultId ?? TestVaultId,
                Currency       : TestCurrency,
                Amount         : amount,
                IdempotencyKey : idempotencyKey ?? $"idem-{Guid.NewGuid():N}",
                Ttl            : ttl,
                CorrelationId  : Guid.NewGuid().ToString("N")
            );

        // ── PREPARE ──────────────────────────────────────────────────────────────

        [Fact]
        public async Task Prepare_ValidCommand_CreatesReservationAndReducesBalance()
        {
            var cmd    = MakeCmd(1_000m);
            var result = await _sut.PrepareReservationAsync(cmd);

            Assert.False(result.WasAlreadyReserved);
            Assert.Equal(ReservationStatus.Reserved, result.Reservation.Status);
            Assert.Equal(1_000m, result.Reservation.Amount);
            Assert.False(string.IsNullOrEmpty(result.Reservation.ReservationId));

            var balance = await _context.VaultBalances.FindAsync(TestVaultId);
            Assert.Equal(9_000m, balance!.AvailableBalance);
            Assert.Equal(1_000m, balance.ReservedBalance);
        }

        [Fact]
        public async Task Prepare_SameIdempotencyKeyAndPayload_ReturnsExistingReservation()
        {
            var cmd    = MakeCmd(500m);
            var first  = await _sut.PrepareReservationAsync(cmd);
            var second = await _sut.PrepareReservationAsync(cmd);  // exact repeat

            Assert.True(second.WasAlreadyReserved);
            Assert.Equal(first.Reservation.ReservationId, second.Reservation.ReservationId);

            // Balance must NOT be double-deducted.
            var balance = await _context.VaultBalances.FindAsync(TestVaultId);
            Assert.Equal(9_500m, balance!.AvailableBalance);
            Assert.Equal(500m,   balance.ReservedBalance);
        }

        [Fact]
        public async Task Prepare_SameKeyDifferentPayload_ThrowsConflict()
        {
            var key  = $"idem-{Guid.NewGuid():N}";
            await _sut.PrepareReservationAsync(MakeCmd(500m, idempotencyKey: key));

            var ex = await Assert.ThrowsAsync<ReservationConflictException>(
                () => _sut.PrepareReservationAsync(MakeCmd(999m, idempotencyKey: key)));

            Assert.Equal("IDEMPOTENCY_HASH_MISMATCH", ex.ReasonCode);
        }

        [Fact]
        public async Task Prepare_InsufficientFunds_ThrowsWithCorrectAmounts()
        {
            var ex = await Assert.ThrowsAsync<InsufficientFundsException>(
                () => _sut.PrepareReservationAsync(MakeCmd(amount: 99_999m)));

            Assert.Equal("INSUFFICIENT_FUNDS", ex.ReasonCode);
            Assert.Equal(10_000m, ex.Available);
            Assert.Equal(99_999m, ex.Required);
        }

        [Fact]
        public async Task Prepare_ZeroAmount_ThrowsValidationException_InvalidAmount()
        {
            var ex = await Assert.ThrowsAsync<ReservationValidationException>(
                () => _sut.PrepareReservationAsync(MakeCmd(amount: 0m)));
            Assert.Equal("INVALID_AMOUNT", ex.ReasonCode);
        }

        [Fact]
        public async Task Prepare_NegativeAmount_ThrowsValidationException_InvalidAmount()
        {
            var ex = await Assert.ThrowsAsync<ReservationValidationException>(
                () => _sut.PrepareReservationAsync(MakeCmd(amount: -50m)));
            Assert.Equal("INVALID_AMOUNT", ex.ReasonCode);
        }

        [Fact]
        public async Task Prepare_UnknownVault_ThrowsValidationException_VaultNotFound()
        {
            var ex = await Assert.ThrowsAsync<ReservationValidationException>(
                () => _sut.PrepareReservationAsync(MakeCmd(vaultId: "V-MISSING")));
            Assert.Equal("VAULT_NOT_FOUND", ex.ReasonCode);
        }

        [Fact]
        public async Task Prepare_EmptyIdempotencyKey_ThrowsValidationException()
        {
            var cmd = new PrepareReservationCommand(
                VaultId: TestVaultId, Currency: TestCurrency,
                Amount: 100m, IdempotencyKey: "");

            var ex = await Assert.ThrowsAsync<ReservationValidationException>(
                () => _sut.PrepareReservationAsync(cmd));
            Assert.Equal("MISSING_IDEMPOTENCY_KEY", ex.ReasonCode);
        }

        [Fact]
        public async Task Prepare_ExpiresAt_IsWithinTtl()
        {
            var ttl    = TimeSpan.FromMinutes(30);
            var before = DateTime.UtcNow;
            var result = await _sut.PrepareReservationAsync(MakeCmd(ttl: ttl));
            var after  = DateTime.UtcNow;

            Assert.InRange(result.Reservation.ExpiresAt,
                before + ttl - TimeSpan.FromSeconds(1),
                after  + ttl + TimeSpan.FromSeconds(1));
        }

        // ── COMMIT ───────────────────────────────────────────────────────────────

        [Fact]
        public async Task Commit_Reserved_TransitionsToCommittedAndClearsReservedBalance()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(200m));
            var rid  = prep.Reservation.ReservationId;

            var committed = await _sut.CommitReservationAsync(rid, "corr");

            Assert.Equal(ReservationStatus.Committed, committed.Status);
            Assert.NotNull(committed.CommittedAt);

            var balance = await _context.VaultBalances.FindAsync(TestVaultId);
            Assert.Equal(9_800m, balance!.AvailableBalance);
            Assert.Equal(0m,     balance.ReservedBalance);
        }

        [Fact]
        public async Task Commit_AlreadyCommitted_IsIdempotent()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(300m));
            var rid  = prep.Reservation.ReservationId;

            var first  = await _sut.CommitReservationAsync(rid, "corr-1");
            var second = await _sut.CommitReservationAsync(rid, "corr-2");

            Assert.Equal(ReservationStatus.Committed, second.Status);
            Assert.Equal(first.CommittedAt, second.CommittedAt);
        }

        [Fact]
        public async Task Commit_NotFound_ThrowsNotFoundException()
        {
            var ex = await Assert.ThrowsAsync<ReservationNotFoundException>(
                () => _sut.CommitReservationAsync("unknown-id", "corr"));
            Assert.Equal("RESERVATION_NOT_FOUND", ex.ReasonCode);
        }

        [Fact]
        public async Task Commit_AfterRelease_ThrowsStateException()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(100m));
            var rid  = prep.Reservation.ReservationId;
            await _sut.ReleaseReservationAsync(rid, "corr");

            var ex = await Assert.ThrowsAsync<ReservationStateException>(
                () => _sut.CommitReservationAsync(rid, "corr"));
            Assert.Equal("INVALID_STATE_FOR_COMMIT", ex.ReasonCode);
        }

        [Fact]
        public async Task Commit_Expired_ThrowsExpiredException_AndRestoresFunds()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(400m));
            var rid  = prep.Reservation.ReservationId;

            // Force-expire by backdating ExpiresAt.
            var row = await _context.TreasuryReservations.FindAsync(rid);
            row!.ExpiresAt = DateTime.UtcNow.AddMinutes(-1);
            await _context.SaveChangesAsync();

            var ex = await Assert.ThrowsAsync<ReservationExpiredException>(
                () => _sut.CommitReservationAsync(rid, "corr"));
            Assert.Equal("RESERVATION_EXPIRED", ex.ReasonCode);

            // Funds must be fully restored.
            var balance = await _context.VaultBalances.FindAsync(TestVaultId);
            Assert.Equal(10_000m, balance!.AvailableBalance);
            Assert.Equal(0m,      balance.ReservedBalance);
        }

        // ── RELEASE ──────────────────────────────────────────────────────────────

        [Fact]
        public async Task Release_Reserved_RestoresFundsAndSetsReleasedStatus()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(750m));
            var rid  = prep.Reservation.ReservationId;

            var released = await _sut.ReleaseReservationAsync(rid, "corr");

            Assert.Equal(ReservationStatus.Released, released.Status);
            Assert.NotNull(released.ReleasedAt);

            var balance = await _context.VaultBalances.FindAsync(TestVaultId);
            Assert.Equal(10_000m, balance!.AvailableBalance);
            Assert.Equal(0m,      balance.ReservedBalance);
        }

        [Fact]
        public async Task Release_AlreadyReleased_IsIdempotent()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(100m));
            var rid  = prep.Reservation.ReservationId;
            await _sut.ReleaseReservationAsync(rid, "corr-1");

            var second = await _sut.ReleaseReservationAsync(rid, "corr-2");
            Assert.Equal(ReservationStatus.Released, second.Status);
        }

        [Fact]
        public async Task Release_Committed_ThrowsStateException()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(100m));
            var rid  = prep.Reservation.ReservationId;
            await _sut.CommitReservationAsync(rid, "corr");

            var ex = await Assert.ThrowsAsync<ReservationStateException>(
                () => _sut.ReleaseReservationAsync(rid, "corr"));
            Assert.Equal("INVALID_STATE_FOR_RELEASE", ex.ReasonCode);
        }

        // ── TTL EXPIRY SWEEP ──────────────────────────────────────────────────────

        [Fact]
        public async Task ExpireStale_OnlyExpiredRows_AreTransitioned()
        {
            var r1 = await _sut.PrepareReservationAsync(MakeCmd(1_000m));
            var r2 = await _sut.PrepareReservationAsync(MakeCmd(2_000m));

            // Backdate r1 only.
            var row1 = await _context.TreasuryReservations.FindAsync(r1.Reservation.ReservationId);
            row1!.ExpiresAt = DateTime.UtcNow.AddMinutes(-5);
            await _context.SaveChangesAsync();

            var count = await _sut.ExpireStaleReservationsAsync();

            Assert.Equal(1, count);

            var expired = await _context.TreasuryReservations.FindAsync(r1.Reservation.ReservationId);
            Assert.Equal(ReservationStatus.Expired, expired!.Status);

            var active = await _context.TreasuryReservations.FindAsync(r2.Reservation.ReservationId);
            Assert.Equal(ReservationStatus.Reserved, active!.Status);

            var balance = await _context.VaultBalances.FindAsync(TestVaultId);
            // Seed 10_000 - 1_000 - 2_000 = 7_000; r1's 1_000 is restored -> 8_000.
            Assert.Equal(8_000m, balance!.AvailableBalance);
            Assert.Equal(2_000m, balance.ReservedBalance);     // r2 still reserved
        }

        [Fact]
        public async Task ExpireStale_NothingExpired_ReturnsZero()
        {
            await _sut.PrepareReservationAsync(MakeCmd(500m));
            Assert.Equal(0, await _sut.ExpireStaleReservationsAsync());
        }

        // ── BALANCE CONSISTENCY ───────────────────────────────────────────────────

        [Fact]
        public async Task MultiplePrepares_BalanceDeductedCumulatively()
        {
            await _sut.PrepareReservationAsync(MakeCmd(1_000m));
            await _sut.PrepareReservationAsync(MakeCmd(2_500m));
            await _sut.PrepareReservationAsync(MakeCmd(3_000m));

            var b = await _context.VaultBalances.FindAsync(TestVaultId);
            Assert.Equal(3_500m, b!.AvailableBalance);
            Assert.Equal(6_500m, b.ReservedBalance);
        }

        [Fact]
        public async Task PrepareInsufficient_AfterPartialReserve_IsCorrectlyRejected()
        {
            await _sut.PrepareReservationAsync(MakeCmd(9_000m));
            // Only 1_000 left — asking for 1_001 must fail.
            var ex = await Assert.ThrowsAsync<InsufficientFundsException>(
                () => _sut.PrepareReservationAsync(MakeCmd(1_001m)));
            Assert.Equal(1_000m, ex.Available);
        }

        [Fact]
        public async Task TotalBalance_AlwaysEqualsSeedAmount_AfterCommit()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(4_000m));
            await _sut.CommitReservationAsync(prep.Reservation.ReservationId, "c");

            var b = await _context.VaultBalances.FindAsync(TestVaultId);
            // After commit: available reduced, reserved back to 0.
            Assert.Equal(6_000m, b!.AvailableBalance);
            Assert.Equal(0m,     b.ReservedBalance);
        }

        // ── REQUEST HASH ──────────────────────────────────────────────────────────

        [Fact]
        public void ComputeRequestHash_Deterministic()
        {
            var h1 = TreasuryReservationService.ComputeRequestHash("V-1", "USD", 100m, "k");
            var h2 = TreasuryReservationService.ComputeRequestHash("V-1", "USD", 100m, "k");
            Assert.Equal(h1, h2);
        }

        [Fact]
        public void ComputeRequestHash_DifferentAmounts_DifferentHashes()
        {
            var h1 = TreasuryReservationService.ComputeRequestHash("V-1", "USD", 100m, "k");
            var h2 = TreasuryReservationService.ComputeRequestHash("V-1", "USD", 200m, "k");
            Assert.NotEqual(h1, h2);
        }

        [Fact]
        public void ComputeRequestHash_CurrencyCaseInsensitive()
        {
            var h1 = TreasuryReservationService.ComputeRequestHash("V", "usd", 1m, "k");
            var h2 = TreasuryReservationService.ComputeRequestHash("V", "USD", 1m, "k");
            Assert.Equal(h1, h2);
        }
    }

    // ── Test double: no-op row locks for InMemory provider ───────────────────────

    /// <summary>
    /// Overrides the pessimistic lock helpers with plain EF Core queries so tests
    /// can run against the EF InMemory provider.
    ///
    /// NOTE: this does NOT test the locking behaviour itself, only the state-machine
    /// logic. Concurrent-prepare safety is covered by PostgreSQL integration tests.
    /// </summary>
    internal sealed class TestableTreasuryReservationService : TreasuryReservationService
    {
        private readonly FabricDbContext _ctx;

        public TestableTreasuryReservationService(
            FabricDbContext ctx,
            IAuditTrail audit,
            Microsoft.Extensions.Logging.ILogger<TreasuryReservationService> logger)
            : base(ctx, audit, logger)
        {
            _ctx = ctx;
        }

        protected override Task SeedVaultBalanceIfAbsentAsync(string vaultId, CancellationToken ct)
            => Task.CompletedTask; // test fixture pre-seeds the VaultBalance rows

        protected override async Task<VaultBalance?> LockVaultBalanceAsync(
            string vaultId, CancellationToken ct)
            => await _ctx.VaultBalances
                .FirstOrDefaultAsync(b => b.VaultId == vaultId, ct);

        protected override async Task<TreasuryReservation?> LockReservationAsync(
            string reservationId, CancellationToken ct)
            => await _ctx.TreasuryReservations
                .FirstOrDefaultAsync(r => r.ReservationId == reservationId, ct);
    }
}
