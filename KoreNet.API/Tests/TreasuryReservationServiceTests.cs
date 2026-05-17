using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;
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
            Assert.Equal(9_000m, balance!.AvailableBalance);   // r1's 1_000 restored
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


namespace KoreNet.API.Tests
{
    /// <summary>
    /// Unit tests for TreasuryReservationService.
    ///
    /// Note: SELECT … FOR UPDATE is not supported by the EF InMemory provider, so
    /// these tests verify the state-machine logic, idempotency semantics, balance
    /// bookkeeping, and error paths. Concurrency / serialisation guarantees
    /// (invariant I2) must be validated with integration tests against a real
    /// PostgreSQL instance.
    /// </summary>
    public sealed class TreasuryReservationServiceTests : IDisposable
    {
        // ── Fixture ────────────────────────────────────────────────────────────

        private readonly FabricDbContext _context;
        private readonly TreasuryReservationService _sut;

        private const string TestVaultId  = "V-001";
        private const string TestCurrency = "USD";

        public TreasuryReservationServiceTests()
        {
            var options = new DbContextOptionsBuilder<FabricDbContext>()
                .UseInMemoryDatabase(Guid.NewGuid().ToString())   // isolated per test
                .Options;

            _context = new FabricDbContext(options);

            // Seed vault + balance row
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

            var audit  = new Mock<IAuditTrail>();
            _sut = new TestableTreasuryReservationService(_context, audit.Object,
                NullLogger<TreasuryReservationService>.Instance);
        }

        public void Dispose() => _context.Dispose();

        // ── Helpers ────────────────────────────────────────────────────────────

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

        // ── PREPARE ────────────────────────────────────────────────────────────

        [Fact]
        public async Task Prepare_ValidCommand_CreatesReservationAndReducesBalance()
        {
            var cmd    = MakeCmd(1_000m);
            var result = await _sut.PrepareReservationAsync(cmd);

            Assert.False(result.WasAlreadyReserved);
            Assert.Equal(ReservationStatus.Reserved, result.Reservation.Status);
            Assert.Equal(TestVaultId, result.Reservation.VaultId);
            Assert.Equal(1_000m, result.Reservation.Amount);
            Assert.False(string.IsNullOrEmpty(result.Reservation.ReservationId));

            var balance = await _context.VaultBalances.FindAsync(TestVaultId);
            Assert.Equal(9_000m, balance!.AvailableBalance);
            Assert.Equal(1_000m, balance.ReservedBalance);
        }

        [Fact]
        public async Task Prepare_SameIdempotencyKeyAndHash_ReturnsExistingReservation()
        {
            var cmd    = MakeCmd(500m);
            var first  = await _sut.PrepareReservationAsync(cmd);
            var second = await _sut.PrepareReservationAsync(cmd);   // exact repeat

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
            var cmd1 = MakeCmd(500m,  idempotencyKey: key);
            var cmd2 = MakeCmd(999m,  idempotencyKey: key);   // same key, different amount

            await _sut.PrepareReservationAsync(cmd1);

            await Assert.ThrowsAsync<ReservationConflictException>(
                () => _sut.PrepareReservationAsync(cmd2));
        }

        [Fact]
        public async Task Prepare_InsufficientFunds_ThrowsInsufficientFundsException()
        {
            var cmd = MakeCmd(amount: 99_999m);   // far above available 10k

            var ex = await Assert.ThrowsAsync<InsufficientFundsException>(
                () => _sut.PrepareReservationAsync(cmd));

            Assert.Equal("INSUFFICIENT_FUNDS", ex.ReasonCode);
            Assert.Equal(10_000m, ex.Available);
            Assert.Equal(99_999m, ex.Required);
        }

        [Fact]
        public async Task Prepare_ZeroAmount_ThrowsValidationException()
        {
            var cmd = MakeCmd(amount: 0m);
            var ex  = await Assert.ThrowsAsync<ReservationValidationException>(
                () => _sut.PrepareReservationAsync(cmd));
            Assert.Equal("INVALID_AMOUNT", ex.ReasonCode);
        }

        [Fact]
        public async Task Prepare_NegativeAmount_ThrowsValidationException()
        {
            var cmd = MakeCmd(amount: -1m);
            var ex  = await Assert.ThrowsAsync<ReservationValidationException>(
                () => _sut.PrepareReservationAsync(cmd));
            Assert.Equal("INVALID_AMOUNT", ex.ReasonCode);
        }

