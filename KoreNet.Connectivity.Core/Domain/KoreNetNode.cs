using KoreNet.Connectivity.Core.Enums;

namespace KoreNet.Connectivity.Core.Domain;

/// <summary>
/// A KoreNet network node — a registered, certified participant in the KoreNet connectivity layer.
///
/// Invariants:
///   - NodeId is immutable once assigned.
///   - CertificateThumbprint is set at CERTIFIED state and never changed.
///   - DECOMMISSIONED is terminal.
///   - All state changes go through AdvanceState().
/// </summary>
public sealed class KoreNetNode
{
    public string NodeId { get; } = $"NODE-{Guid.NewGuid():N}".ToUpperInvariant();
    public required string KoreId { get; init; }
    public required string DisplayName { get; init; }
    public required NodeType NodeType { get; init; }
    public required string GenesisContextId { get; init; }

    public NodeState State { get; private set; } = NodeState.UNREGISTERED;
    public string? CertificateThumbprint { get; private set; }
    public string? Endpoint { get; private set; }
    public DateTimeOffset RegisteredAtUtc { get; private set; }
    public DateTimeOffset? CertifiedAtUtc { get; private set; }
    public DateTimeOffset? ActiveSinceUtc { get; private set; }
    public DateTimeOffset CreatedAtUtc { get; } = DateTimeOffset.UtcNow;

    private static readonly Dictionary<NodeState, IReadOnlySet<NodeState>> ValidTransitions = new()
    {
        [NodeState.UNREGISTERED]   = new HashSet<NodeState> { NodeState.REGISTERED },
        [NodeState.REGISTERED]     = new HashSet<NodeState> { NodeState.CERTIFIED, NodeState.DECOMMISSIONED },
        [NodeState.CERTIFIED]      = new HashSet<NodeState> { NodeState.CONNECTED, NodeState.SUSPENDED, NodeState.DECOMMISSIONED },
        [NodeState.CONNECTED]      = new HashSet<NodeState> { NodeState.AUTHENTICATED, NodeState.SUSPENDED, NodeState.DECOMMISSIONED },
        [NodeState.AUTHENTICATED]  = new HashSet<NodeState> { NodeState.ACTIVE, NodeState.SUSPENDED, NodeState.DECOMMISSIONED },
        [NodeState.ACTIVE]         = new HashSet<NodeState> { NodeState.SUSPENDED, NodeState.DECOMMISSIONED },
        [NodeState.SUSPENDED]      = new HashSet<NodeState> { NodeState.CERTIFIED, NodeState.CONNECTED, NodeState.AUTHENTICATED, NodeState.ACTIVE, NodeState.DECOMMISSIONED },
        [NodeState.DECOMMISSIONED] = new HashSet<NodeState>()
    };

    public void AdvanceState(
        NodeState newState,
        string authorizedByKoreId,
        string? certificateThumbprint = null,
        string? endpoint = null)
    {
        if (!ValidTransitions.TryGetValue(State, out var allowed) || !allowed.Contains(newState))
            throw new InvalidOperationException(
                $"Node state machine violation: {State} → {newState} is not valid for node {NodeId}.");

        if (newState == NodeState.REGISTERED) RegisteredAtUtc = DateTimeOffset.UtcNow;
        if (newState == NodeState.CERTIFIED)
        {
            CertificateThumbprint = certificateThumbprint
                ?? throw new ArgumentException("CertificateThumbprint required when certifying a node.", nameof(certificateThumbprint));
            CertifiedAtUtc = DateTimeOffset.UtcNow;
        }
        if (endpoint is not null) Endpoint = endpoint;
        if (newState == NodeState.ACTIVE) ActiveSinceUtc = DateTimeOffset.UtcNow;

        State = newState;
    }

    public bool IsOperational => State == NodeState.ACTIVE;
}

/// <summary>
/// A KoreNet session between two nodes.
/// </summary>
public sealed class KoreNetSession
{
    public string SessionId { get; } = $"SES-{Guid.NewGuid():N}".ToUpperInvariant();
    public required string InitiatorNodeId { get; init; }
    public required string ResponderNodeId { get; init; }
    public required string CorrelationId { get; init; }

    public SessionState State { get; private set; } = SessionState.INITIATED;
    public DateTimeOffset CreatedAtUtc { get; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? ActiveSinceUtc { get; private set; }
    public DateTimeOffset? TerminatedAtUtc { get; private set; }
    public string? TerminationReason { get; private set; }

    private static readonly Dictionary<SessionState, IReadOnlySet<SessionState>> ValidTransitions = new()
    {
        [SessionState.INITIATED]     = new HashSet<SessionState> { SessionState.HANDSHAKING, SessionState.TERMINATED },
        [SessionState.HANDSHAKING]   = new HashSet<SessionState> { SessionState.ESTABLISHED, SessionState.TERMINATED },
        [SessionState.ESTABLISHED]   = new HashSet<SessionState> { SessionState.AUTHENTICATED, SessionState.TERMINATED, SessionState.EXPIRED },
        [SessionState.AUTHENTICATED] = new HashSet<SessionState> { SessionState.ACTIVE, SessionState.TERMINATED, SessionState.EXPIRED },
        [SessionState.ACTIVE]        = new HashSet<SessionState> { SessionState.TERMINATED, SessionState.EXPIRED },
        [SessionState.TERMINATED]    = new HashSet<SessionState>(),
        [SessionState.EXPIRED]       = new HashSet<SessionState>()
    };

    public void AdvanceState(SessionState newState, string? terminationReason = null)
    {
        if (!ValidTransitions.TryGetValue(State, out var allowed) || !allowed.Contains(newState))
            throw new InvalidOperationException(
                $"Session state machine violation: {State} → {newState} is not valid for session {SessionId}.");

        if (newState == SessionState.ACTIVE) ActiveSinceUtc = DateTimeOffset.UtcNow;
        if (newState is SessionState.TERMINATED or SessionState.EXPIRED)
        {
            TerminatedAtUtc = DateTimeOffset.UtcNow;
            TerminationReason = terminationReason;
        }

        State = newState;
    }

    public bool IsActive => State == SessionState.ACTIVE;
}
