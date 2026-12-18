using System.Collections.Concurrent;

namespace KoreNet.OmegaEngine.Omega777;

public enum MandateStatus { Active, Suspended, Revoked }

/// <summary>
/// An institution's execution mandate as issued by the mandate authority.
/// Every scope is explicit: an empty route/rail/currency set authorises
/// nothing, and nothing is ever inferred from a missing field.
/// </summary>
public sealed record InstitutionMandate(
    string MandateId,
    string InstitutionId,
    MandateStatus Status,
    DateTimeOffset ValidFromUtc,
    DateTimeOffset ValidToUtc,
    IReadOnlySet<string> Routes,
    IReadOnlySet<string> Rails,
    IReadOnlySet<string> Currencies,
    decimal PerInstructionLimit,
    decimal? CumulativeLimit,
    int RequiredSigners,
    IReadOnlySet<string> EligibleSigners,
    long Version);

/// <summary>Reads the institution's current mandates from the mandate authority.</summary>
public interface IInstitutionMandateSource
{
    Task<IReadOnlyList<InstitutionMandate>> GetCurrentAsync(string institutionId, CancellationToken ct = default);
}

/// <summary>Fail-closed default: no mandate source is configured, so nothing is authorised.</summary>
public sealed class NoMandateSource : IInstitutionMandateSource
{
    public Task<IReadOnlyList<InstitutionMandate>> GetCurrentAsync(string institutionId, CancellationToken ct = default) =>
        Task.FromResult<IReadOnlyList<InstitutionMandate>>([]);
}

/// <summary>Thread-safe in-memory mandate source; revocation takes effect on the next read.</summary>
public sealed class InMemoryInstitutionMandateSource : IInstitutionMandateSource
{
    private readonly ConcurrentDictionary<string, InstitutionMandate> _mandates = new(StringComparer.Ordinal);

    public void Put(InstitutionMandate mandate) => _mandates[mandate.MandateId] = mandate;

    public void SetStatus(string mandateId, MandateStatus status) =>
        _mandates.AddOrUpdate(mandateId,
            _ => throw new KeyNotFoundException(mandateId),
            (_, m) => m with { Status = status, Version = m.Version + 1 });

    public Task<IReadOnlyList<InstitutionMandate>> GetCurrentAsync(string institutionId, CancellationToken ct = default) =>
        Task.FromResult<IReadOnlyList<InstitutionMandate>>(
            _mandates.Values.Where(m => string.Equals(m.InstitutionId, institutionId, StringComparison.Ordinal)).ToList());
}

public enum MandateReservationOutcome { Reserved, AlreadyReserved, LimitExhausted }

/// <summary>
/// Cumulative mandate usage. Reservations are idempotent per instruction (a
/// retry of the same TRN never counts twice) and atomic per mandate, so
/// concurrent instructions cannot jointly exceed the limit.
/// </summary>
public interface IMandateUsageLedger
{
    Task<MandateReservationOutcome> TryReserveAsync(
        string mandateId, string instructionId, decimal amount, decimal limit, CancellationToken ct = default);

    Task ReleaseAsync(string mandateId, string instructionId, CancellationToken ct = default);

    Task<decimal> UsedAsync(string mandateId, CancellationToken ct = default);
}

public sealed class InMemoryMandateUsageLedger : IMandateUsageLedger
{
    private readonly object _lock = new();
    private readonly Dictionary<string, Dictionary<string, decimal>> _reservations = new(StringComparer.Ordinal);

    public Task<MandateReservationOutcome> TryReserveAsync(
        string mandateId, string instructionId, decimal amount, decimal limit, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (!_reservations.TryGetValue(mandateId, out var byInstruction))
                _reservations[mandateId] = byInstruction = new Dictionary<string, decimal>(StringComparer.Ordinal);
            if (byInstruction.ContainsKey(instructionId))
                return Task.FromResult(MandateReservationOutcome.AlreadyReserved);
            if (byInstruction.Values.Sum() + amount > limit)
                return Task.FromResult(MandateReservationOutcome.LimitExhausted);
            byInstruction[instructionId] = amount;
            return Task.FromResult(MandateReservationOutcome.Reserved);
        }
    }

    public Task ReleaseAsync(string mandateId, string instructionId, CancellationToken ct = default)
    {
        lock (_lock)
        {
            if (_reservations.TryGetValue(mandateId, out var byInstruction))
                byInstruction.Remove(instructionId);
        }
        return Task.CompletedTask;
    }

    public Task<decimal> UsedAsync(string mandateId, CancellationToken ct = default)
    {
        lock (_lock)
            return Task.FromResult(_reservations.TryGetValue(mandateId, out var b) ? b.Values.Sum() : 0m);
    }
}