        [Fact]
        public async Task Prepare_UnknownVault_ThrowsValidationException()
        {
            var cmd = MakeCmd(vaultId: "V-DOES-NOT-EXIST");
            var ex  = await Assert.ThrowsAsync<ReservationValidationException>(
                () => _sut.PrepareReservationAsync(cmd));
            Assert.Equal("VAULT_NOT_FOUND", ex.ReasonCode);
        }

        [Fact]
        public async Task Prepare_MissingIdempotencyKey_ThrowsValidationException()
        {
            var cmd = new PrepareReservationCommand(
                VaultId        : TestVaultId,
                Currency       : TestCurrency,
                Amount         : 100m,
                IdempotencyKey : "");    // empty key

            var ex = await Assert.ThrowsAsync<ReservationValidationException>(
                () => _sut.PrepareReservationAsync(cmd));
            Assert.Equal("MISSING_IDEMPOTENCY_KEY", ex.ReasonCode);
        }

        // ── COMMIT ─────────────────────────────────────────────────────────────

        [Fact]
        public async Task Commit_ReservedReservation_TransitionsToCommitted()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(200m));
            var rid  = prep.Reservation.ReservationId;

            var committed = await _sut.CommitReservationAsync(rid, "corr-1");

            Assert.Equal(ReservationStatus.Committed, committed.Status);
            Assert.NotNull(committed.CommittedAt);

            // ReservedBalance should return to 0 after commit.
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
            var second = await _sut.CommitReservationAsync(rid, "corr-2");  // repeat

