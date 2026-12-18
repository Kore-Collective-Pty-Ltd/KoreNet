using System.Collections.Concurrent;

namespace KoreNet.OmegaEngine.Omega777;

public enum InstructionState
{
    /// <summary>Identity persisted; never sent.</summary>
    Prepared,
    /// <summary>Dispatch intent persisted before the transport call; outcome not yet recorded.</summary>
    Dispatching,
    Transmitted,
    /// <summary>The bank may or may not have the instruction. No retransmission without bank evidence.</summary>
    PendingReconciliation,
    Reconciled,
    Rejected,
    /// <summary>Refused by the outbound gate; never sent. May be retried through the gate.</summary>
    Blocked,
}

/// <summary>
/// Durable journal record for one instruction. <see cref="Instruction"/>
/// keeps the original instruction, so recovery and retry re-present exactly
/// what was authorised under the same TRN and idempotency key.
/// </summary>
public sealed record InstructionJournalEntry(
    OutboundInstruction Instruction,
    InstructionState State,
    long Version,
    int TransmissionAttempts,
    string? MandateId,
    string? BankReference,
    string? UllRecordId,
    IReadOnlyList<string> AppliedEvidenceIds,
    string? Note,
    DateTimeOffset CreatedAtUtc,
    DateTimeOffset UpdatedAtUtc)
{
    public string InstructionId => Instruction.InstructionId;

    public InstructionJournalEntry Next(InstructionState state, DateTimeOffset nowUtc, string? note) =>
        this with { State = state, Version = Version + 1, UpdatedAtUtc = nowUtc, Note = note };
}

public interface IInstructionJournal
{
    /// <summary>Creates the entry in <see cref="InstructionState.Prepared"/>, or returns the existing one unchanged.</summary>
    Task<InstructionJournalEntry> BeginAsync(OutboundInstruction instruction, DateTimeOffset nowUtc, CancellationToken ct = default);

    Task<InstructionJournalEntry?> GetAsync(string instructionId, CancellationToken ct = default);

    /// <summary>Compare-and-swap on <see cref="InstructionJournalEntry.Version"/>. False when another writer moved first.</summary>
    Task<bool> TryReplaceAsync(InstructionJournalEntry expected, InstructionJournalEntry next, CancellationToken ct = default);

    Task<IReadOnlyList<InstructionJournalEntry>> ListByStateAsync(InstructionState state, CancellationToken ct = default);
}

public sealed class InMemoryInstructionJournal : IInstructionJournal
{
    private readonly object _lock = new();
    private readonly Dictionary<string, InstructionJournalEntry> _entries = new(StringComparer.Ordinal);

    public Task<InstructionJournalEntry> BeginAsync(OutboundInstruction instruction, DateTimeOffset nowUtc, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (!_entries.TryGetValue(instruction.InstructionId, out var entry))
            {
                entry = new InstructionJournalEntry(instruction, InstructionState.Prepared, 1, 0, null, null, null,
                    [], "instruction identity persisted", nowUtc, nowUtc);
                _entries[instruction.InstructionId] = entry;
            }
            return Task.FromResult(entry);
        }
    }

    public Task<InstructionJournalEntry?> GetAsync(string instructionId, CancellationToken ct = default)
    {
        lock (_lock)
            return Task.FromResult(_entries.TryGetValue(instructionId, out var e) ? e : null);
    }

    public Task<bool> TryReplaceAsync(InstructionJournalEntry expected, InstructionJournalEntry next, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (!_entries.TryGetValue(expected.InstructionId, out var current)
                || current.Version != expected.Version
                || next.Version != expected.Version + 1)
                return Task.FromResult(false);
            _entries[expected.InstructionId] = next;
            return Task.FromResult(true);
        }
    }

    public Task<IReadOnlyList<InstructionJournalEntry>> ListByStateAsync(InstructionState state, CancellationToken ct = default)
    {
        lock (_lock)
            return Task.FromResult<IReadOnlyList<InstructionJournalEntry>>(
                _entries.Values.Where(e => e.State == state).OrderBy(e => e.CreatedAtUtc).ToList());
    }
}

/// <summary>Bank adapter outcome. Neither accepted nor rejected means the outcome is unknown.</summary>
public sealed record BankTransmissionResult(bool Accepted, bool Rejected, string? BankReference, string? Reason)
{
    public static BankTransmissionResult Accept(string? bankReference) => new(true, false, bankReference, null);
    public static BankTransmissionResult Reject(string reason) => new(false, true, null, reason);
    public static BankTransmissionResult Unknown(string reason) => new(false, false, null, reason);
}