public sealed record MandateDecision(ControlDecision Decision, string? MandateId);

/// <summary>
/// OmegaSovereign — validates the authenticated institution's current
/// mandate against the instruction at the final outbound boundary. Platform
/// entitlement and release GO are irrelevant here: an instruction outside the
/// mandate is refused regardless of who submits it or by which path.
/// </summary>
public sealed class MandateEnforcer(IInstitutionMandateSource source, IMandateUsageLedger usage)
{
    public async Task<MandateDecision> AuthorizeAsync(
        OutboundInstruction instruction, DateTimeOffset nowUtc, CancellationToken ct = default)
    {
        const string control = Omega777Controls.SovereignMandate;
        if (string.IsNullOrWhiteSpace(instruction.AuthenticatedInstitutionId))
            return new(ControlDecision.Deny(control, "institution not authenticated"), null);

        var mandates = (await source.GetCurrentAsync(instruction.AuthenticatedInstitutionId, ct))
            .Where(m => string.Equals(m.InstitutionId, instruction.AuthenticatedInstitutionId, StringComparison.Ordinal))
            .ToList();
        if (mandates.Count == 0)
            return new(ControlDecision.Deny(control, "no mandate on record for the authenticated institution"), null);

        // The mandate scoped to this route is the authority to judge; report its failure, not a generic one.
        var reasons = new List<string>();
        foreach (var mandate in mandates.OrderByDescending(m => m.Routes.Contains(instruction.RouteId)))
        {
            var reason = StaticViolation(mandate, instruction, nowUtc);
            if (reason is not null)
            {
                reasons.Add($"{mandate.MandateId}: {reason}");
                continue;
            }

            if (mandate.CumulativeLimit is { } limit)
            {
                var outcome = await usage.TryReserveAsync(
                    mandate.MandateId, instruction.InstructionId, instruction.Amount, limit, ct);
                if (outcome == MandateReservationOutcome.LimitExhausted)
                    return new(ControlDecision.Deny(Omega777Controls.SovereignCumulativeLimit,
                        $"{mandate.MandateId}: cumulative limit would be exceeded"), mandate.MandateId);
            }
            return new(ControlDecision.Allow(control), mandate.MandateId);
        }

        return new(ControlDecision.Deny(control, reasons[0]), null);
    }

    public Task ReleaseAsync(string mandateId, string instructionId, CancellationToken ct = default) =>
        usage.ReleaseAsync(mandateId, instructionId, ct);

    private static string? StaticViolation(InstitutionMandate m, OutboundInstruction i, DateTimeOffset now)
    {
        if (m.Status == MandateStatus.Revoked) return "mandate revoked";
        if (m.Status != MandateStatus.Active) return $"mandate {m.Status.ToString().ToLowerInvariant()}";
        if (now < m.ValidFromUtc || now >= m.ValidToUtc) return "mandate outside its validity period";
        if (!m.Routes.Contains(i.RouteId)) return $"route {i.RouteId} not authorised by mandate";
        if (!m.Rails.Contains(i.Rail, StringComparer.OrdinalIgnoreCase)) return $"rail {i.Rail} not authorised by mandate";
        if (!m.Currencies.Contains(i.Currency, StringComparer.Ordinal)) return $"currency {i.Currency} not authorised by mandate";
        if (i.Amount > m.PerInstructionLimit) return "amount exceeds the per-instruction limit";
        var signers = i.VerifiedSigners.Distinct(StringComparer.Ordinal).Count(m.EligibleSigners.Contains);
        if (signers < m.RequiredSigners) return $"required signers not met: {signers} of {m.RequiredSigners}";
        return null;
    }
}
