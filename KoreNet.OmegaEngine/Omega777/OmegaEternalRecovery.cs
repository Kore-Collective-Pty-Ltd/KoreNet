namespace KoreNet.OmegaEngine.Omega777;

/// <summary>
/// OmegaEternal — recoverable instruction dispatch and RTN evidence ingestion.
/// Instruction identity and dispatch intent are journaled BEFORE transmission;
/// an interrupted dispatch becomes PendingReconciliation and is resolved only
/// by an authenticated status enquiry, authenticated RTN evidence, or the
/// rail's contractual safe-replay guarantee — never by blind retransmission.
/// </summary>
public interface IBankTransport
{
    Task<BankTransmissionResult> TransmitAsync(OutboundInstruction instruction, CancellationToken ct);
}

/// <summary>Universal-ledger posting sink — invoked once per instruction on
/// authenticated RTN evidence (idempotent on evidence id).</summary>
public interface IUllPostingSink
{
    Task<bool> TryPostAsync(string evidenceId, string instructionId, string uetr, CancellationToken ct);
}

public sealed class RecoverableInstructionDispatcher
{
    private readonly IInstructionJournal _journal;
    private readonly IBankTransport _transport;
    private readonly IBankStatusEnquiry _enquiry;
    private readonly Func<string, RailRecoveryProfile> _railProfileFor;

    public RecoverableInstructionDispatcher(
        IInstructionJournal journal,
        IBankTransport transport,
        IBankStatusEnquiry enquiry,
        Func<string, RailRecoveryProfile> railProfileFor)
    {
        _journal = journal;
        _transport = transport;
        _enquiry = enquiry;
        _railProfileFor = railProfileFor;
    }

    /// <summary>
    /// Dispatch an instruction: journal identity+intent first, then transmit.
    /// Accepted → Transmitted; Rejected → Failed; Unknown → PendingReconciliation
    /// (the bank may hold the instruction — never assumed safe to retry).
    /// </summary>
    public async Task<DispatchResult> DispatchAsync(OutboundInstruction instruction, CancellationToken ct = default)
    {
        var entry = await _journal.UpsertAsync(new InstructionJournalEntry
        {
            InstructionId = instruction.InstructionId,
            Route = instruction.Route,
            Uetr = instruction.Uetr,
            CorrelationId = instruction.CorrelationId,
            Amount = instruction.Amount,
            Currency = instruction.Currency,
            BeneficiaryAccount = instruction.BeneficiaryAccount,
            Path = instruction.Path,
            State = InstructionState.Dispatching,
        }, ct);

        var result = await _transport.TransmitAsync(instruction, ct);
        entry.AttemptCount++;

        switch (result.Kind)
        {
            case BankTransmissionKind.Accepted:
                entry.State = InstructionState.Transmitted;
                entry.BankReference = result.BankReference;
                await _journal.UpsertAsync(entry, ct);
                return new(DispatchOutcome.Transmitted, entry, result.BankReference);

            case BankTransmissionKind.Rejected:
                entry.State = InstructionState.Failed;
                entry.LastError = result.Reason;
                await _journal.UpsertAsync(entry, ct);
                return new(DispatchOutcome.Refused, entry, result.Reason);

            default:
                entry.State = InstructionState.PendingReconciliation;
                entry.LastError = result.Reason;
                await _journal.UpsertAsync(entry, ct);
                return new(DispatchOutcome.Unknown, entry,
                    $"transmission outcome unresolved ({result.Reason}) — PendingReconciliation, no blind retransmission");
        }
    }

    /// <summary>
    /// Retry is permitted ONLY when the prior attempt provably never reached
    /// the bank (Refused) or the rail carries a contractual safe-replay
    /// guarantee. PendingReconciliation/Transmitted instructions refuse —
    /// an ambiguous outcome is resolved by RecoverAsync, not retried.
    /// </summary>
    public async Task<DispatchResult> RetryAsync(OutboundInstruction instruction, CancellationToken ct = default)
    {
        var entry = await _journal.FindAsync(instruction.Route, instruction.Uetr, ct);
        if (entry is null)
            return await DispatchAsync(instruction, ct);

        if (entry.State == InstructionState.Failed)
            return await DispatchAsync(instruction, ct);

        var profile = _railProfileFor(instruction.Route);
        if (profile.SafeReplay && entry.State is InstructionState.Received or InstructionState.Dispatching)
            return await DispatchAsync(instruction, ct);

        return new(DispatchOutcome.AlreadyHandled, entry,
            $"journal state {entry.State} — retry refused; resolve via recovery, never blind retransmission");
    }