public interface IBankTransport
{
    Task<BankTransmissionResult> TransmitAsync(OutboundInstruction instruction, string idempotencyKey, CancellationToken ct = default);
}

/// <summary>Adapts an existing bank API call into an <see cref="IBankTransport"/>.</summary>
public sealed class DelegateBankTransport(Func<OutboundInstruction, string, CancellationToken, Task<BankTransmissionResult>> transmit)
    : IBankTransport
{
    public Task<BankTransmissionResult> TransmitAsync(OutboundInstruction instruction, string idempotencyKey, CancellationToken ct = default) =>
        transmit(instruction, idempotencyKey, ct);
}

public enum BankStatusEnquiryOutcome { Accepted, Rejected, NotReceived, Unavailable }

public sealed record BankStatusEnquiryResult(
    BankStatusEnquiryOutcome Outcome, string? BankReference, bool Authenticated, string EvidenceRef);

/// <summary>The rail's supported status enquiry (e.g. pain.002/pacs.002 query, gpi tracker, bank status API).</summary>
public interface IBankStatusEnquiry
{
    Task<BankStatusEnquiryResult> EnquireAsync(InstructionJournalEntry entry, CancellationToken ct = default);
}

/// <summary>
/// Per-rail recovery contract. <see cref="SafeReplay"/> is true only when the
/// rail contractually de-duplicates on the idempotency key. Unknown rails
/// default to no safe replay and no enquiry.
/// </summary>
public sealed record RailRecoveryProfile(string Rail, bool SafeReplay, bool SupportsStatusEnquiry);

public sealed class RailRecoveryProfiles(IEnumerable<RailRecoveryProfile> profiles)
{
    private readonly Dictionary<string, RailRecoveryProfile> _byRail =
        profiles.ToDictionary(p => p.Rail, StringComparer.OrdinalIgnoreCase);

    public static RailRecoveryProfiles None { get; } = new([]);

    public RailRecoveryProfile Resolve(string rail) =>
        _byRail.TryGetValue(rail, out var p) ? p : new RailRecoveryProfile(rail, false, false);
}

public enum DispatchOutcome { Transmitted, Blocked, Rejected, PendingReconciliation, AlreadyHandled, IdentityConflict, ReadyForRetry }

public sealed record DispatchResult(DispatchOutcome Outcome, InstructionJournalEntry Entry, ControlDecision? FailedControl = null);