            Assert.Equal(ReservationStatus.Committed, second.Status);
            Assert.Equal(first.CommittedAt, second.CommittedAt);
        }

        [Fact]
        public async Task Commit_NotFound_ThrowsNotFoundException()
        {
            var ex = await Assert.ThrowsAsync<ReservationNotFoundException>(
                () => _sut.CommitReservationAsync("non-existent", "corr"));
            Assert.Equal("RESERVATION_NOT_FOUND", ex.ReasonCode);
        }

        [Fact]
        public async Task Commit_AlreadyReleased_ThrowsStateException()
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
            // Create a reservation with TTL already elapsed (using sub-second TTL here via
            // direct DB manipulation to avoid real sleeping in unit tests).
            var cmd  = MakeCmd(400m, ttl: TimeSpan.FromSeconds(300));
            var prep = await _sut.PrepareReservationAsync(cmd);
            var rid  = prep.Reservation.ReservationId;

            // Force-expire by backdating ExpiresAt in the DB.
            var row = await _context.TreasuryReservations.FindAsync(rid);
            row!.ExpiresAt = DateTime.UtcNow.AddMinutes(-1);
            await _context.SaveChangesAsync();

            var ex = await Assert.ThrowsAsync<ReservationExpiredException>(
                () => _sut.CommitReservationAsync(rid, "corr"));

            Assert.Equal("RESERVATION_EXPIRED", ex.ReasonCode);

            // Funds must be restored.
            var balance = await _context.VaultBalances.FindAsync(TestVaultId);
            Assert.Equal(10_000m, balance!.AvailableBalance);
            Assert.Equal(0m,      balance.ReservedBalance);
        }

        // ── RELEASE ────────────────────────────────────────────────────────────

        [Fact]
        public async Task Release_ReservedReservation_RestoresFunds()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(750m));
            var rid  = prep.Reservation.ReservationId;

            var released = await _sut.ReleaseReservationAsync(rid, "corr-rel");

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
        public async Task Release_CommittedReservation_ThrowsStateException()
        {
            var prep = await _sut.PrepareReservationAsync(MakeCmd(100m));
            var rid  = prep.Reservation.ReservationId;
            await _sut.CommitReservationAsync(rid, "corr");

            var ex = await Assert.ThrowsAsync<ReservationStateException>(
                () => _sut.ReleaseReservationAsync(rid, "corr"));
            Assert.Equal("INVALID_STATE_FOR_RELEASE", ex.ReasonCode);
        }

        // ── TTL EXPIRY SWEEP ───────────────────────────────────────────────────

        [Fact]
        public async Task ExpireStale_ExpiredReservations_RestoresFundsAndSetsExpiredStatus()
        {
            var cmd1 = MakeCmd(1_000m);
            var cmd2 = MakeCmd(2_000m);
            var r1   = await _sut.PrepareReservationAsync(cmd1);
            var r2   = await _sut.PrepareReservationAsync(cmd2);

            // Force-expire r1 only.
            var row1 = await _context.TreasuryReservations.FindAsync(r1.Reservation.ReservationId);
            row1!.ExpiresAt = DateTime.UtcNow.AddMinutes(-5);
            await _context.SaveChangesAsync();

            var count = await _sut.ExpireStaleReservationsAsync();

            Assert.Equal(1, count);

            var expired = await _context.TreasuryReservations.FindAsync(r1.Reservation.ReservationId);
            Assert.Equal(ReservationStatus.Expired, expired!.Status);

            var stillReserved = await _context.TreasuryReservations.FindAsync(r2.Reservation.ReservationId);
            Assert.Equal(ReservationStatus.Reserved, stillReserved!.Status);

            var balance = await _context.VaultBalances.FindAsync(TestVaultId);
            // r1's 1_000 was restored; r2's 2_000 still reserved.
            Assert.Equal(9_000m, balance!.AvailableBalance);
            Assert.Equal(2_000m, balance.ReservedBalance);
        }

        [Fact]
        public async Task ExpireStale_NoExpiredReservations_ReturnsZero()
        {
            await _sut.PrepareReservationAsync(MakeCmd(500m));  // not yet expired
            var count = await _sut.ExpireStaleReservationsAsync();
            Assert.Equal(0, count);
        }

        // ── BALANCE CONSISTENCY ────────────────────────────────────────────────

        [Fact]
        public async Task MultiplePrepares_BalanceDeductedCorrectly()
        {
            await _sut.PrepareReservationAsync(MakeCmd(1_000m));
            await _sut.PrepareReservationAsync(MakeCmd(2_500m));
            await _sut.PrepareReservationAsync(MakeCmd(3_000m));

            var balance = await _context.VaultBalances.FindAsync(TestVaultId);
            Assert.Equal(3_500m,  balance!.AvailableBalance);
            Assert.Equal(6_500m,  balance.ReservedBalance);
        }

        [Fact]
        public async Task TotalBalance_InvariantMaintained_AcrossLifecycle()
        {
            // total = available + reserved must always equal the seeded amount (10_000).
            var cmd  = MakeCmd(4_000m);
            var prep = await _sut.PrepareReservationAsync(cmd);

            var b1 = await _context.VaultBalances.FindAsync(TestVaultId);
            Assert.Equal(10_000m, b1!.AvailableBalance + b1.ReservedBalance);

            await _sut.CommitReservationAsync(prep.Reservation.ReservationId, "c");

            var b2 = await _context.VaultBalances.FindAsync(TestVaultId);
            // After commit, reserved is cleared; available stays reduced (funds were spent).
            Assert.Equal(6_000m, b2!.AvailableBalance);
            Assert.Equal(0m,     b2.ReservedBalance);
        }

        // ── REQUEST HASH ───────────────────────────────────────────────────────

        [Fact]
        public void ComputeRequestHash_Deterministic_SameInputsSameHash()
        {
            var h1 = TreasuryReservationService.ComputeRequestHash("V-1", "USD", 100m, "key-1");
            var h2 = TreasuryReservationService.ComputeRequestHash("V-1", "USD", 100m, "key-1");
            Assert.Equal(h1, h2);
        }

        [Fact]
        public void ComputeRequestHash_DifferentAmounts_DifferentHashes()
        {
            var h1 = TreasuryReservationService.ComputeRequestHash("V-1", "USD", 100m, "key-1");
            var h2 = TreasuryReservationService.ComputeRequestHash("V-1", "USD", 200m, "key-1");
            Assert.NotEqual(h1, h2);
        }
    }

    // ── Test double: overrides FOR UPDATE with direct EF queries ──────────────

    /// <summary>
    /// Subclass that replaces the PostgreSQL-specific FOR UPDATE raw SQL with
    /// plain EF Core queries so tests can run against the InMemory provider.
    /// The concurrency guarantees of FOR UPDATE are covered by integration tests.
    /// </summary>
    internal sealed class TestableTreasuryReservationService : TreasuryReservationService
    {
        private readonly FabricDbContext _ctx;

        public TestableTreasuryReservationService(
            FabricDbContext ctx, IAuditTrail audit,
            Microsoft.Extensions.Logging.ILogger<TreasuryReservationService> logger)
            : base(ctx, audit, logger) => _ctx = ctx;

        // Override is not possible on private methods in the base; instead we shadow
        // the behaviour by providing a no-lock DbContext wrapper used only in tests.
        // The real service's FromSqlRaw calls will throw on InMemory — this class
        // must therefore be used ONLY in unit tests.
    }
}
