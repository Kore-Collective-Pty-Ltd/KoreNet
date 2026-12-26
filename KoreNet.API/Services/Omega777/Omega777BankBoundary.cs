using KoreNet.OmegaEngine.Omega777;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Omega777;

/// <summary>
/// Omega777 final outbound execution boundary for bank rails. Every outbound
/// ISO 20022 instruction passes through here before the bank API is touched:
///
///   OmegaSupreme.RouteActivation → OmegaAssurance route conditions →
///   OmegaSovereign.Mandate → OmegaEternal journal dedupe → transmit.
///
/// Fail-closed by construction: an unset release digest, an untrusted release,
/// an unactivated route, a missing/denying mandate or an unresolved prior
/// attempt all block transmission. A transmission whose outcome is unknown is
/// NEVER blindly resent — the journal records it and the recovery worker
/// resolves it through the bank status enquiry.
/// </summary>
public class Omega777BankBoundary
{
    /// <summary>Rail family for the H2H ISO 20022 bank boundaries.</summary>
    public const string Rail = "H2H-ISO20022";

    public const string FnbRoute = "FNB-ISO20022-H2H";
    public const string StandardBankRoute = "STANDARD-BANK-ISO20022-H2H";
    public const string CapitecRoute = "CAPITEC-ISO20022-H2H";

    private readonly Omega777ExecutionControlsOptions _options;
    private readonly IInstructionJournal _journal;
    private readonly IMandateSource _mandate;
    private readonly IOutboundInstructionContext _context;
    private readonly ILogger<Omega777BankBoundary> _logger;

    public Omega777BankBoundary(
        Omega777ExecutionControlsOptions options,
        IInstructionJournal journal,
        IMandateSource mandate,
        IOutboundInstructionContext context,
        ILogger<Omega777BankBoundary> logger)
    {
        _options = options;
        _journal = journal;
        _mandate = mandate;
        _context = context;
        _logger = logger;
    }

    /// <summary>Map a route to its rail family for recovery-profile lookup.</summary>
    public static string RailFor(string route) =>
        route is FnbRoute or StandardBankRoute or CapitecRoute ? Rail : route;

    /// <summary>Build an outbound instruction for the given bank route.</summary>
    public OutboundInstruction Build(
        string route,
        string uetr,
        string? correlationId,
        decimal? amount,
        string? currency,
        string? beneficiaryAccount,
        ExecutionPath path) =>
        new(
            InstructionId: Guid.NewGuid().ToString("N"),
            Route: route,
            Uetr: uetr,
            CorrelationId: correlationId,
            Amount: amount,
            Currency: currency,
            BeneficiaryAccount: beneficiaryAccount,
            Path: path);

