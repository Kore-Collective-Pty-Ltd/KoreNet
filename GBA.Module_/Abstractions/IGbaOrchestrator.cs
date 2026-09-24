using MessagingRail.Adapters.Module.Abstractions;

namespace GBA.Module.Abstractions;

/// <summary>
/// Global Banking Automaton — the sovereign bank/authority alliance plane.
/// Read-only: it reports rail reachability and never routes, instructs or settles.
/// </summary>
public interface IGbaOrchestrator
{
    Task<GbaRailStatusReport> GetRailStatusAsync(CancellationToken ct = default);

    Task<GbaRailProbe> ProbeRailAsync(string railId, CancellationToken ct = default);

    Task<GbaCorridorHealth> GetCorridorHealthAsync(CancellationToken ct = default);

    GbaHeartbeat GetHeartbeat();
}

/// <summary>
/// A rail's measured state. <paramref name="Configured"/> false means no adapter is wired,
/// which is reported distinctly from an adapter that was probed and found unhealthy —
/// an unwired rail is unknown, not down.
/// </summary>
public record GbaRailProbe(
    string RailId,
    string RailName,
    bool Configured,
    bool? Healthy,
    double? LatencyMs,
    DateTime TimestampUtc,
    string? ErrorMessage = null);

public record GbaRailStatusReport(
    string RunId,
    DateTime TimestampUtc,
    int RailsKnown,
    int RailsConfigured,
    int RailsHealthy,
    int RailsUnhealthy,
    IReadOnlyList<GbaRailProbe> Rails);

public record GbaCorridorHealth(
    DateTime TimestampUtc,
    int CorridorsConfigured,
    int CorridorsHealthy,
    bool MeshOk,
    IReadOnlyList<string> DegradedRails);

public record GbaHeartbeat(
    string Version,
    DateTime TimestampUtc,
    int AdaptersRegistered,
    bool ReadOnly);