/// <summary>
/// OmegaEternal — recovery without duplicate payment. Persists the stable
/// instruction identity, then the dispatch intent, before the bank is called.
/// An instruction found in <see cref="InstructionState.Dispatching"/> after a
/// restart is ambiguous: the bank may have accepted it. It is moved to
/// <see cref="InstructionState.PendingReconciliation"/> and is never resent
/// until the rail's status enquiry or authenticated return evidence decides it.
/// </summary>
public sealed class RecoverableInstructionDispatcher(
    IOutboundExecutionGate gate,
    IInstructionJournal journal,
    RailRecoveryProfiles profiles,
    IOmega777AuditSink audit,
    IBankStatusEnquiry? enquiry = null,
    TimeProvider? clock = null)
{
    private readonly TimeProvider _clock = clock ?? TimeProvider.System;

    public async Task<DispatchResult> DispatchAsync(
        OutboundInstruction instruction, IBankTransport transport, CancellationToken ct = default)
    {
        var entry = await journal.BeginAsync(instruction, _clock.GetUtcNow(), ct);
        if (!SameInstruction(entry.Instruction, instruction))
        {
            var conflict = ControlDecision.Deny(Omega777Controls.EternalJournal,
                "instruction id already journalled with different content");
            await Audit(instruction, conflict, ct);
            return new DispatchResult(DispatchOutcome.IdentityConflict, entry, conflict);
        }
        if (entry.State is not (InstructionState.Prepared or InstructionState.Blocked))
            return new DispatchResult(DispatchOutcome.AlreadyHandled, entry);

        return await TransmitAsync(entry, instruction, transport, ct);
    }

    /// <summary>Retry path: re-presents the journalled instruction to the gate under the same identity.</summary>
    public async Task<DispatchResult> RetryAsync(string instructionId, IBankTransport transport, CancellationToken ct = default)
    {
        var entry = await journal.GetAsync(instructionId, ct)
                    ?? throw new KeyNotFoundException($"instruction {instructionId} not journalled");
        if (entry.State is not (InstructionState.Prepared or InstructionState.Blocked))
            return new DispatchResult(DispatchOutcome.AlreadyHandled, entry);
        return await TransmitAsync(entry, entry.Instruction with { Path = ExecutionPath.Retry }, transport, ct);
    }

    /// <summary>
    /// Startup/failover recovery. Ambiguous instructions become pending
    /// reconciliation; each pending instruction is then resolved only from
    /// bank evidence (or the rail's safe-replay guarantee).
    /// </summary>
    public async Task<IReadOnlyList<DispatchResult>> RecoverAsync(CancellationToken ct = default)
    {
        foreach (var interrupted in await journal.ListByStateAsync(InstructionState.Dispatching, ct))
        {
            await journal.TryReplaceAsync(interrupted, interrupted.Next(
                InstructionState.PendingReconciliation, _clock.GetUtcNow(),
                "executor interrupted after dispatch intent; bank outcome unknown"), ct);
        }

        var results = new List<DispatchResult>();
        foreach (var pending in await journal.ListByStateAsync(InstructionState.PendingReconciliation, ct))
            results.Add(await ResolveAsync(pending, ct));
        return results;
    }

    /// <summary>Instructions awaiting bank evidence — the operations work queue.</summary>
    public Task<IReadOnlyList<InstructionJournalEntry>> PendingReconciliationAsync(CancellationToken ct = default) =>
        journal.ListByStateAsync(InstructionState.PendingReconciliation, ct);

    public async Task<DispatchResult> ResolveAsync(InstructionJournalEntry pending, CancellationToken ct = default)
    {
        var profile = profiles.Resolve(pending.Instruction.Rail);
        var now = _clock.GetUtcNow();

        if (profile.SupportsStatusEnquiry && enquiry is not null)
        {
            BankStatusEnquiryResult status;
            try
            {
                status = await enquiry.EnquireAsync(pending, ct);
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                status = new BankStatusEnquiryResult(BankStatusEnquiryOutcome.Unavailable, null, false, $"enquiry-failed:{ex.GetType().Name}");
            }

            if (status.Authenticated)
            {
                var resolved = status.Outcome switch
                {
                    BankStatusEnquiryOutcome.Accepted => pending.Next(InstructionState.Transmitted, now,
                        $"bank status enquiry confirmed acceptance ({status.EvidenceRef})") with { BankReference = status.BankReference },
                    BankStatusEnquiryOutcome.Rejected => pending.Next(InstructionState.Rejected, now,
                        $"bank status enquiry confirmed rejection ({status.EvidenceRef})"),
                    BankStatusEnquiryOutcome.NotReceived => pending.Next(InstructionState.Prepared, now,
                        $"bank confirmed not received ({status.EvidenceRef}); retransmission only via the gated retry path"),
                    _ => null,
                };
                if (resolved is not null && await journal.TryReplaceAsync(pending, resolved, ct))
                {
                    if (resolved.State == InstructionState.Rejected)
                        await gate.ReleaseAsync(pending.MandateId, pending.InstructionId, ct);
                    return new DispatchResult(resolved.State switch
                    {
                        InstructionState.Transmitted => DispatchOutcome.Transmitted,
                        InstructionState.Rejected => DispatchOutcome.Rejected,
                        _ => DispatchOutcome.ReadyForRetry,
                    }, resolved);
                }
            }
        }
        else if (profile.SafeReplay)
        {
            var ready = pending.Next(InstructionState.Prepared, now,
                "rail de-duplicates on the idempotency key; eligible for gated retry");
            if (await journal.TryReplaceAsync(pending, ready, ct))
                return new DispatchResult(DispatchOutcome.ReadyForRetry, ready);
        }

        var current = await journal.GetAsync(pending.InstructionId, ct) ?? pending;
        return new DispatchResult(current.State == InstructionState.PendingReconciliation
            ? DispatchOutcome.PendingReconciliation : DispatchOutcome.AlreadyHandled, current);
    }

    private async Task<DispatchResult> TransmitAsync(
        InstructionJournalEntry entry, OutboundInstruction instruction, IBankTransport transport, CancellationToken ct)
    {
        var authorization = await gate.AuthorizeAsync(instruction, ct);
        if (!authorization.Allowed)
        {
            var failed = authorization.FailedControl!;
            var blocked = entry.Next(InstructionState.Blocked, _clock.GetUtcNow(), $"{failed.Control}: {failed.Reason}");
            await journal.TryReplaceAsync(entry, blocked, ct);
            return new DispatchResult(DispatchOutcome.Blocked, blocked, failed);
        }

        var dispatching = entry.Next(InstructionState.Dispatching, _clock.GetUtcNow(), "dispatch intent persisted") with
        {
            TransmissionAttempts = entry.TransmissionAttempts + 1,
            MandateId = authorization.MandateId,
            Instruction = entry.Instruction,
        };
        if (!await journal.TryReplaceAsync(entry, dispatching, ct))
        {
            await gate.ReleaseAsync(authorization.MandateId, instruction.InstructionId, ct);
            return new DispatchResult(DispatchOutcome.AlreadyHandled, await journal.GetAsync(entry.InstructionId, ct) ?? entry);
        }

        BankTransmissionResult result;
        try
        {
            result = await transport.TransmitAsync(dispatching.Instruction, dispatching.Instruction.IdempotencyKey, ct);
        }
        catch (Exception ex)
        {
            var unknown = dispatching.Next(InstructionState.PendingReconciliation, _clock.GetUtcNow(),
                $"transport outcome unknown ({ex.GetType().Name}); no retransmission without bank evidence");
            await journal.TryReplaceAsync(dispatching, unknown, CancellationToken.None);
            throw;
        }

        if (result.Accepted)
        {
            var transmitted = dispatching.Next(InstructionState.Transmitted, _clock.GetUtcNow(), "bank accepted transmission")
                with { BankReference = result.BankReference };
            await journal.TryReplaceAsync(dispatching, transmitted, ct);
            return new DispatchResult(DispatchOutcome.Transmitted, transmitted);
        }

        if (result.Rejected)
        {
            var rejected = dispatching.Next(InstructionState.Rejected, _clock.GetUtcNow(), $"bank rejected: {result.Reason}");
            await journal.TryReplaceAsync(dispatching, rejected, ct);
            await gate.ReleaseAsync(authorization.MandateId, instruction.InstructionId, ct);
            return new DispatchResult(DispatchOutcome.Rejected, rejected);
        }

        var pending = dispatching.Next(InstructionState.PendingReconciliation, _clock.GetUtcNow(),
            $"bank outcome unknown: {result.Reason}");
        await journal.TryReplaceAsync(dispatching, pending, ct);
        return new DispatchResult(DispatchOutcome.PendingReconciliation, pending);
    }

    private Task Audit(OutboundInstruction i, ControlDecision d, CancellationToken ct) =>
        audit.RecordAsync(new Omega777AuditRecord(i.InstructionId, i.CorrelationId, i.Path, i.RouteId,
            d.Allowed, d.Control, d.Reason, _clock.GetUtcNow(), d.Allowed ? null : "korenet-payment-errors"), ct);

    private static bool SameInstruction(OutboundInstruction a, OutboundInstruction b) =>
        a.InstructionId == b.InstructionId
        && a.RouteId == b.RouteId
        && string.Equals(a.Rail, b.Rail, StringComparison.OrdinalIgnoreCase)
        && a.Currency == b.Currency
        && a.Amount == b.Amount
        && a.BeneficiaryAccount == b.BeneficiaryAccount
        && a.AuthenticatedInstitutionId == b.AuthenticatedInstitutionId
        && string.Equals(a.Uetr, b.Uetr, StringComparison.OrdinalIgnoreCase);
}

