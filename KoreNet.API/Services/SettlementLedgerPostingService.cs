using System;
using System.Collections.Generic;
using System.Data;
using System.Data.Common;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Gates;
using global::Common.Fabric.Audit;
using KoreNet.API.Utilities;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Models;
using Sentinel.LedgerFinality.Services;

namespace KoreNet.API.Services
{
    /// <summary>
    /// See <see cref="ISettlementLedgerPostingService"/>. Money-side postings for the
    /// UNIVERSAL_SETTLEMENT rail: reservation → vault debit + in-transit nostro
    /// legs → settlement legs on bank CREDIT_EVIDENCE → reversal on rejection,
    /// timeout or dispatch DLQ.
    ///
    /// Raw-ADO posting steps are <c>protected virtual</c> (repo convention — same
    /// seam TreasuryReservationService uses) so unit tests can substitute the SQL
    /// layer while the lifecycle decision logic stays under test.
    /// </summary>
    public class SettlementLedgerPostingService : ISettlementLedgerPostingService
    {
        /// <summary>Idempotency-key prefix for rail-created reservations.</summary>
        public const string AutoReservationPrefix = "USETLE-DISPATCH:";

        private const string NostroRegion = "GLOBAL";
        private const string PaymentsOutAccountPrefix = "LEDGER-PAYMENTS-OUT-";

        private readonly FabricDbContext _context;
        private readonly ITreasuryReservationService _reservations;
        private readonly ILedgerStateMachineService _ledgerFinality;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<SettlementLedgerPostingService> _logger;

