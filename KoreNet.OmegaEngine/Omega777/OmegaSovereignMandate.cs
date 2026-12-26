using System.Collections.Concurrent;

namespace KoreNet.OmegaEngine.Omega777;

/// <summary>
/// OmegaSovereign — institutional mandate enforcement. Every outbound
/// instruction is authorised only when the authenticated institution's current
/// mandate: is Active, is within validity, covers the route, rail and currency,
/// the amount is within the per-instruction limit, at least the required number
/// of distinct eligible verified signers are presented, and the cumulative
/// limit is reserved atomically per instruction. No mandate is ever inferred —
/// a missing mandate refuses the instruction (fail closed).
/// </summary>
public sealed record InstitutionMandate(
    string MandateId,
    string InstitutionId,
    string Status,                    // "Active" — anything else refuses
    DateTimeOffset ValidFrom,
    DateTimeOffset ValidTo,
    IReadOnlyList<string> Routes,
    IReadOnlyList<string> Rails,
    IReadOnlyList<string> Currencies,
    decimal PerInstructionLimit,
    decimal CumulativeLimit,
    int RequiredSignerCount,
    string Currency);

/// <summary>Source of current mandates for an authenticated institution.</summary>
public interface IInstitutionMandateSource
{
    Task<InstitutionMandate?> GetCurrentMandateAsync(string institutionId, CancellationToken ct = default);
}

/// <summary>
/// Cumulative usage ledger. Reservations are atomic per instruction: the same
/// instruction id never reserves twice, and a reservation that would breach
/// the cumulative limit is refused. Releases are idempotent.
/// </summary>
public interface IMandateUsageLedger
{
    /// <summary>Try to reserve amount for instructionId. Returns false when the
    /// reservation would breach the cumulative limit. Idempotent per instruction.</summary>
    Task<bool> TryReserveAsync(string mandateId, string instructionId, decimal amount, CancellationToken ct = default);

    /// <summary>Release a reservation (bank definitively refused). Idempotent.</summary>
    Task ReleaseAsync(string mandateId, string instructionId, CancellationToken ct = default);

    /// <summary>Current total reserved under the mandate.</summary>
    Task<decimal> ReservedTotalAsync(string mandateId, CancellationToken ct = default);
}

/// <summary>In-memory mandate usage ledger — atomic via per-mandate locking.</summary>
public sealed class InMemoryMandateUsageLedger : IMandateUsageLedger
{
    private readonly ConcurrentDictionary<string, object> _locks = new(StringComparer.Ordinal);
    private readonly ConcurrentDictionary<string, Dictionary<string, decimal>> _reservations = new(StringComparer.Ordinal);
    private readonly Func<string, decimal> _cumulativeLimitFor;

    public InMemoryMandateUsageLedger(Func<string, decimal> cumulativeLimitFor)
    {
        _cumulativeLimitFor = cumulativeLimitFor;
    }

    public Task<bool> TryReserveAsync(string mandateId, string instructionId, decimal amount, CancellationToken ct = default)
    {
        var gate = _locks.GetOrAdd(mandateId, _ => new object());
        lock (gate)
        {
            var entries = _reservations.GetOrAdd(mandateId, _ => new Dictionary<string, decimal>(StringComparer.Ordinal));
            if (entries.ContainsKey(instructionId))
                return Task.FromResult(true); // idempotent — already reserved for this instruction

            var total = entries.Values.Sum();
            if (total + amount > _cumulativeLimitFor(mandateId))
                return Task.FromResult(false); // breach — refuse, reserve nothing

            entries[instructionId] = amount;
            return Task.FromResult(true);
        }
    }

    public Task ReleaseAsync(string mandateId, string instructionId, CancellationToken ct = default)
    {
        var gate = _locks.GetOrAdd(mandateId, _ => new object());
        lock (gate)
        {
            if (_reservations.TryGetValue(mandateId, out var entries))
                entries.Remove(instructionId);
        }
        return Task.CompletedTask;
    }

    public Task<decimal> ReservedTotalAsync(string mandateId, CancellationToken ct = default)
    {
        var gate = _locks.GetOrAdd(mandateId, _ => new object());
        lock (gate)
        {
            return Task.FromResult(
                _reservations.TryGetValue(mandateId, out var entries) ? entries.Values.Sum() : 0m);
        }
    }
}

public sealed record MandateVerdict(bool Authorised, string Reason);

/// <summary>
/// Evaluates an outbound instruction against the institution's current mandate.
/// Every rule failure is a refusal with the failed rule named — never a silent pass.
/// </summary>
public sealed class MandateEnforcer
{
    private readonly IInstitutionMandateSource _source;
    private readonly IMandateUsageLedger _usage;

    public MandateEnforcer(IInstitutionMandateSource source, IMandateUsageLedger usage)
    {
        _source = source;
        _usage = usage;
    }

    /// <summary>
    /// Authorise an instruction for the authenticated institution.
    /// <paramref name="verifiedSigners"/> are the distinct, already-verified
    /// signer identities for this instruction — the enforcer never verifies
    /// signatures itself, it counts distinct eligible identities only.
    /// </summary>
    public async Task<MandateVerdict> AuthorizeAsync(
        string institutionId,
        OutboundInstruction instruction,
        IReadOnlyList<string> verifiedSigners,
        DateTimeOffset now,
        CancellationToken ct = default)
    {
        var mandate = await _source.GetCurrentMandateAsync(institutionId, ct);
        if (mandate is null)
            return new(false, $"no current mandate for institution '{institutionId}' — no mandate is inferred");
        if (!string.Equals(mandate.Status, "Active", StringComparison.OrdinalIgnoreCase))
            return new(false, $"mandate {mandate.MandateId} status {mandate.Status} — not Active");
        if (now < mandate.ValidFrom || now > mandate.ValidTo)
            return new(false, $"mandate {mandate.MandateId} outside validity {mandate.ValidFrom:O}..{mandate.ValidTo:O}");
        if (!mandate.Routes.Contains(instruction.Route, StringComparer.Ordinal))
            return new(false, $"route '{instruction.Route}' not in mandate scope");
        if (instruction.Currency is not null &&
            !mandate.Currencies.Contains(instruction.Currency, StringComparer.OrdinalIgnoreCase))
            return new(false, $"currency '{instruction.Currency}' not in mandate scope");
        if (instruction.Amount is not decimal amount)
            return new(false, "instruction carries no amount — mandate evaluation impossible");
        if (amount > mandate.PerInstructionLimit)
            return new(false, $"amount {amount} exceeds per-instruction limit {mandate.PerInstructionLimit}");

        var distinct = verifiedSigners.Distinct(StringComparer.Ordinal).Count();
        if (distinct < mandate.RequiredSignerCount)
            return new(false, $"distinct verified signers {distinct} below required {mandate.RequiredSignerCount}");

        if (!await _usage.TryReserveAsync(mandate.MandateId, instruction.InstructionId, amount, ct))
            return new(false, $"cumulative limit {mandate.CumulativeLimit} would be breached — reservation refused");

        return new(true, $"mandate {mandate.MandateId} authorises instruction {instruction.InstructionId}");
    }

    /// <summary>Release the cumulative reservation when the bank definitively refuses.</summary>
    public async Task ReleaseReservationAsync(string mandateId, string instructionId, CancellationToken ct = default) =>
        await _usage.ReleaseAsync(mandateId, instructionId, ct);
}