public enum RtnOutcome { Accepted, Posted, Rejected }

/// <summary>
/// Return-to-network evidence from the bank (status report, credit/debit
/// advice, statement line) correlated to the TRN the bank echoes back.
/// </summary>
public sealed record RtnEvidence(
    string EvidenceId,
    string InstructionId,
    string BankReference,
    RtnOutcome Outcome,
    bool Authenticated,
    string Source,
    DateTimeOffset ObservedAtUtc,
    string RawRef,
    decimal? Amount = null,
    string? Currency = null);

public enum RtnIngestOutcome { Applied, Duplicate, Unmatched, Unauthenticated, Mismatch, Conflict }

public sealed record RtnIngestResult(RtnIngestOutcome Outcome, InstructionJournalEntry? Entry, string Reason);

public sealed record UllPostingRequest(string InstructionId, string BankReference, string Currency, decimal Amount, string EvidenceRef);

/// <summary>Posts to the Universal Liquidity Ledger. Must be idempotent per instruction id.</summary>
public interface IUllPostingSink
{
    Task<string> PostOnceAsync(UllPostingRequest request, CancellationToken ct = default);
}

/// <summary>TRN → bank reference → ULL record, with the evidence that linked them.</summary>
public sealed record InstructionTrace(
    string Trn, string? BankReference, string? UllRecordId, InstructionState State, IReadOnlyList<string> EvidenceIds)
{
    public static InstructionTrace From(InstructionJournalEntry e) =>
        new(e.InstructionId, e.BankReference, e.UllRecordId, e.State, e.AppliedEvidenceIds);
}

