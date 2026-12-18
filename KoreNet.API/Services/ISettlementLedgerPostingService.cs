using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Result of a settlement funding/posting step.
    /// </summary>
    public sealed record DispatchFundingResult(
        bool Success,
        bool Retryable,
        string? Error,
        string? ReservationId,
        bool AlreadyCommitted = false);

    /// <summary>
    /// Settlement ledger posting service — DEFECT-20261027 root-cause fix.
    ///
    /// The UNIVERSAL_SETTLEMENT rail previously flipped status flags only: no
    /// reservation, no vault debit, no ledger.ledger_entries rows, no
    /// ledger_finality.transactions rows, no nostro legs. This service owns the
    /// money-side postings for that rail, applied as a fixed lifecycle:
    ///
    ///   1. RESERVE    — <see cref="EnsureDispatchReservationAsync"/> locks the
    ///                   source funds (caller-supplied reservation or an
    ///                   idempotent rail-created reservation) before the payment
    ///                   instruction is minted.
    ///   2. DEBIT      — <see cref="CommitDispatchFundingAsync"/> commits the
    ///                   reservation (funds leave the vault) and posts the
    ///                   in-transit double-entry pair plus the nostro leg.
    ///   3. SETTLE     — <see cref="PostSettlementLegsAsync"/> on bank
    ///                   CREDIT_EVIDENCE closes the in-transit position.
    ///   4. REVERSE    — <see cref="PostReversalLegsAsync"/> on rejection,
    ///                   settlement timeout or dispatch DLQ restores the vault
    ///                   and closes the nostro leg. Never fires once settlement
    ///                   legs exist.
    ///
    /// Ledger entries are append-only and idempotent on deterministic
    /// entry_id values (LE-{instructionId}-{leg}), so dispatch retries can
    /// never double-post.
    /// </summary>
    public interface ISettlementLedgerPostingService
    {
        /// <summary>
        /// Phase 1 — ensure funds are reserved for this transfer's dispatch.
        /// Uses the caller-supplied <see cref="TreasuryTransfer.ReservationId"/>
        /// when present, otherwise prepares a rail-owned reservation keyed
        /// USETLE-DISPATCH:{transferId}. Idempotent across dispatch retries.
        /// </summary>
        Task<DispatchFundingResult> EnsureDispatchReservationAsync(
            TreasuryTransfer transfer,
            CancellationToken ct = default);

        /// <summary>
        /// Phase 2 — commit the reservation (funds leave the vault) and post the
        /// DR nostro-in-transit / CR vault ledger pair plus the nostro_ledger
        /// leg (status IN_TRANSIT). Idempotent on instructionId.
        /// </summary>
        Task<DispatchFundingResult> CommitDispatchFundingAsync(
            TreasuryTransfer transfer,
            string reservationId,
            bool alreadyCommitted,
            string instructionId,
            string uetr,
            string creditorBic,
            CancellationToken ct = default);

        /// <summary>
        /// Mint a ledger_finality.transactions row (INITIATED) for this dispatch.
        /// Fail-soft: never throws, never blocks delivery.
        /// </summary>
        Task EnsureLedgerFinalityTransactionAsync(
            TreasuryTransfer transfer,
            string instructionId,
            string uetr,
            string creditorBic,
            string? koreId,
            CancellationToken ct = default);

        /// <summary>
        /// Bank POSTING_ACCEPTED anchored — transition the ledger_finality row
        /// INITIATED → ACKNOWLEDGED. Fail-soft.
        /// </summary>
        Task RecordPostingAcceptanceAsync(
            TreasuryTransfer transfer,
            string? koreId,
            string? uetr,
            string? nodeId,
            string? bankId,
            CancellationToken ct = default);

        /// <summary>
        /// Bank CREDIT_EVIDENCE — close the in-transit position:
        /// CR nostro-in-transit / DR payments-out, mark the nostro leg SETTLED,
        /// transition ledger_finality → SETTLED. No-op (with warning) when no
        /// dispatch legs exist. Fail-soft on finality only — ledger legs throw.
        /// </summary>
        Task PostSettlementLegsAsync(
            TreasuryTransfer transfer,
            string? koreId,
            string? uetr,
            string? bankReference,
            string? upstreamDigest,
            CancellationToken ct = default);

        /// <summary>
        /// Rejection / settlement timeout / dispatch DLQ — reverse the funding:
        /// restore the vault balance (or release a still-RESERVED reservation),
        /// post the reversal pair, close the nostro leg REVERSED, transition
        /// ledger_finality → REJECTED/FAILED (RETURNED when already SETTLED).
        /// No-op when settlement legs already exist or nothing was ever posted.
        /// </summary>
        Task PostReversalLegsAsync(
            TreasuryTransfer transfer,
            string reason,
            bool rejected,
            CancellationToken ct = default);
    }
}
