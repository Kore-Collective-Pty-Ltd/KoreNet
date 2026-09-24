using Fabric.Data.Data.Models;
using System;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    // ── Command / Result records ─────────────────────────────────────────────────

    /// <summary>
    /// Immutable input for PrepareReservationAsync.
    /// The server derives RequestHash from (VaultId|Currency|Amount|IdempotencyKey).
    /// </summary>
    public sealed record PrepareReservationCommand(
        string    VaultId,
        string    Currency,
        decimal   Amount,
        string    IdempotencyKey,
        TimeSpan? Ttl           = null,
        string?   CorrelationId = null,
        string?   Metadata      = null,
        string?   Purpose       = null,
        string?   InitiatedBy   = null
    );

    public sealed record PrepareReservationResult(
        TreasuryReservation Reservation,
        bool                WasAlreadyReserved
    );

    // ── Service interface ────────────────────────────────────────────────────────

    public interface ITreasuryReservationService
    {
        // ── New two-phase reservation API ────────────────────────────────────────

        /// <summary>
        /// Phase 1: Lock funds.
        /// ACID + concurrency-safe via SELECT … FOR UPDATE.
        /// Idempotent on (IdempotencyKey, RequestHash).
        /// Returns 200 with existing reservation if the exact same key+hash has already been prepared.
        /// Throws <see cref="ReservationConflictException"/> on key re-use with different payload.
        /// Throws <see cref="InsufficientFundsException"/> when available balance is too low.
        /// </summary>
        Task<PrepareReservationResult> PrepareReservationAsync(
            PrepareReservationCommand cmd,
            CancellationToken ct = default);

        /// <summary>
        /// Phase 2: Finalise the reservation (funds move from reserved → committed).
        /// Idempotent: returns 200 if already COMMITTED.
        /// Throws <see cref="ReservationStateException"/> if status ≠ RESERVED.
        /// Throws <see cref="ReservationExpiredException"/> if TTL has elapsed.
        /// </summary>
        Task<TreasuryReservation> CommitReservationAsync(
            string reservationId,
            string correlationId,
            CancellationToken ct = default);

        /// <summary>
        /// Release a RESERVED reservation and restore funds to available balance.
        /// Idempotent: returns 200 if already RELEASED or EXPIRED.
        /// Throws <see cref="ReservationStateException"/> if status is COMMITTED.
        /// </summary>
        Task<TreasuryReservation> ReleaseReservationAsync(
            string reservationId,
            string correlationId,
            CancellationToken ct = default);

        /// <summary>Read-only lookup. Returns null when not found.</summary>
        Task<TreasuryReservation?> GetReservationAsync(
            string reservationId,
            CancellationToken ct = default);

        /// <summary>
        /// Sweep: finds all RESERVED reservations whose ExpiresAt ≤ now, transitions them
        /// to EXPIRED, and restores their amounts to AvailableBalance.
        /// Safe to run from a background job; row-locks each reservation before mutating.
        /// </summary>
        Task<int> ExpireStaleReservationsAsync(CancellationToken ct = default);

        // ── Legacy-compat overloads (kept for callers not yet migrated) ──────────

        Task<TreasuryReservation> CreateReservationAsync(
            string vaultId, decimal amount, string currency,
            string purpose, string reference, string metadata, string initiatedBy);

        Task<TreasuryReservation?> GetReservationAsync(string reservationId);

        Task<TreasuryReservation> CommitReservationAsync(string reservationId);

        Task<TreasuryReservation> RollbackReservationAsync(string reservationId);
    }
}
