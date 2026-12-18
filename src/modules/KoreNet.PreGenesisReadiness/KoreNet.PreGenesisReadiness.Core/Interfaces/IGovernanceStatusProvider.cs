namespace KoreNet.PreGenesisReadiness.Core.Interfaces;

/// <summary>
/// Provides actual armed/autonomous state of governance systems.
/// Implementations must query real service state — no hardcoded stubs.
/// Go-Live FAILS CLOSED if provider is not registered or any check throws.
/// </summary>
public interface IGovernanceStatusProvider
{
    /// <summary>
    /// Checks whether Sentinel is armed, in Autonomous mode, and actively enforcing.
    /// Must verify: Mode == Autonomous, PolicyBoundary == FullWithHumanGate,
    /// AutoEscalate == true, AutoCaptureEvidence == true, AutoGenerateOpsPacks == true.
    /// </summary>
    Task<GovernanceSystemState> GetSentinelStateAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets the current armed/autonomous state of GBCC.
    /// </summary>
    Task<GovernanceSystemState> GetGbccStateAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets the current armed/autonomous state of KORS.
    /// </summary>
    Task<GovernanceSystemState> GetKorsStateAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets the global autonomy state — derived from all governance systems.
    /// </summary>
    Task<GlobalAutonomyState> GetGlobalAutonomyStateAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets the current Genesis sealed state.
    /// </summary>
    Task<GenesisSealedState> GetGenesisSealedStateAsync(CancellationToken ct = default);
}

/// <summary>
/// State of a single governance system (Sentinel, GBCC, or KORS).
/// </summary>
public sealed record GovernanceSystemState(
    string SystemName,
    string Mode,
    bool IsArmed,
    bool IsAutonomous,
    string Detail);

/// <summary>
/// Global autonomy state — all governance systems must be armed and autonomous.
/// </summary>
public sealed record GlobalAutonomyState(
    bool IsActive,
    bool SentinelArmed,
    bool GbccArmed,
    bool KorsArmed,
    string Detail);

/// <summary>
/// Genesis sealed state — epoch must be in SEALED terminal state.
/// </summary>
public sealed record GenesisSealedState(
    bool IsSealed,
    string? EpochId,
    string? SealHash,
    DateTime? SealedAtUtc,
    string Detail);