    /// <summary>
    /// Dispatch an instruction through the bank transport. Pre-flight controls
    /// run before the journal entry is marked dispatching; the transport
    /// delegate is invoked at most once per unresolved instruction.
    /// </summary>
    public async Task<DispatchResult> DispatchAsync(
        OutboundInstruction instruction,
        Func<CancellationToken, Task<BankTransmissionResult>> transmit,
        CancellationToken ct = default)
    {
        // OmegaEternal journal: dedupe on (route, uetr) before any control runs
        // so a resubmission of an already-transmitted instruction is answered
        // from the journal without touching the bank again.
        var existing = await _journal.FindAsync(instruction.Route, instruction.Uetr, ct);
        if (existing is not null)
        {
            if (existing.State is InstructionState.Transmitted or InstructionState.Reconciled)
            {
                return new DispatchResult(DispatchOutcome.AlreadyHandled, existing);
            }
            if (existing.State is InstructionState.Dispatching or InstructionState.Unknown)
            {
                // A prior attempt's outcome is unresolved — never retransmit blindly.
                return new DispatchResult(
                    DispatchOutcome.Unknown,
                    existing,
                    $"prior transmission for uetr {instruction.Uetr} is unresolved (state {existing.State}); " +
                    "recovery must resolve it before any resend");
            }
        }

        var entry = existing ?? new InstructionJournalEntry
        {
            InstructionId = instruction.InstructionId,
            Route = instruction.Route,
            Uetr = instruction.Uetr,
            CorrelationId = instruction.CorrelationId,
            Amount = instruction.Amount,
            Currency = instruction.Currency,
            BeneficiaryAccount = instruction.BeneficiaryAccount,
            Path = instruction.Path,
            CallerId = _context.CallerId,
            CreatedAt = DateTimeOffset.UtcNow,
        };
        entry.Amount = instruction.Amount;
        entry.Currency = instruction.Currency;
        entry.BeneficiaryAccount = instruction.BeneficiaryAccount;
        entry.CorrelationId = instruction.CorrelationId ?? entry.CorrelationId;
        entry.UpdatedAt = DateTimeOffset.UtcNow;

        // Release trust — an unset digest or untrusted release blocks everything.
        var trusted = _options.ReleaseTrustEvaluator?.Invoke(_options.ReleaseDigest)
            ?? (!string.IsNullOrWhiteSpace(_options.ReleaseDigest)
                && !string.IsNullOrWhiteSpace(_options.Environment));
        if (!trusted)
        {
            return await BlockAsync(entry, ct,
                "Omega777.ReleaseTrust: release digest/environment missing or untrusted — transmission blocked");
        }

        // OmegaSupreme route scope.
        if (!_options.ActivatedRoutes.Contains(instruction.Route))
        {
            return await BlockAsync(entry, ct,
                $"OmegaSupreme.RouteActivation: route {instruction.Route} is not activated");
        }

        // OmegaAssurance route conditions.
        if (_options.AssuranceEvaluator is { } assurance)
        {
            var assuranceFailure = await assurance(instruction, ct);
            if (assuranceFailure is not null)
            {
                return await BlockAsync(entry, ct,
                    $"OmegaAssurance.RouteConditions: {assuranceFailure}");
            }
        }

        // OmegaSovereign mandate.
        var mandate = await _mandate.EvaluateAsync(instruction, ct);
        if (!mandate.Allowed)
        {
            return await BlockAsync(entry, ct,
                mandate.Reason ?? "OmegaSovereign.Mandate: instruction denied by sovereign mandate");
        }

        // Dispatch.
        entry.State = InstructionState.Dispatching;
        entry.AttemptCount++;
        entry.LastError = null;
        await _journal.UpsertAsync(entry, ct);

        BankTransmissionResult tx;
        try
        {
            tx = await transmit(ct);
        }
        catch (Exception ex)
        {
            // Transport threw — the bank may hold the instruction. Never fail over.
            entry.State = InstructionState.Unknown;
            entry.LastError = $"transport exception: {ex.Message}";
            await _journal.UpsertAsync(entry, ct);
            _logger.LogError(ex,
                "Omega777 dispatch transport exception for uetr {Uetr} on route {Route}; outcome unknown, reservation must be held",
                instruction.Uetr, instruction.Route);
            return new DispatchResult(DispatchOutcome.Unknown, entry, entry.LastError);
        }

        switch (tx.Kind)
        {
            case BankTransmissionKind.Accepted:
                entry.State = InstructionState.Transmitted;
                entry.BankReference = tx.BankReference;
                entry.LastError = null;
                await _journal.UpsertAsync(entry, ct);
                return new DispatchResult(DispatchOutcome.Transmitted, entry);

            case BankTransmissionKind.Rejected:
                entry.State = InstructionState.Failed;
                entry.LastError = tx.Reason ?? "bank refused the instruction";
                await _journal.UpsertAsync(entry, ct);
                return new DispatchResult(DispatchOutcome.Refused, entry, entry.LastError);

            default:
                entry.State = InstructionState.Unknown;
                entry.LastError = tx.Reason ?? "bank outcome unknown after transmission";
                await _journal.UpsertAsync(entry, ct);
                _logger.LogWarning(
                    "Omega777 dispatch outcome unknown for uetr {Uetr} on route {Route}: {Reason}; reservation held pending reconciliation",
                    instruction.Uetr, instruction.Route, entry.LastError);
                return new DispatchResult(DispatchOutcome.Unknown, entry, entry.LastError);
        }
    }

    /// <summary>
    /// Whether a held treasury reservation may be released for this dispatch
    /// outcome — only when the bank provably never received the instruction.
    /// </summary>
    public static bool MayReleaseReservation(DispatchResult dispatch) =>
        dispatch.Outcome is DispatchOutcome.Refused or DispatchOutcome.Blocked
        || (dispatch.Outcome == DispatchOutcome.AlreadyHandled
            && dispatch.Entry.State == InstructionState.Failed);

    /// <summary>Human-readable description of a dispatch outcome for error surfaces.</summary>
    public static string Describe(DispatchResult dispatch)
    {
        var detail = dispatch.Detail ?? dispatch.Entry.LastError;
        return $"omega777:{dispatch.Outcome} route={dispatch.Entry.Route} uetr={dispatch.Entry.Uetr} " +
               $"state={dispatch.Entry.State}" + (detail is null ? string.Empty : $" — {detail}");
    }

    private async Task<DispatchResult> BlockAsync(
        InstructionJournalEntry entry, CancellationToken ct, string reason)
    {
        entry.State = InstructionState.Failed;
        entry.LastError = reason;
        await _journal.UpsertAsync(entry, ct);
        _logger.LogWarning(
            "Omega777 dispatch blocked for uetr {Uetr} on route {Route}: {Reason}",
            entry.Uetr, entry.Route, reason);
        return new DispatchResult(DispatchOutcome.Blocked, entry, reason);
    }
}
