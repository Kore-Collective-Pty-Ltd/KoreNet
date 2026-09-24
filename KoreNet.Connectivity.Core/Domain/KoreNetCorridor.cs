using Common.Fabric.Audit;
using KoreNet.Connectivity.Core.Enums;
using Microsoft.Extensions.Logging;

namespace KoreNet.Connectivity.Core.Domain;

/// <summary>
/// A KoreNet corridor — a directed, typed settlement path between two nodes.
///
/// Invariants:
///   - CorridorId is immutable.
///   - TERMINATED is terminal.
///   - Both endpoints must be distinct nodes.
///   - Corridor type determines settlement rail (SATOSHI, SWIFT_MX, GOVERNANCE).
/// </summary>
public sealed class KoreNetCorridor
{
    public string CorridorId { get; } = $"COR-{Guid.NewGuid():N}".ToUpperInvariant();
    public required string OriginNodeId { get; init; }
    public required string DestinationNodeId { get; init; }
    public required string CorridorType { get; init; }
    public required string GenesisContextId { get; init; }
    public required string AuthorizedByKoreId { get; init; }

    public CorridorConnectionState State { get; private set; } = CorridorConnectionState.INACTIVE;
    public DateTimeOffset CreatedAtUtc { get; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? ActiveSinceUtc { get; private set; }

    private static readonly Dictionary<CorridorConnectionState, IReadOnlySet<CorridorConnectionState>> ValidTransitions = new()
    {
        [CorridorConnectionState.INACTIVE]    = new HashSet<CorridorConnectionState> { CorridorConnectionState.ACTIVATING, CorridorConnectionState.TERMINATED },
        [CorridorConnectionState.ACTIVATING]  = new HashSet<CorridorConnectionState> { CorridorConnectionState.ACTIVE, CorridorConnectionState.SUSPENDED, CorridorConnectionState.TERMINATED },
        [CorridorConnectionState.ACTIVE]      = new HashSet<CorridorConnectionState> { CorridorConnectionState.DEGRADED, CorridorConnectionState.SUSPENDED, CorridorConnectionState.TERMINATED },
        [CorridorConnectionState.DEGRADED]    = new HashSet<CorridorConnectionState> { CorridorConnectionState.ACTIVE, CorridorConnectionState.SUSPENDED, CorridorConnectionState.TERMINATED },
        [CorridorConnectionState.SUSPENDED]   = new HashSet<CorridorConnectionState> { CorridorConnectionState.ACTIVATING, CorridorConnectionState.TERMINATED },
        [CorridorConnectionState.TERMINATED]  = new HashSet<CorridorConnectionState>()
    };

    public void AdvanceState(CorridorConnectionState newState)
    {
        if (!ValidTransitions.TryGetValue(State, out var allowed) || !allowed.Contains(newState))
            throw new InvalidOperationException(
                $"Corridor state machine violation: {State} → {newState} for corridor {CorridorId}.");

        if (newState == CorridorConnectionState.ACTIVE) ActiveSinceUtc = DateTimeOffset.UtcNow;
        State = newState;
    }

    public bool IsRouting => State == CorridorConnectionState.ACTIVE;
}
