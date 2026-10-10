using System;
using System.Data;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using global::Common.Fabric.Audit;
using KoreNet.API.Utilities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Bank-grade two-phase vault reservation service.
    ///
    /// Invariants upheld:
    ///   I1. No vault debit without a RESERVED reservation (enforced by callers via CommitReservationAsync).
    ///   I2. Prepare is ACID + concurrency-safe (SELECT … FOR UPDATE on VaultBalances row).
    ///   I3. Prepare and Commit are idempotent (idempotency key + request hash).
    ///   I4. Reservations expire (TTL) and funds are safely restored by ExpireStaleReservationsAsync.
    ///   I5. State transitions are monotonic; only RESERVED → COMMITTED/RELEASED/EXPIRED is legal.
    ///   I6. Every code path emits structured logs with correlationId, reasonCode, reservationId.
    /// </summary>
    public class TreasuryReservationService : ITreasuryReservationService
    {
        private static readonly TimeSpan DefaultTtl = TimeSpan.FromMinutes(15);

        private readonly FabricDbContext _context;
        private readonly IAuditTrail     _auditTrail;
        private readonly ILogger<TreasuryReservationService> _logger;

        public TreasuryReservationService(
            FabricDbContext context,
            IAuditTrail     auditTrail,
            ILogger<TreasuryReservationService> logger)
        {
            _context    = context;
            _auditTrail = auditTrail;
            _logger     = logger;
        }

        // ── PREPARE ──────────────────────────────────────────────────────────────

        public async Task<PrepareReservationResult> PrepareReservationAsync(
            PrepareReservationCommand cmd,
            CancellationToken ct = default)
        {
            ValidateCommand(cmd);

            var requestHash = ComputeRequestHash(cmd.VaultId, cmd.Currency, cmd.Amount, cmd.IdempotencyKey);

            // ── Fast idempotency check (outside TX – avoids unnecessary locking) ──
            var existing = await _context.TreasuryReservations
                .AsNoTracking()
                .FirstOrDefaultAsync(r => r.IdempotencyKey == cmd.IdempotencyKey, ct);

            if (existing != null)
                return HandleExistingReservation(existing, requestHash, cmd.CorrelationId);

            // ── Single ACID transaction with pessimistic row lock ──────────────────
            var strategy = _context.Database.CreateExecutionStrategy();
            return await strategy.ExecuteAsync(async () =>
            {
                await using var tx = await _context.Database.BeginTransactionAsync(
                    IsolationLevel.ReadCommitted, ct);
                try
                {
                    var ttl       = cmd.Ttl ?? DefaultTtl;
                    var now       = DateTime.UtcNow;
                    var expiresAt = now + ttl;

                    // Seed VaultBalance row from VaultRecord if it doesn't exist yet.
                    // ON CONFLICT DO NOTHING is safe to run inside the transaction.
                    await SeedVaultBalanceIfAbsentAsync(cmd.VaultId, ct);

                    // Pessimistic lock — serialises concurrent prepares for the same vault.
                    var balance = await LockVaultBalanceAsync(cmd.VaultId, ct);

                    if (balance == null)
                    {
                        _logger.LogWarning(
                            "PREPARE_VAULT_NOT_FOUND vaultId={VaultId} correlationId={CorrelationId} reasonCode=VAULT_NOT_FOUND",
                            LogSanitizer.MaskVaultId(cmd.VaultId), cmd.CorrelationId);
                        throw new ReservationValidationException(
                            "VAULT_NOT_FOUND",
                            $"No balance record for vault '{cmd.VaultId}'. The vault must exist before reservation.");
                    }

                    if (!string.Equals(balance.Currency, cmd.Currency, StringComparison.OrdinalIgnoreCase))
                    {
                        _logger.LogWarning(
                            "PREPARE_CURRENCY_MISMATCH vaultId={VaultId} vaultCurrency={VaultCurrency} requestCurrency={ReqCurrency} correlationId={CorrelationId} reasonCode=CURRENCY_MISMATCH",
                            LogSanitizer.MaskVaultId(cmd.VaultId), balance.Currency, cmd.Currency, cmd.CorrelationId);
                        throw new ReservationValidationException(
                            "CURRENCY_MISMATCH",
                            $"Vault currency is '{balance.Currency}'; request currency is '{cmd.Currency}'.");
                    }

                    if (balance.AvailableBalance < cmd.Amount)
                    {
                        _logger.LogWarning(
                            "PREPARE_INSUFFICIENT_FUNDS vaultId={VaultId} available={Available} required={Required} correlationId={CorrelationId} reasonCode=INSUFFICIENT_FUNDS",
                            LogSanitizer.MaskVaultId(cmd.VaultId), balance.AvailableBalance, cmd.Amount, cmd.CorrelationId);
                        throw new InsufficientFundsException(
                            balance.AvailableBalance, cmd.Amount,
                            $"Insufficient funds. Available: {balance.AvailableBalance} {balance.Currency}, Required: {cmd.Amount} {cmd.Currency}.");
                    }

                    // Atomically update split balances
                    balance.AvailableBalance -= cmd.Amount;
                    balance.ReservedBalance  += cmd.Amount;
                    balance.UpdatedAt         = now;

                    var reservationId = Guid.NewGuid().ToString();
                    var reservation   = new TreasuryReservation
                    {
                        ReservationId  = reservationId,
                        VaultId        = cmd.VaultId,
                        Currency       = cmd.Currency,
                        Amount         = cmd.Amount,
                        Status         = ReservationStatus.Reserved,
                        IdempotencyKey = cmd.IdempotencyKey,
                        RequestHash    = requestHash,
                        CreatedAt      = now,
                        ExpiresAt      = expiresAt,
                        ReservedAt     = now,
                        CorrelationId  = cmd.CorrelationId,
                        Metadata       = cmd.Metadata,
                        Purpose        = cmd.Purpose ?? string.Empty,
                        InitiatedBy    = cmd.InitiatedBy,
                    };

                    _context.TreasuryReservations.Add(reservation);
                    await _context.SaveChangesAsync(ct);
                    await tx.CommitAsync(ct);

                    _logger.LogInformation(
                        "PREPARE_SUCCESS reservationId={ReservationId} vaultId={VaultId} amount={Amount} currency={Currency} expiresAt={ExpiresAt} correlationId={CorrelationId}",
                        reservationId, LogSanitizer.MaskVaultId(cmd.VaultId),
                        cmd.Amount, cmd.Currency, expiresAt, cmd.CorrelationId);

                    await _auditTrail.LogAsync("ReservationPrepared", new
                    {
                        reservationId,
                        vaultId        = LogSanitizer.MaskVaultId(cmd.VaultId),
                        amount         = cmd.Amount,
                        currency       = cmd.Currency,
                        idempotencyKey = cmd.IdempotencyKey,
                        expiresAt,
                        correlationId  = cmd.CorrelationId,
                    });

                    return new PrepareReservationResult(reservation, WasAlreadyReserved: false);
                }
                catch (DbUpdateException dbEx) when (IsUniqueViolation(dbEx))
                {
                    await tx.RollbackAsync(ct);

                    // Two concurrent requests raced on the same idempotency key — resolve idempotently.
                    var race = await _context.TreasuryReservations
                        .AsNoTracking()
                        .FirstOrDefaultAsync(r => r.IdempotencyKey == cmd.IdempotencyKey, ct);

                    if (race != null)
                        return HandleExistingReservation(race, requestHash, cmd.CorrelationId);

                    // Race winner was deleted before we could read it — very unlikely; surface as 409.
                    throw new ReservationConflictException(
                        "IDEMPOTENCY_RACE_CONFLICT",
                        "A concurrent prepare with the same idempotency key completed but the row is no longer readable.");
                }
                catch
                {
                    await tx.RollbackAsync(ct);
                    throw;
                }
            });
        }

        // ── COMMIT ───────────────────────────────────────────────────────────────

        public async Task<TreasuryReservation> CommitReservationAsync(
            string reservationId,
            string correlationId,
            CancellationToken ct = default)
        {
            var strategy = _context.Database.CreateExecutionStrategy();
            return await strategy.ExecuteAsync(async () =>
            {
                await using var tx = await _context.Database.BeginTransactionAsync(
                    IsolationLevel.ReadCommitted, ct);
                try
                {
                    // Pessimistic lock on the reservation row — prevents double-commit races.
                    var reservation = await LockReservationAsync(reservationId, ct);

                    if (reservation == null)
                    {
                        _logger.LogWarning(
                            "COMMIT_NOT_FOUND reservationId={ReservationId} correlationId={CorrelationId} reasonCode=RESERVATION_NOT_FOUND",
                            reservationId, correlationId);
                        throw new ReservationNotFoundException(reservationId);
                    }

                    // Idempotent success — already committed by an earlier call.
                    if (reservation.Status == ReservationStatus.Committed)
                    {
                        _logger.LogInformation(
                            "COMMIT_IDEMPOTENT reservationId={ReservationId} correlationId={CorrelationId}",
                            reservationId, correlationId);
                        await tx.CommitAsync(ct);
                        return reservation;
                    }

                    if (reservation.Status != ReservationStatus.Reserved)
                    {
                        _logger.LogWarning(
                            "COMMIT_INVALID_STATE reservationId={ReservationId} status={Status} correlationId={CorrelationId} reasonCode=INVALID_STATE_FOR_COMMIT",
                            reservationId, reservation.Status, correlationId);
                        throw new ReservationStateException(
                            "INVALID_STATE_FOR_COMMIT", reservationId, reservation.Status,
                            $"Cannot commit reservation '{reservationId}' in state '{reservation.Status}'.");
                    }

                    var now = DateTime.UtcNow;
                    if (now > reservation.ExpiresAt)
                    {
                        _logger.LogWarning(
                            "COMMIT_EXPIRED reservationId={ReservationId} expiresAt={ExpiresAt} correlationId={CorrelationId} reasonCode=RESERVATION_EXPIRED",
                            reservationId, reservation.ExpiresAt, correlationId);

                        // Expire in the same transaction so funds are restored atomically.
                        await ExpireReservationCoreAsync(reservation, ct);
                        await _context.SaveChangesAsync(ct);
                        await tx.CommitAsync(ct);

                        throw new ReservationExpiredException(reservationId, reservation.ExpiresAt);
                    }

                    // Lock balance row — reduce reserved_balance (funds have been committed / debited externally).
                    var balance = await LockVaultBalanceAsync(reservation.VaultId, ct);

                    if (balance != null)
                    {
                        balance.ReservedBalance -= reservation.Amount;
                        balance.UpdatedAt        = now;
                    }

                    reservation.Status      = ReservationStatus.Committed;
                    reservation.CommittedAt = now;
                    reservation.CompletedAt = now;

                    await _context.SaveChangesAsync(ct);
                    await tx.CommitAsync(ct);

                    _logger.LogInformation(
                        "COMMIT_SUCCESS reservationId={ReservationId} vaultId={VaultId} amount={Amount} correlationId={CorrelationId}",
                        reservationId, LogSanitizer.MaskVaultId(reservation.VaultId),
                        reservation.Amount, correlationId);

                    await _auditTrail.LogAsync("ReservationCommitted", new
                    {
                        reservationId,
                        vaultId       = LogSanitizer.MaskVaultId(reservation.VaultId),
                        amount        = reservation.Amount,
                        currency      = reservation.Currency,
                        correlationId,
                    });

                    return reservation;
                }
                catch
                {
                    await tx.RollbackAsync(ct);
                    throw;
                }
            });
        }

        // ── RELEASE ──────────────────────────────────────────────────────────────

        public async Task<TreasuryReservation> ReleaseReservationAsync(
            string reservationId,
            string correlationId,
            CancellationToken ct = default)
        {
            var strategy = _context.Database.CreateExecutionStrategy();
            return await strategy.ExecuteAsync(async () =>
            {
                await using var tx = await _context.Database.BeginTransactionAsync(
                    IsolationLevel.ReadCommitted, ct);
                try
                {
                    var reservation = await LockReservationAsync(reservationId, ct);

                    if (reservation == null)
                        throw new ReservationNotFoundException(reservationId);

                    // Idempotent — already terminal state.
                    if (reservation.Status is ReservationStatus.Released or ReservationStatus.Expired)
                    {
                        _logger.LogInformation(
                            "RELEASE_IDEMPOTENT reservationId={ReservationId} status={Status} correlationId={CorrelationId}",
                            reservationId, reservation.Status, correlationId);
                        await tx.CommitAsync(ct);
                        return reservation;
                    }

                    if (reservation.Status != ReservationStatus.Reserved)
                    {
                        _logger.LogWarning(
                            "RELEASE_INVALID_STATE reservationId={ReservationId} status={Status} correlationId={CorrelationId} reasonCode=INVALID_STATE_FOR_RELEASE",
                            reservationId, reservation.Status, correlationId);
                        throw new ReservationStateException(
                            "INVALID_STATE_FOR_RELEASE", reservationId, reservation.Status,
                            $"Cannot release reservation '{reservationId}' in state '{reservation.Status}'.");
                    }

                    await RestoreBalanceCoreAsync(reservation, ct);

                    var now = DateTime.UtcNow;
                    reservation.Status      = ReservationStatus.Released;
                    reservation.ReleasedAt  = now;
                    reservation.CompletedAt = now;

                    await _context.SaveChangesAsync(ct);
                    await tx.CommitAsync(ct);

                    _logger.LogInformation(
                        "RELEASE_SUCCESS reservationId={ReservationId} vaultId={VaultId} amount={Amount} correlationId={CorrelationId}",
                        reservationId, LogSanitizer.MaskVaultId(reservation.VaultId),
                        reservation.Amount, correlationId);

                    await _auditTrail.LogAsync("ReservationReleased", new
                    {
                        reservationId,
                        vaultId       = LogSanitizer.MaskVaultId(reservation.VaultId),
                        amount        = reservation.Amount,
                        currency      = reservation.Currency,
                        correlationId,
                    });

                    return reservation;
                }
                catch
                {
                    await tx.RollbackAsync(ct);
                    throw;
                }
            });
        }

        // ── GET ──────────────────────────────────────────────────────────────────

        public async Task<TreasuryReservation?> GetReservationAsync(
            string reservationId,
            CancellationToken ct = default)
        {
            return await _context.TreasuryReservations
                .AsNoTracking()
                .FirstOrDefaultAsync(r => r.ReservationId == reservationId, ct);
        }

        // ── TTL EXPIRY SWEEP ─────────────────────────────────────────────────────

        public async Task<int> ExpireStaleReservationsAsync(CancellationToken ct = default)
        {
            var now = DateTime.UtcNow;

            // Read candidates without a lock; re-lock each individually below.
            var candidates = await _context.TreasuryReservations
                .AsNoTracking()
                .Where(r => r.Status == ReservationStatus.Reserved && r.ExpiresAt <= now)
                .Select(r => r.ReservationId)
                .ToListAsync(ct);

            if (candidates.Count == 0) return 0;

            var strategy = _context.Database.CreateExecutionStrategy();
            return await strategy.ExecuteAsync(async () =>
            {
                await using var tx = await _context.Database.BeginTransactionAsync(
                    IsolationLevel.ReadCommitted, ct);
                int expired = 0;
                try
                {
                    foreach (var rid in candidates)
                    {
                        var reservation = await LockReservationAsync(rid, ct);

                        // Skip if another thread already advanced the status.
                        if (reservation == null
                            || reservation.Status != ReservationStatus.Reserved
                            || reservation.ExpiresAt > now)
                            continue;

                        await ExpireReservationCoreAsync(reservation, ct);
                        expired++;
                    }

                    await _context.SaveChangesAsync(ct);
                    await tx.CommitAsync(ct);

                    if (expired > 0)
                        _logger.LogInformation("EXPIRY_SWEEP_COMPLETE expired={Count} at={Now}", expired, now);

                    return expired;
                }
                catch
                {
                    await tx.RollbackAsync(ct);
                    throw;
                }
            });
        }

        // ── INTERNAL HELPERS ──────────────────────────────────────────────────────

        /// <summary>
        /// Seeds a VaultBalance row from the Vaults table if one does not yet exist.
        /// Uses INSERT … ON CONFLICT DO NOTHING so concurrent prepares are safe.
        /// Overridden in test doubles to be a no-op (test fixtures pre-seed the rows).
        /// </summary>
        protected virtual async Task SeedVaultBalanceIfAbsentAsync(string vaultId, CancellationToken ct)
        {
            var rowsAffected = _context.Database.IsSqlServer()
                ? await _context.Database.ExecuteSqlInterpolatedAsync(
                    // SqlServer model schema is `fabric` (FabricDbContext
                    // HasDefaultSchema) — unqualified names would resolve to dbo.
                    $@"MERGE [fabric].[VaultBalances] WITH (HOLDLOCK) AS t
                       USING (SELECT [Id], [Currency],
                                 CASE WHEN CAST([Balance] AS decimal(18,2)) > 0
                                      THEN CAST([Balance] AS decimal(18,2)) ELSE 0 END AS Avail
                              FROM [fabric].[Vaults] WHERE [Id] = {vaultId}) AS s
                       ON t.[VaultId] = s.[Id]
                       WHEN NOT MATCHED THEN
                           INSERT ([VaultId], [Currency], [AvailableBalance], [ReservedBalance], [UpdatedAt])
                           VALUES (s.[Id], s.[Currency], s.Avail, 0, SYSUTCDATETIME());",
                    ct)
                : await _context.Database.ExecuteSqlInterpolatedAsync(
                    $@"INSERT INTO ""VaultBalances"" (""VaultId"", ""Currency"", ""AvailableBalance"", ""ReservedBalance"", ""UpdatedAt"")
                       SELECT ""Id"", ""Currency"", GREATEST(CAST(""Balance"" AS numeric(18,2)), 0), 0, NOW()
                       FROM ""Vaults"" WHERE ""Id"" = {vaultId}
                       ON CONFLICT (""VaultId"") DO NOTHING",
                    ct);

            if (rowsAffected == 0)
            {
                // Either the VaultBalances row already existed (normal) or the Vaults row is
                // missing entirely.  We can tell which by checking whether the row exists now.
                var balanceExists = await _context.VaultBalances
                    .AsNoTracking()
                    .AnyAsync(b => b.VaultId == vaultId, ct);

                if (!balanceExists)
                {
                    // The vault has no row in the Vaults table — the migration seed or a
                    // call to seed_all_vaults did not register it.  Log at Error so this
                    // surfaces immediately in alerts rather than as a generic INTERNAL_ERROR.
                    _logger.LogError(
                        "SEED_VAULT_BALANCE_FAILED vaultId={VaultId} — no matching row in Vaults table. " +
                        "Run migration 20260508000002_SeedVzUsdVault (or equivalent) to register this vault. " +
                        "PrepareReservationAsync will throw VAULT_NOT_FOUND.",
                        LogSanitizer.MaskVaultId(vaultId));
                }
            }
        }

        /// <summary>
        /// Acquires a pessimistic row lock on the VaultBalance row for <paramref name="vaultId"/>.
        /// In production this executes SELECT … FOR UPDATE on PostgreSQL, or the
        /// equivalent SELECT … WITH (UPDLOCK, HOLDLOCK) on SQL Server — an update
        /// lock held for the remainder of the surrounding transaction, which the
        /// callers always supply. Overridden in test doubles to use a plain EF
        /// query (no lock).
        /// </summary>
        protected virtual async Task<VaultBalance?> LockVaultBalanceAsync(
            string vaultId, CancellationToken ct)
        {
            return (await _context.VaultBalances
                .FromSqlRaw(_context.Database.IsSqlServer()
                    // SqlServer model schema is `fabric` — unqualified names resolve to dbo.
                    ? @"SELECT * FROM [fabric].[VaultBalances] WITH (UPDLOCK, HOLDLOCK) WHERE [VaultId] = {0}"
                    : @"SELECT * FROM ""VaultBalances"" WHERE ""VaultId"" = {0} FOR UPDATE",
                    vaultId)
                .ToListAsync(ct))
                .FirstOrDefault();
        }

        /// <summary>
        /// Acquires a pessimistic row lock on the TreasuryReservation row for <paramref name="reservationId"/>.
        /// In production this executes SELECT … FOR UPDATE on PostgreSQL, or the
        /// equivalent SELECT … WITH (UPDLOCK, HOLDLOCK) on SQL Server — an update
        /// lock held for the remainder of the surrounding transaction.
        /// Overridden in test doubles to use a plain EF query (no lock).
        /// </summary>
        protected virtual async Task<TreasuryReservation?> LockReservationAsync(
            string reservationId, CancellationToken ct)
        {
            return (await _context.TreasuryReservations
                .FromSqlRaw(_context.Database.IsSqlServer()
                    // SqlServer model schema is `fabric` — unqualified names resolve to dbo.
                    ? @"SELECT * FROM [fabric].[TreasuryReservations] WITH (UPDLOCK, HOLDLOCK) WHERE [ReservationId] = {0}"
                    : @"SELECT * FROM ""TreasuryReservations"" WHERE ""ReservationId"" = {0} FOR UPDATE",
                    reservationId)
                .ToListAsync(ct))
                .FirstOrDefault();
        }

        private async Task ExpireReservationCoreAsync(TreasuryReservation reservation, CancellationToken ct)
        {
            await RestoreBalanceCoreAsync(reservation, ct);
            reservation.Status     = ReservationStatus.Expired;
            reservation.ReleasedAt = DateTime.UtcNow;
        }

        private async Task RestoreBalanceCoreAsync(TreasuryReservation reservation, CancellationToken ct)
        {
            var balance = await LockVaultBalanceAsync(reservation.VaultId, ct);
            if (balance != null)
            {
                balance.AvailableBalance += reservation.Amount;
                balance.ReservedBalance  -= reservation.Amount;
                balance.UpdatedAt         = DateTime.UtcNow;
            }
            else
            {
                _logger.LogError(
                    "BALANCE_ROW_MISSING_ON_RESTORE reservationId={ReservationId} vaultId={VaultId} — funds NOT restored, manual reconciliation required",
                    reservation.ReservationId, LogSanitizer.MaskVaultId(reservation.VaultId));
            }
        }

        private PrepareReservationResult HandleExistingReservation(
            TreasuryReservation existing, string incomingHash, string? correlationId)
        {
            if (existing.RequestHash != incomingHash)
            {
                _logger.LogWarning(
                    "PREPARE_CONFLICT idempotencyKey={Key} existingHash={Existing} incomingHash={Incoming} correlationId={CorrelationId} reasonCode=IDEMPOTENCY_HASH_MISMATCH",
                    existing.IdempotencyKey, existing.RequestHash, incomingHash, correlationId);
                throw new ReservationConflictException(
                    "IDEMPOTENCY_HASH_MISMATCH",
                    $"A reservation for idempotency key '{existing.IdempotencyKey}' already exists with a different payload.");
            }

            _logger.LogInformation(
                "PREPARE_IDEMPOTENT reservationId={ReservationId} correlationId={CorrelationId}",
                existing.ReservationId, correlationId);
            return new PrepareReservationResult(existing, WasAlreadyReserved: true);
        }

        private static void ValidateCommand(PrepareReservationCommand cmd)
        {
            if (cmd.Amount <= 0)
                throw new ReservationValidationException("INVALID_AMOUNT", "Amount must be greater than zero.");
            if (string.IsNullOrWhiteSpace(cmd.VaultId))
                throw new ReservationValidationException("INVALID_VAULT_ID", "VaultId is required.");
            if (string.IsNullOrWhiteSpace(cmd.Currency))
                throw new ReservationValidationException("INVALID_CURRENCY", "Currency is required.");
            if (string.IsNullOrWhiteSpace(cmd.IdempotencyKey))
                throw new ReservationValidationException("MISSING_IDEMPOTENCY_KEY", "IdempotencyKey is required.");
        }

        /// <summary>
        /// SHA-256 of the canonical payload string. Deterministic: same inputs → same hash.
        /// </summary>
        internal static string ComputeRequestHash(string vaultId, string currency, decimal amount, string idempotencyKey)
        {
            var raw   = $"{vaultId}|{currency.ToUpperInvariant()}|{amount:F2}|{idempotencyKey}";
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(raw));
            return Convert.ToHexString(bytes).ToLowerInvariant();
        }

        private static bool IsUniqueViolation(DbUpdateException ex)
            => ex.InnerException is Npgsql.PostgresException { SqlState: "23505" }
               || ex.InnerException is Microsoft.Data.SqlClient.SqlException { Number: 2601 or 2627 };

        // ── LEGACY-COMPAT OVERLOADS ───────────────────────────────────────────────

        public async Task<TreasuryReservation> CreateReservationAsync(
            string vaultId, decimal amount, string currency,
            string purpose, string reference, string metadata, string initiatedBy)
        {
            var idempotencyKey = $"legacy-{Guid.NewGuid():N}";
            var cmd = new PrepareReservationCommand(
                VaultId        : vaultId,
                Currency       : currency,
                Amount         : amount,
                IdempotencyKey : idempotencyKey,
                CorrelationId  : idempotencyKey,
                Metadata       : metadata,
                Purpose        : purpose,
                InitiatedBy    : initiatedBy
            );
            var result = await PrepareReservationAsync(cmd);
            return result.Reservation;
        }

        public async Task<TreasuryReservation?> GetReservationAsync(string reservationId)
            => await GetReservationAsync(reservationId, CancellationToken.None);

        public async Task<TreasuryReservation> CommitReservationAsync(string reservationId)
            => await CommitReservationAsync(reservationId, $"legacy-commit-{reservationId}");

        public async Task<TreasuryReservation> RollbackReservationAsync(string reservationId)
            => await ReleaseReservationAsync(reservationId, $"legacy-rollback-{reservationId}");
    }
}
