namespace KoreNet.PreGenesisReadiness.Core.Interfaces;

/// <summary>
/// Provides real-time armed/autonomous status for governance systems.
/// Implementations must verify actual service state — never return hardcoded values.
/// Go-Live pipeline FAILS CLOSED if any governance system is not armed and autonomous.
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
    /// Checks whether GBCC is armed with per-bank SLA enforcement active.
    /// Must verify: service is reachable, bank profiles loaded, SLA enforcement enabled.
    /// </summary>
    Task<GovernanceSystemState> GetGbccStateAsync(CancellationToken ct = default);

    /// <summary>
    /// Checks whether KORS Go-Live orchestrator is armed and ready.
    /// Must verify: service is reachable, all 16 Go-Live sections available.
    /// </summary>
    Task<GovernanceSystemState> GetKorsStateAsync(CancellationToken ct = default);

    /// <summary>
    /// Checks whether GlobalAutonomyState is ACTIVE.
    /// Returns ACTIVE only when all three governance systems (Sentinel, GBCC, KORS)
    /// are independently verified as armed and autonomous.
    /// </summary>
    Task<GlobalAutonomyState> GetGlobalAutonomyStateAsync(CancellationToken ct = default);
}

/// <summary>
/// State of an individual governance system (Sentinel, GBCC, or KORS).
/// </summary>
public sealed record GovernanceSystemState(
    string SystemName,
    bool IsArmed,
    bool IsAutonomous,
    string Mode,
    string? Detail = null);

/// <summary>
/// Aggregate autonomy state derived from all governance systems.
/// ACTIVE only when Sentinel, GBCC, and KORS are all armed and autonomous.
/// </summary>
public sealed record GlobalAutonomyState(
    bool IsActive,
    GovernanceSystemState Sentinel,
    GovernanceSystemState Gbcc,
    GovernanceSystemState Kors,
    string? Detail = null);
