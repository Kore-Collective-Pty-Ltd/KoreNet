using System.Data.Common;

namespace KoreNet.OmegaEngine.Omega777;

/// <summary>
/// Omega777 final outbound execution boundary options. Fail-closed defaults:
/// an unset <see cref="ReleaseDigest"/>, no release trust and no mandate source
/// block every transmission.
/// </summary>
public sealed class Omega777ExecutionControlsOptions
{
    /// <summary>Expected release digest — transmissions are blocked when unset or untrusted.</summary>
    public string? ReleaseDigest { get; set; }

    /// <summary>Deployment environment label recorded on journal entries.</summary>
    public string? Environment { get; set; }

    /// <summary>
    /// Optional override for release-trust evaluation. Defaults to requiring a
    /// non-empty <see cref="ReleaseDigest"/> and <see cref="Environment"/>.
    /// </summary>
    public Func<string?, bool>? ReleaseTrustEvaluator { get; set; }

    /// <summary>
    /// Optional factory for durable SQL stores (instruction journal). When set,
    /// <see cref="IInstructionJournal"/> resolves to <see cref="SqlInstructionJournal"/>;
    /// requires migrations-sql/omega777-execution-controls.sql to be applied.
    /// </summary>
    public Func<IServiceProvider, DbConnection>? SqlConnectionFactory { get; set; }

    /// <summary>Journal override — primarily for tests; wins over SqlConnectionFactory.</summary>
    public IInstructionJournal? Journal { get; set; }

    /// <summary>Sovereign mandate source. When null every transmission is blocked (fail-closed).</summary>
    public IMandateSource? MandateSource { get; set; }

    /// <summary>OmegaSupreme route scope — routes that may carry outbound instructions.</summary>
    public ISet<string> ActivatedRoutes { get; } = new HashSet<string>(StringComparer.Ordinal);

    /// <summary>OmegaAssurance route conditions — optional async gate evaluated per instruction.</summary>
    public Func<OutboundInstruction, CancellationToken, Task<string?>>? AssuranceEvaluator { get; set; }

    /// <summary>Per-rail recovery posture for the Omega777 recovery worker.</summary>
    public List<RailRecoveryProfile> RailRecoveryProfiles { get; } = new();
}

/// <summary>Decision returned by the sovereign mandate source for one instruction.</summary>
public sealed record MandateDecision(bool Allowed, decimal? Limit, string? Reason)
{
    public static MandateDecision Permit(decimal? limit = null) => new(true, limit, null);
    public static MandateDecision Deny(string reason) => new(false, null, reason);
}

/// <summary>Sovereign mandate evaluation (OmegaSovereign.Mandate).</summary>
public interface IMandateSource
{
    Task<MandateDecision> EvaluateAsync(OutboundInstruction instruction, CancellationToken ct = default);
}

/// <summary>No mandate source configured — denies everything (fail-closed).</summary>
public sealed class UnconfiguredMandateSource : IMandateSource
{
    public Task<MandateDecision> EvaluateAsync(OutboundInstruction instruction, CancellationToken ct = default) =>
        Task.FromResult(MandateDecision.Deny(
            "OmegaSovereign.Mandate: no mandate source configured"));
}

/// <summary>
/// Static per-instruction limit mandate — used by tests and simple deployments.
/// A null limit permits any amount.
/// </summary>
public sealed class LimitMandateSource : IMandateSource
{
    private readonly decimal? _perInstructionLimit;

    public LimitMandateSource(decimal? perInstructionLimit) => _perInstructionLimit = perInstructionLimit;

    public Task<MandateDecision> EvaluateAsync(OutboundInstruction instruction, CancellationToken ct = default)
    {
        if (_perInstructionLimit is { } limit
            && instruction.Amount is { } amount
            && amount > limit)
        {
            return Task.FromResult(MandateDecision.Deny(
                $"OmegaSovereign.Mandate: amount {amount} {instruction.Currency} exceeds per-instruction limit {limit}"));
        }
        return Task.FromResult(MandateDecision.Permit(_perInstructionLimit));
    }
}