/// <summary>
/// Ingests authenticated RTN evidence into the journal. Idempotent on
/// <see cref="RtnEvidence.EvidenceId"/>; the ULL posting is made at most once
/// per instruction. Ingestion never consults route state, so a route
/// suspended by OmegaAssurance still receives and reconciles evidence for
/// instructions already sent.
/// </summary>
public sealed class RtnEvidenceIngestor(IInstructionJournal journal, IUllPostingSink ull, TimeProvider? clock = null)
{
    private readonly TimeProvider _clock = clock ?? TimeProvider.System;

    public async Task<RtnIngestResult> IngestAsync(RtnEvidence evidence, CancellationToken ct = default)
    {
        if (!evidence.Authenticated)
            return new(RtnIngestOutcome.Unauthenticated, null, "evidence not authenticated; recorded, not applied");

        for (var attempt = 0; attempt < 8; attempt++)
        {
            var entry = await journal.GetAsync(evidence.InstructionId, ct);
            if (entry is null)
                return new(RtnIngestOutcome.Unmatched, null, "no journalled instruction for this TRN");
            if (entry.AppliedEvidenceIds.Contains(evidence.EvidenceId, StringComparer.Ordinal))
                return new(RtnIngestOutcome.Duplicate, entry, "evidence already applied");
            if (entry.BankReference is not null
                && !string.Equals(entry.BankReference, evidence.BankReference, StringComparison.Ordinal))
                return new(RtnIngestOutcome.Mismatch, entry, "bank reference does not match the journalled instruction");
            if ((evidence.Amount is { } amount && amount != entry.Instruction.Amount)
                || (evidence.Currency is { } ccy && !string.Equals(ccy, entry.Instruction.Currency, StringComparison.Ordinal)))
                return new(RtnIngestOutcome.Mismatch, entry, "amount or currency does not match the journalled instruction");

            var now = _clock.GetUtcNow();
            InstructionJournalEntry next;
            switch (evidence.Outcome)
            {
                case RtnOutcome.Accepted when entry.State == InstructionState.Rejected:
                case RtnOutcome.Posted when entry.State == InstructionState.Rejected:
                case RtnOutcome.Rejected when entry.State == InstructionState.Reconciled:
                    return new(RtnIngestOutcome.Conflict, entry, "evidence contradicts the recorded outcome; operations review required");

                case RtnOutcome.Accepted:
                    next = entry.State is InstructionState.Transmitted or InstructionState.Reconciled
                        ? entry.Next(entry.State, now, entry.Note)
                        : entry.Next(InstructionState.Transmitted, now, $"bank acceptance evidenced by {evidence.RawRef}");
                    break;

                case RtnOutcome.Posted:
                    var ullRecordId = entry.UllRecordId ?? await ull.PostOnceAsync(new UllPostingRequest(
                        entry.InstructionId, evidence.BankReference, entry.Instruction.Currency,
                        entry.Instruction.Amount, evidence.RawRef), ct);
                    next = entry.Next(InstructionState.Reconciled, now, $"bank posting evidenced by {evidence.RawRef}")
                        with { UllRecordId = ullRecordId };
                    break;

                default:
                    next = entry.Next(InstructionState.Rejected, now, $"bank rejection evidenced by {evidence.RawRef}");
                    break;
            }

            next = next with
            {
                BankReference = evidence.BankReference,
                AppliedEvidenceIds = [.. entry.AppliedEvidenceIds, evidence.EvidenceId],
            };
            if (await journal.TryReplaceAsync(entry, next, ct))
                return new(RtnIngestOutcome.Applied, next, "applied");
        }

        throw new InvalidOperationException($"journal contention ingesting {evidence.EvidenceId}");
    }
}