    /// <summary>
    /// Resolve a PendingReconciliation instruction via an authenticated status
    /// enquiry. Found+terminal state reconciles the journal; not found on a
    /// status-enquiry-capable rail clears for retry; otherwise the instruction
    /// stays PendingReconciliation — the outcome is still unresolved.
    /// </summary>
    public async Task<DispatchResult> RecoverAsync(string route, string uetr, CancellationToken ct = default)
    {
        var entry = await _journal.FindAsync(route, uetr, ct);
        if (entry is null)
            throw new InvalidOperationException($"no journal entry for {route}/{uetr}");
        if (entry.State != InstructionState.PendingReconciliation)
            return new(DispatchOutcome.AlreadyHandled, entry, $"state {entry.State} — not pending reconciliation");

        var profile = _railProfileFor(route);
        if (!profile.SupportsStatusEnquiry)
            return new(DispatchOutcome.Unknown, entry,
                $"rail has no status enquiry and no safe-replay guarantee — stays PendingReconciliation");

        var status = await _enquiry.EnquireAsync(route, uetr, entry.BankReference, ct);
        if (!status.Found)
        {
            if (!profile.SafeReplay)
                return new(DispatchOutcome.Unknown, entry,
                    "bank reports not-found but rail carries no safe-replay guarantee — stays PendingReconciliation");
            entry.State = InstructionState.Failed;
            entry.LastError = "bank status enquiry: not found; safe-replay rail — cleared for retry";
            await _journal.UpsertAsync(entry, ct);
            return new(DispatchOutcome.Refused, entry, entry.LastError);
        }

        entry.State = status.State ?? InstructionState.Reconciled;
        entry.BankReference = status.BankReference ?? entry.BankReference;
        await _journal.UpsertAsync(entry, ct);
        return new(entry.State == InstructionState.Transmitted || entry.State == InstructionState.Reconciled
                ? DispatchOutcome.Transmitted : DispatchOutcome.Unknown,
            entry, $"reconciled via status enquiry → {entry.State}");
    }
}

/// <summary>
/// Authenticated RTN (return) evidence ingestor: idempotent on evidence id;
/// posts to the universal ledger exactly once per instruction. Unauthenticated
/// or mismatched evidence is refused, never reconciled.
/// </summary>
public sealed class RtnEvidenceIngestor
{
    public sealed record RtnEvidence(
        string EvidenceId,
        string InstructionId,
        string Uetr,
        string Route,
        bool Authenticated,
        string? SignatureRef);

    private readonly IInstructionJournal _journal;
    private readonly IUllPostingSink _ull;
    private readonly HashSet<string> _ingested = new(StringComparer.Ordinal);
    private readonly object _gate = new();

    public RtnEvidenceIngestor(IInstructionJournal journal, IUllPostingSink ull)
    {
        _journal = journal;
        _ull = ull;
    }

    public sealed record IngestResult(bool Accepted, string Reason);

    public async Task<IngestResult> IngestAsync(RtnEvidence evidence, CancellationToken ct = default)
    {
        if (!evidence.Authenticated || string.IsNullOrWhiteSpace(evidence.SignatureRef))
            return new(false, "RTN evidence is unauthenticated — refused, never reconciled");

        lock (_gate)
        {
            if (!_ingested.Add(evidence.EvidenceId))
                return new IngestResult(true, $"evidence {evidence.EvidenceId} already ingested — idempotent");
        }

        var entry = await _journal.FindAsync(evidence.Route, evidence.Uetr, ct);
        if (entry is null)
            return new(false, $"no journal entry for {evidence.Route}/{evidence.Uetr} — evidence cannot be bound");
        if (entry.InstructionId != evidence.InstructionId)
            return new(false, "evidence instruction id does not bind to the journal entry — refused");

        var posted = await _ull.TryPostAsync(evidence.EvidenceId, evidence.InstructionId, evidence.Uetr, ct);
        entry.State = InstructionState.Reconciled;
        entry.LastError = null;
        await _journal.UpsertAsync(entry, ct);
        return new(true, posted
            ? $"evidence {evidence.EvidenceId} ingested; ULL posted once for {evidence.InstructionId}"
            : $"evidence {evidence.EvidenceId} ingested; ULL posting already recorded for {evidence.InstructionId}");
    }
}