        public SettlementLedgerPostingService(
            FabricDbContext context,
            ITreasuryReservationService reservations,
            ILedgerStateMachineService ledgerFinality,
            IAuditTrail auditTrail,
            ILogger<SettlementLedgerPostingService> logger)
        {
            _context = context;
            _reservations = reservations;
            _ledgerFinality = ledgerFinality;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        // ── Phase 1: reserve ────────────────────────────────────────────────────

        public async Task<DispatchFundingResult> EnsureDispatchReservationAsync(
            TreasuryTransfer transfer, CancellationToken ct = default)
        {
            // Caller-supplied reservation (created via the reservations API at
            // transfer creation).
            if (!string.IsNullOrWhiteSpace(transfer.ReservationId))
            {
                var supplied = await _reservations.GetReservationAsync(transfer.ReservationId, ct);
                if (supplied is null)
                    return new DispatchFundingResult(false, false,
                        $"Reservation '{transfer.ReservationId}' bound to the transfer no longer exists; reconciliation required.", null);

                if (supplied.Status == ReservationStatus.Reserved)
                    return new DispatchFundingResult(true, true, null, supplied.ReservationId);
                if (supplied.Status == ReservationStatus.Committed)
                    return new DispatchFundingResult(true, true, null, supplied.ReservationId, AlreadyCommitted: true);

                // RELEASED/EXPIRED — funds were restored; fall through to a
                // rail-owned reservation rather than silently double-drawing on
                // a stale caller reference.
                _logger.LogWarning(
                    "Transfer {TransferId}: bound reservation {ReservationId} is {Status}; preparing a rail-owned reservation instead.",
                    transfer.TransferId, transfer.ReservationId, supplied.Status);
            }

            var prepared = await PrepareAutoReservationAsync(transfer, suffix: null, ct);
            if (!prepared.Success || prepared.ReservationId is null)
                return prepared;

            var preparedReservation = await _reservations.GetReservationAsync(prepared.ReservationId, ct);
            if (preparedReservation?.Status == ReservationStatus.Committed)
                return new DispatchFundingResult(true, true, null, prepared.ReservationId, AlreadyCommitted: true);
            if (preparedReservation?.Status == ReservationStatus.Reserved)
                return new DispatchFundingResult(true, true, null, prepared.ReservationId);

            // A terminal rail-owned row occupies the base key (expired between
            // dispatch attempts — TTL is short). Retry once under an attempt-
            // suffixed key; a second terminal result means something is racing
            // outside the lease and we surface it for the next attempt.
            if (preparedReservation?.Status is ReservationStatus.Expired or ReservationStatus.Released)
            {
                var retry = await PrepareAutoReservationAsync(
                    transfer, $":r{transfer.AttemptCount + 1}", ct);
                if (!retry.Success || retry.ReservationId is null)
                    return retry;
                var retryReservation = await _reservations.GetReservationAsync(retry.ReservationId, ct);
                if (retryReservation?.Status == ReservationStatus.Reserved)
                    return new DispatchFundingResult(true, true, null, retry.ReservationId);
                if (retryReservation?.Status == ReservationStatus.Committed)
                    return new DispatchFundingResult(true, true, null, retry.ReservationId, AlreadyCommitted: true);
            }

            return new DispatchFundingResult(false, true,
                $"Rail-owned reservation for transfer {transfer.TransferId} is not in a committable state; retry next attempt.", null);
        }

        private async Task<DispatchFundingResult> PrepareAutoReservationAsync(
            TreasuryTransfer transfer, string? suffix, CancellationToken ct)
        {
            try
            {
                var result = await _reservations.PrepareReservationAsync(
                    new PrepareReservationCommand(
                        VaultId: transfer.FromVaultId,
                        Currency: transfer.Currency.Trim().ToUpperInvariant(),
                        Amount: transfer.Amount,
                        IdempotencyKey: $"{AutoReservationPrefix}{transfer.TransferId}{suffix}",
                        CorrelationId: transfer.TransferId,
                        Purpose: "UNIVERSAL_SETTLEMENT_DISPATCH",
                        InitiatedBy: "UniversalSettlementRailProvider"), ct);

                return new DispatchFundingResult(true, true, null, result.Reservation.ReservationId);
            }
            catch (InsufficientFundsException ex)
            {
                // Liquidity shortfall is retryable — ops top-ups unblock the next attempt.
                _logger.LogWarning(
                    "Transfer {TransferId}: insufficient vault funds for dispatch (available={Available}, required={Required}).",
                    transfer.TransferId, ex.Available, ex.Required);
                return new DispatchFundingResult(false, true,
                    $"Insufficient vault funding: {ex.Message}", null);
            }
            catch (ReservationValidationException ex)
            {
                _logger.LogError(
                    "Transfer {TransferId}: reservation validation failed ({ReasonCode}): {Message}",
                    transfer.TransferId, ex.ReasonCode, ex.Message);
                return new DispatchFundingResult(false, false,
                    $"Reservation validation failed ({ex.ReasonCode}): {ex.Message}", null);
            }
            catch (VaultReservationException ex)
            {
                _logger.LogError(ex,
                    "Transfer {TransferId}: reservation prepare failed ({ReasonCode}).",
                    transfer.TransferId, ex.ReasonCode);
                return new DispatchFundingResult(false, true,
                    $"Reservation prepare failed ({ex.ReasonCode}): {ex.Message}", null);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Transfer {TransferId}: reservation prepare threw.", transfer.TransferId);
                return new DispatchFundingResult(false, true, $"Reservation prepare failed: {ex.Message}", null);
            }
        }

        // ── Phase 2: debit + in-transit legs ────────────────────────────────────

        public async Task<DispatchFundingResult> CommitDispatchFundingAsync(
            TreasuryTransfer transfer,
            string reservationId,
            bool alreadyCommitted,
            string instructionId,
            string uetr,
            string creditorBic,
            CancellationToken ct = default)
        {
            var effectiveReservationId = reservationId;
            var effectiveCommitted = alreadyCommitted;

            if (!effectiveCommitted)
            {
                try
                {
                    await _reservations.CommitReservationAsync(reservationId, transfer.TransferId, ct);
                    effectiveCommitted = true;
                }
                catch (VaultReservationException ex) when (
                    ex is ReservationExpiredException or ReservationStateException or ReservationNotFoundException)
                {
                    // The reservation bound to this dispatch died between prepare
                    // and commit. Prepare a fresh rail-owned reservation under an
                    // attempt-suffixed key and commit that instead.
                    _logger.LogWarning(
                        "Transfer {TransferId}: reservation {ReservationId} uncommittable ({ReasonCode}); preparing a fresh rail-owned reservation.",
                        transfer.TransferId, reservationId, ex.ReasonCode);

                    var retry = await PrepareAutoReservationAsync(
                        transfer, $":r{transfer.AttemptCount + 1}", ct);
                    if (!retry.Success || retry.ReservationId is null)
                        return retry.Success
                            ? new DispatchFundingResult(false, true, retry.Error ?? "Reservation re-prepare failed.", null)
                            : retry;

                    try
                    {
                        await _reservations.CommitReservationAsync(retry.ReservationId, transfer.TransferId, ct);
                        effectiveReservationId = retry.ReservationId;
                        effectiveCommitted = true;
                    }
                    catch (Exception retryEx)
                    {
                        _logger.LogError(retryEx,
                            "Transfer {TransferId}: re-prepared reservation {ReservationId} still uncommittable.",
                            transfer.TransferId, retry.ReservationId);
                        return new DispatchFundingResult(false, true,
                            $"Reservation commit failed after re-prepare: {retryEx.Message}", retry.ReservationId);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex,
                        "Transfer {TransferId}: reservation {ReservationId} commit threw.",
                        transfer.TransferId, reservationId);
                    return new DispatchFundingResult(false, true,
                        $"Reservation commit failed: {ex.Message}", reservationId);
                }
            }

            try
            {
                var amountCents = ToMinorUnits(transfer.Amount);
                await PostDispatchLegsAsync(
                    transfer, instructionId, uetr, creditorBic,
                    effectiveReservationId, amountCents, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Transfer {TransferId}: dispatch ledger posting failed after funding commit; retry will replay idempotently.",
                    transfer.TransferId);
                return new DispatchFundingResult(false, true,
                    $"Dispatch ledger posting failed: {ex.Message}", effectiveReservationId);
            }

            await _auditTrail.LogAsync("SettlementDispatchFunded", new
            {
                transferId = transfer.TransferId,
                instructionId,
                uetr,
                creditorBic,
                reservationId = effectiveReservationId,
                amount = transfer.Amount,
                currency = transfer.Currency,
                vaultId = LogSanitizer.MaskVaultId(transfer.FromVaultId)
            });

            return new DispatchFundingResult(true, true, null, effectiveReservationId, effectiveCommitted);
        }

        // ── ledger_finality.transactions ────────────────────────────────────────

        public async Task EnsureLedgerFinalityTransactionAsync(
            TreasuryTransfer transfer,
            string instructionId,
            string uetr,
            string creditorBic,
            string? koreId,
            CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return;

            try
            {
                var existing = await _ledgerFinality.GetTransactionByKoreIdAsync(koreId);
                if (existing is not null)
                    return;

                var corridor = $"{transfer.Currency.Trim().ToUpperInvariant()}-{creditorBic}";
                await _ledgerFinality.CreateTransactionAsync(new CreateTransactionRequest
                {
                    KoreId = koreId,
                    Uetr = uetr,
                    AmountMinorUnits = ToMinorUnits(transfer.Amount),
                    Currency = transfer.Currency.Trim().ToUpperInvariant(),
                    SenderBankCode = "KORENET",
                    ReceiverBankCode = creditorBic,
                    Corridor = corridor.Length > 20 ? corridor[..20] : corridor,
                    AccountType = "TREASURY_VAULT",
                    RailType = "UNIVERSAL_SETTLEMENT"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Transfer {TransferId} (koreId={KoreId}): ledger_finality mint failed; delivery continues but the finality-mesh row is absent.",
                    transfer.TransferId, koreId);
            }
        }

        // ── Bank evidence ───────────────────────────────────────────────────────

        public async Task RecordPostingAcceptanceAsync(
            TreasuryTransfer transfer,
            string? koreId,
            string? uetr,
            string? nodeId,
            string? bankId,
            CancellationToken ct = default)
        {
            await TransitionLedgerFinalityAsync(
                transfer, koreId,
                targetWhenInitiated: LedgerState.ACKNOWLEDGED,
                targetWhenAcknowledged: null,
                evidenceType: "RTN_POSTING_ACCEPTED",
                trigger: $"node={nodeId};bank={bankId};uetr={uetr}");
        }

        public async Task PostSettlementLegsAsync(
            TreasuryTransfer transfer,
            string? koreId,
            string? uetr,
            string? bankReference,
            string? upstreamDigest,
            CancellationToken ct = default)
        {
            var instructionId = InstructionIdFor(transfer);

            if (!await LedgerLegExistsAsync(instructionId, "DR", ct))
            {
                _logger.LogWarning(
                    "Transfer {TransferId}: CREDIT_EVIDENCE arrived but no dispatch ledger legs exist — closing legs skipped (pre-fix or non-funded dispatch).",
                    transfer.TransferId);
                return;
            }

            if (await LedgerLegExistsAsync(instructionId, "SETTLE-DR", ct))
            {
                _logger.LogInformation(
                    "Transfer {TransferId}: settlement legs already posted for {InstructionId}; idempotent replay.",
                    transfer.TransferId, instructionId);
                return;
            }

            var creditorBic = await ResolveCreditorBicAsync(instructionId, ct)
                ?? ReadMetadataBic(transfer);
            if (string.IsNullOrWhiteSpace(creditorBic))
            {
                _logger.LogError(
                    "Transfer {TransferId}: cannot resolve creditor BIC for settlement legs (instruction {InstructionId}); legs not posted.",
                    transfer.TransferId, instructionId);
                return;
            }

            await PostSettlementLegsCoreAsync(
                transfer, instructionId, uetr ?? transfer.Uetr ?? string.Empty,
                creditorBic, bankReference, upstreamDigest,
                ToMinorUnits(transfer.Amount), ct);

            await _auditTrail.LogAsync("SettlementLegsPosted", new
            {
                transferId = transfer.TransferId,
                instructionId,
                uetr = uetr ?? transfer.Uetr,
                creditorBic,
                bankReference,
                upstreamDigest
            });

            await TransitionLedgerFinalityAsync(
                transfer, koreId,
                targetWhenInitiated: LedgerState.SETTLED,
                targetWhenAcknowledged: LedgerState.SETTLED,
                evidenceType: "RTN_CREDIT_EVIDENCE",
                trigger: $"bankRef={bankReference};digest={upstreamDigest}");
        }

        public async Task PostReversalLegsAsync(
            TreasuryTransfer transfer,
            string reason,
            bool rejected,
            CancellationToken ct = default)
        {
            var instructionId = InstructionIdFor(transfer);

            if (await LedgerLegExistsAsync(instructionId, "SETTLE-DR", ct))
            {
                _logger.LogWarning(
                    "Transfer {TransferId}: reversal requested ({Reason}) but settlement legs already exist — refusing to reverse a settled transfer.",
                    transfer.TransferId, reason);
                return;
            }

            if (await LedgerLegExistsAsync(instructionId, "REV-DR", ct))
                return; // reversal already posted

            var hasDispatchLegs = await LedgerLegExistsAsync(instructionId, "DR", ct);
            var reservations = await FindFundingReservationsAsync(transfer, ct);

            if (!hasDispatchLegs && reservations.Count == 0)
                return; // nothing was ever posted for this transfer

            var creditorBic = await ResolveCreditorBicAsync(instructionId, ct)
                ?? ReadMetadataBic(transfer)
                ?? "UNKNOWN";

            await PostReversalLegsCoreAsync(
                new ReversalPlan(
                    transfer, instructionId, transfer.Uetr ?? string.Empty,
                    creditorBic, ToMinorUnits(transfer.Amount),
                    hasDispatchLegs, reservations, reason), ct);

            await _auditTrail.LogAsync("SettlementLegsReversed", new
            {
                transferId = transfer.TransferId,
                instructionId,
                creditorBic,
                reason,
                rejected,
                reservationsReleased = reservations.Count
            });

            await TransitionLedgerFinalityAsync(
                transfer, ReadMetadata(transfer.Metadata, "koreId"),
                targetWhenInitiated: rejected ? LedgerState.REJECTED : LedgerState.FAILED,
                targetWhenAcknowledged: rejected ? LedgerState.REJECTED : LedgerState.FAILED,
                targetWhenSettled: LedgerState.RETURNED,
                evidenceType: rejected ? "RTN_REJECTION" : "SETTLEMENT_TIMEOUT",
                trigger: reason);
        }

        // ── ledger_finality transitions (fail-soft) ────────────────────────────

        private async Task TransitionLedgerFinalityAsync(
            TreasuryTransfer transfer,
            string? koreId,
            LedgerState? targetWhenInitiated,
            LedgerState? targetWhenAcknowledged,
            string evidenceType,
            string trigger,
            LedgerState? targetWhenSettled = null)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return;

            try
            {
                var txn = await _ledgerFinality.GetTransactionByKoreIdAsync(koreId);
                if (txn is null)
                    return;

                var target = txn.CurrentState switch
                {
                    LedgerState.INITIATED => targetWhenInitiated,
                    LedgerState.ACKNOWLEDGED => targetWhenAcknowledged,
                    LedgerState.SETTLED => targetWhenSettled,
                    _ => null
                };

                if (target is null || txn.CurrentState == target)
                    return;

                await _ledgerFinality.TransitionStateAsync(txn.Id, target.Value,
                    new StateTransitionEvidence
                    {
                        EvidenceType = evidenceType,
                        TriggerEvidence = trigger
                    });
            }
            catch (LedgerStateMismatchException msm)
            {
                _logger.LogWarning(
                    "Transfer {TransferId} (koreId={KoreId}): ledger_finality transition refused ({Violation}): {Message}",
                    transfer.TransferId, koreId, msm.ViolationType, msm.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex,
                    "Transfer {TransferId} (koreId={KoreId}): ledger_finality transition failed; anchored evidence stands.",
                    transfer.TransferId, koreId);
            }
        }

        // ── Raw-ADO posting layer (virtual for tests) ───────────────────────────

        /// <summary>Instruction ids are deterministic per transfer.</summary>
        public static string InstructionIdFor(TreasuryTransfer transfer)
            => $"INSTR-US-{transfer.TransferId}";

        /// <summary>
        /// True when the first (DR) leg of a posting pair exists. Existence is
        /// the idempotency key — a retry never re-posts a pair.
        /// </summary>
        protected virtual async Task<bool> LedgerLegExistsAsync(
            string instructionId, string leg, CancellationToken ct)
        {
            var conn = _context.Database.GetDbConnection();
            var openedHere = conn.State != ConnectionState.Open;
            if (openedHere) await conn.OpenAsync(ct);
            try
            {
                await using var cmd = conn.CreateCommand();
                cmd.CommandText =
                    "SELECT COUNT(1) FROM ledger.ledger_entries WHERE entry_id = @eid";
                AddParam(cmd, "@eid", EntryId(instructionId, leg));
                var count = await cmd.ExecuteScalarAsync(ct);
                return Convert.ToInt32(count) > 0;
            }
            finally
            {
                if (openedHere) await conn.CloseAsync();
            }
        }

        protected virtual async Task<string?> ResolveCreditorBicAsync(
            string instructionId, CancellationToken ct)
        {
            var conn = _context.Database.GetDbConnection();
            var openedHere = conn.State != ConnectionState.Open;
            if (openedHere) await conn.OpenAsync(ct);
            try
            {
                await using var cmd = conn.CreateCommand();
                cmd.CommandText =
                    "SELECT TOP 1 creditor_bic FROM payments.payment_instructions WHERE instruction_id = @iid";
                AddParam(cmd, "@iid", instructionId);
                return (await cmd.ExecuteScalarAsync(ct)) as string;
            }
            finally
            {
                if (openedHere) await conn.CloseAsync();
            }
        }

        /// <summary>
        /// Funding reservations for this transfer: the caller-bound reservation
        /// plus every rail-owned row keyed USETLE-DISPATCH:{transferId}*.
        /// EF query — works on InMemory for tests.
        /// </summary>
        protected virtual async Task<IReadOnlyList<TreasuryReservation>> FindFundingReservationsAsync(
            TreasuryTransfer transfer, CancellationToken ct)
        {
            var prefix = $"{AutoReservationPrefix}{transfer.TransferId}";
            return await _context.TreasuryReservations
                .AsNoTracking()
                .Where(r =>
                    (transfer.ReservationId != null && r.ReservationId == transfer.ReservationId)
                    || r.IdempotencyKey.StartsWith(prefix))
                .ToListAsync(ct);
        }

        protected virtual async Task PostDispatchLegsAsync(
            TreasuryTransfer transfer,
            string instructionId,
            string uetr,
            string creditorBic,
            string? reservationId,
            long amountCents,
            CancellationToken ct)
        {
            var conn = _context.Database.GetDbConnection();
            var openedHere = conn.State != ConnectionState.Open;
            if (openedHere) await conn.OpenAsync(ct);
            try
            {
                await using var tx = await conn.BeginTransactionAsync(ct);
                try
                {
                    var nostroAccount = NostroAccount(creditorBic, transfer.Currency);
                    var vaultAccount = VaultAccount(transfer.FromVaultId);

                    var nostroBalance = await LedgerBalanceAsync(conn, tx, nostroAccount, ct);
                    var vaultBalance = await LedgerBalanceAsync(conn, tx, vaultAccount, ct);

                    var metadata = JsonSerializer.Serialize(new
                    {
                        leg = "DISPATCH",
                        state = "IN_TRANSIT_UNCONFIRMED",
                        transferId = transfer.TransferId,
                        instructionId,
                        uetr,
                        creditorBic,
                        reservationId
                    });
                    var koreId = ReadMetadata(transfer.Metadata, "koreId");

                    await InsertLedgerEntryAsync(conn, tx, new LedgerEntrySpec(
                        EntryId(instructionId, "DR"), nostroAccount, "DEBIT", amountCents,
                        transfer.Currency, nostroBalance + amountCents,
                        $"UNIVERSAL_SETTLEMENT dispatch — in transit to {creditorBic}",
                        transfer.TransferId, instructionId, transfer.FromVaultId, koreId, metadata), ct);

                    await InsertLedgerEntryAsync(conn, tx, new LedgerEntrySpec(
                        EntryId(instructionId, "CR"), vaultAccount, "CREDIT", amountCents,
                        transfer.Currency, vaultBalance - amountCents,
                        $"UNIVERSAL_SETTLEMENT dispatch — vault debit {transfer.TransferId}",
                        transfer.TransferId, instructionId, transfer.FromVaultId, koreId, metadata), ct);

                    await InsertNostroLegAsync(conn, tx, transfer, instructionId, uetr, ct);

                    await tx.CommitAsync(ct);
                }
                catch (Microsoft.Data.SqlClient.SqlException ex) when (ex.Number is 2601 or 2627)
                {
                    await tx.RollbackAsync(ct); // posting race lost — existing rows are authoritative
                }
                catch
                {
                    await tx.RollbackAsync(ct);
                    throw;
                }
            }
            finally
            {
                if (openedHere) await conn.CloseAsync();
            }
        }

        protected virtual async Task PostSettlementLegsCoreAsync(
            TreasuryTransfer transfer,
            string instructionId,
            string uetr,
            string creditorBic,
            string? bankReference,
            string? upstreamDigest,
            long amountCents,
            CancellationToken ct)
        {
            var conn = _context.Database.GetDbConnection();
            var openedHere = conn.State != ConnectionState.Open;
            if (openedHere) await conn.OpenAsync(ct);
            try
            {
                await using var tx = await conn.BeginTransactionAsync(ct);
                try
                {
                    var nostroAccount = NostroAccount(creditorBic, transfer.Currency);
                    var paymentsOut = PaymentsOutAccount(transfer.Currency);

                    var nostroBalance = await LedgerBalanceAsync(conn, tx, nostroAccount, ct);
                    var outBalance = await LedgerBalanceAsync(conn, tx, paymentsOut, ct);

                    var metadata = JsonSerializer.Serialize(new
                    {
                        leg = "SETTLEMENT",
                        state = "SETTLED",
                        transferId = transfer.TransferId,
                        instructionId,
                        uetr,
                        creditorBic,
                        bankReference,
                        upstreamDigest
                    });
                    var koreId = ReadMetadata(transfer.Metadata, "koreId");

                    await InsertLedgerEntryAsync(conn, tx, new LedgerEntrySpec(
                        EntryId(instructionId, "SETTLE-DR"), paymentsOut, "DEBIT", amountCents,
                        transfer.Currency, outBalance + amountCents,
                        $"UNIVERSAL_SETTLEMENT settled — beneficiary credited at {creditorBic}",
                        transfer.TransferId, instructionId, transfer.FromVaultId, koreId, metadata), ct);

                    await InsertLedgerEntryAsync(conn, tx, new LedgerEntrySpec(
                        EntryId(instructionId, "SETTLE-CR"), nostroAccount, "CREDIT", amountCents,
                        transfer.Currency, nostroBalance - amountCents,
                        $"UNIVERSAL_SETTLEMENT settled — in-transit nostro closed {transfer.TransferId}",
                        transfer.TransferId, instructionId, transfer.FromVaultId, koreId, metadata), ct);

                    await UpdateNostroLegAsync(conn, tx, instructionId, "SETTLED", ct);

                    await tx.CommitAsync(ct);
                }
                catch (Microsoft.Data.SqlClient.SqlException ex) when (ex.Number is 2601 or 2627)
                {
                    await tx.RollbackAsync(ct);
                }
                catch
                {
                    await tx.RollbackAsync(ct);
                    throw;
                }
            }
            finally
            {
                if (openedHere) await conn.CloseAsync();
            }
        }

        protected virtual async Task PostReversalLegsCoreAsync(
            ReversalPlan plan, CancellationToken ct)
        {
            // Read before the raw transaction opens: the latch reads on the EF ambient
            // transaction, which this connection-level transaction is not.
            await AutonomyLatch.RequireAutonomyAsync(_context, "settlement_post_reversal_legs", ct);
            var conn = _context.Database.GetDbConnection();
            var openedHere = conn.State != ConnectionState.Open;
            if (openedHere) await conn.OpenAsync(ct);
            try
            {
                await using var tx = await conn.BeginTransactionAsync(ct);
                try
                {
                    if (plan.HasDispatchLegs)
                    {
                        var nostroAccount = NostroAccount(plan.CreditorBic, plan.Transfer.Currency);
                        var vaultAccount = VaultAccount(plan.Transfer.FromVaultId);

                        var nostroBalance = await LedgerBalanceAsync(conn, tx, nostroAccount, ct);
                        var vaultBalance = await LedgerBalanceAsync(conn, tx, vaultAccount, ct);

                        var metadata = JsonSerializer.Serialize(new
                        {
                            leg = "REVERSAL",
                            state = "REVERSED",
                            plan.Transfer.TransferId,
                            plan.InstructionId,
                            uetr = plan.Uetr,
                            creditorBic = plan.CreditorBic,
                            plan.Reason
                        });
                        var koreId = ReadMetadata(plan.Transfer.Metadata, "koreId");

                        await InsertLedgerEntryAsync(conn, tx, new LedgerEntrySpec(
                            EntryId(plan.InstructionId, "REV-DR"), vaultAccount, "DEBIT", plan.AmountCents,
                            plan.Transfer.Currency, vaultBalance + plan.AmountCents,
                            $"UNIVERSAL_SETTLEMENT reversal — vault restored ({plan.Reason})",
                            plan.Transfer.TransferId, plan.InstructionId, plan.Transfer.FromVaultId, koreId, metadata), ct);

                        await InsertLedgerEntryAsync(conn, tx, new LedgerEntrySpec(
                            EntryId(plan.InstructionId, "REV-CR"), nostroAccount, "CREDIT", plan.AmountCents,
                            plan.Transfer.Currency, nostroBalance - plan.AmountCents,
                            $"UNIVERSAL_SETTLEMENT reversal — in-transit nostro closed ({plan.Reason})",
                            plan.Transfer.TransferId, plan.InstructionId, plan.Transfer.FromVaultId, koreId, metadata), ct);

                        // Funds that left the vault come back.
                        await using (var restore = conn.CreateCommand())
                        {
                            restore.Transaction = tx;
                            restore.CommandText = @"
UPDATE [fabric].[VaultBalances]
SET [AvailableBalance] = [AvailableBalance] + @amt, [UpdatedAt] = SYSUTCDATETIME()
WHERE [VaultId] = @v";
                            AddParam(restore, "@amt", plan.Transfer.Amount);
                            AddParam(restore, "@v", plan.Transfer.FromVaultId);
                            await restore.ExecuteNonQueryAsync(ct);
                        }
                    }

                    // A still-RESERVED reservation never committed — release it
                    // back to available balance rather than restoring twice.
                    foreach (var reservation in plan.Reservations)
                    {
                        if (reservation.Status != ReservationStatus.Reserved)
                            continue;

                        await using (var rel = conn.CreateCommand())
                        {
                            rel.Transaction = tx;
                            rel.CommandText = @"
UPDATE [fabric].[VaultBalances]
SET [ReservedBalance] = [ReservedBalance] - @amt,
    [AvailableBalance] = [AvailableBalance] + @amt,
    [UpdatedAt] = SYSUTCDATETIME()
WHERE [VaultId] = @v;
UPDATE [fabric].[TreasuryReservations]
SET [Status] = 'RELEASED', [ReleasedAt] = SYSUTCDATETIME(), [CompletedAt] = SYSUTCDATETIME()
WHERE [ReservationId] = @r AND [Status] = 'RESERVED';";
                            AddParam(rel, "@amt", reservation.Amount);
                            AddParam(rel, "@v", reservation.VaultId);
                            AddParam(rel, "@r", reservation.ReservationId);
                            await rel.ExecuteNonQueryAsync(ct);
                        }
                    }

                    await UpdateNostroLegAsync(conn, tx, plan.InstructionId, "REVERSED", ct);

                    await tx.CommitAsync(ct);
                }
                catch (Microsoft.Data.SqlClient.SqlException ex) when (ex.Number is 2601 or 2627)
                {
                    await tx.RollbackAsync(ct);
                }
                catch
                {
                    await tx.RollbackAsync(ct);
                    throw;
                }
            }
            finally
            {
                if (openedHere) await conn.CloseAsync();
            }
        }

        // ── ADO helpers ─────────────────────────────────────────────────────────

        private sealed record LedgerEntrySpec(
            string EntryId, string AccountId, string EntryType, long AmountCents,
            string Currency, long BalanceAfterCents, string Description,
            string ReferenceId, string TransactionId, string? VaultId,
            string? KoreId, string Metadata);

        protected sealed record ReversalPlan(
            TreasuryTransfer Transfer,
            string InstructionId,
            string Uetr,
            string CreditorBic,
            long AmountCents,
            bool HasDispatchLegs,
            IReadOnlyList<TreasuryReservation> Reservations,
            string Reason);

        private async Task<long> LedgerBalanceAsync(
            DbConnection conn, DbTransaction tx, string accountId, CancellationToken ct)
        {
            await using var cmd = conn.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = @"
SELECT COALESCE(SUM(CASE WHEN entry_type = 'DEBIT' THEN amount_cents ELSE -amount_cents END), 0)
FROM ledger.ledger_entries WHERE account_id = @a";
            AddParam(cmd, "@a", accountId);
            var result = await cmd.ExecuteScalarAsync(ct);
            return result is null or DBNull ? 0 : Convert.ToInt64(result);
        }

        private static async Task InsertLedgerEntryAsync(
            DbConnection conn, DbTransaction tx, LedgerEntrySpec spec, CancellationToken ct)
        {
            await using var cmd = conn.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = @"
IF NOT EXISTS (SELECT 1 FROM ledger.ledger_entries WHERE entry_id = @entryId)
INSERT INTO ledger.ledger_entries
    (id, entry_id, account_id, entry_type, amount_cents, currency,
     balance_after_cents, description, reference_id, transaction_id,
     vault_id, kore_id, metadata, created_at)
VALUES
    (NEWID(), @entryId, @accountId, @entryType, @amountCents, @currency,
     @balanceAfter, @description, @referenceId, @transactionId,
     @vaultId, @koreId, @metadata, SYSUTCDATETIME());";
            AddParam(cmd, "@entryId", spec.EntryId);
            AddParam(cmd, "@accountId", spec.AccountId);
            AddParam(cmd, "@entryType", spec.EntryType);
            AddParam(cmd, "@amountCents", spec.AmountCents);
            AddParam(cmd, "@currency", spec.Currency.Trim().ToUpperInvariant());
            AddParam(cmd, "@balanceAfter", spec.BalanceAfterCents);
            AddParam(cmd, "@description", spec.Description);
            AddParam(cmd, "@referenceId", spec.ReferenceId);
            AddParam(cmd, "@transactionId", spec.TransactionId);
            AddParam(cmd, "@vaultId", (object?)spec.VaultId ?? DBNull.Value);
            AddParam(cmd, "@koreId", (object?)spec.KoreId ?? DBNull.Value);
            AddParam(cmd, "@metadata", spec.Metadata);
            await cmd.ExecuteNonQueryAsync(ct);
        }

        private static async Task InsertNostroLegAsync(
            DbConnection conn, DbTransaction tx, TreasuryTransfer transfer,
            string instructionId, string uetr, CancellationToken ct)
        {
            await using var cmd = conn.CreateCommand();
            cmd.Transaction = tx;
            // nostro_ledger.id is a plain int PK (no IDENTITY in the consolidated
            // DDL) — allocate under UPDLOCK inside this transaction.
            cmd.CommandText = @"
IF NOT EXISTS (SELECT 1 FROM [fabric].[nostro_ledger] WHERE txn_id = @txn)
INSERT INTO [fabric].[nostro_ledger]
    (id, region, txn_id, amount, currency, direction, status,
     created_at, nostro_ref, mirror_ref, updated_at)
SELECT
    ISNULL(MAX(id), 0) + 1, @region, @txn, @amount, @currency, 'OUT', 'IN_TRANSIT',
    SYSUTCDATETIME(), @nostroRef, @mirrorRef, SYSUTCDATETIME()
FROM [fabric].[nostro_ledger] WITH (UPDLOCK, HOLDLOCK);";
            AddParam(cmd, "@region", NostroRegion);
            AddParam(cmd, "@txn", instructionId);
            AddParam(cmd, "@amount", transfer.Amount);
            AddParam(cmd, "@currency", transfer.Currency.Trim().ToUpperInvariant());
            AddParam(cmd, "@nostroRef", instructionId);
            AddParam(cmd, "@mirrorRef", uetr);
            await cmd.ExecuteNonQueryAsync(ct);
        }

        private static async Task UpdateNostroLegAsync(
            DbConnection conn, DbTransaction tx, string instructionId,
            string status, CancellationToken ct)
        {
            await using var cmd = conn.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = @"
UPDATE [fabric].[nostro_ledger]
SET status = @status, processed_at = SYSUTCDATETIME(), updated_at = SYSUTCDATETIME()
WHERE txn_id = @txn";
            AddParam(cmd, "@status", status);
            AddParam(cmd, "@txn", instructionId);
            await cmd.ExecuteNonQueryAsync(ct);
        }

        // ── naming + misc ───────────────────────────────────────────────────────

        private static string EntryId(string instructionId, string leg)
            => $"LE-{instructionId}-{leg}";

        private static string NostroAccount(string creditorBic, string currency)
            => $"LEDGER-{creditorBic.Trim().ToUpperInvariant()}-NOSTRO-{currency.Trim().ToUpperInvariant()}";

        private static string VaultAccount(string vaultId)
            => $"VAULT-{vaultId}";

        private static string PaymentsOutAccount(string currency)
            => $"{PaymentsOutAccountPrefix}{currency.Trim().ToUpperInvariant()}";

        private static long ToMinorUnits(decimal amount)
            => (long)Math.Round(amount * 100m, 0, MidpointRounding.AwayFromZero);

        private static string? ReadMetadata(string? json, string key)
        {
            if (string.IsNullOrWhiteSpace(json)) return null;
            try
            {
                var root = JsonSerializer.Deserialize<JsonElement>(json);
                if (root.ValueKind == JsonValueKind.Object
                    && root.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String)
                    return v.GetString();
            }
            catch (JsonException) { }
            return null;
        }

        private static string? ReadMetadataBic(TreasuryTransfer transfer)
        {
            if (string.IsNullOrWhiteSpace(transfer.DestinationDetails)) return null;
            try
            {
                var root = JsonSerializer.Deserialize<JsonElement>(transfer.DestinationDetails);
                if (root.ValueKind != JsonValueKind.Object) return null;
                foreach (var key in new[] { "bic", "bankBic", "beneficiaryBic", "swiftBic", "swift" })
                {
                    if (root.TryGetProperty(key, out var v) && v.ValueKind == JsonValueKind.String
                        && !string.IsNullOrWhiteSpace(v.GetString()))
                        return v.GetString();
                }
            }
            catch (JsonException) { }
            return null;
        }

        private static void AddParam(DbCommand cmd, string name, object value)
        {
            var p = cmd.CreateParameter();
            p.ParameterName = name;
            p.Value = value;
            cmd.Parameters.Add(p);
        }
    }
}
