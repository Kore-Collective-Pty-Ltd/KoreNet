namespace KoreNet.Connectivity.Core.Enums;

// ══════════════════════════════════════════════════════════════════════════════
// KORENET NODE & SESSION STATE MACHINES
//
// Node lifecycle:
//   UNREGISTERED → REGISTERED → CERTIFIED → CONNECTED → AUTHENTICATED → ACTIVE
//   + SUSPENDED (reversible) + DECOMMISSIONED (terminal)
//
// Session lifecycle:
//   INITIATED → HANDSHAKING → ESTABLISHED → AUTHENTICATED → ACTIVE
//   + TERMINATED (terminal) + EXPIRED (terminal)
// ══════════════════════════════════════════════════════════════════════════════

/// <summary>State of a KoreNet network node.</summary>
public enum NodeState
{
    /// <summary>Node record exists but has not yet been registered.</summary>
    UNREGISTERED = 0,

    /// <summary>Node has submitted registration; awaiting certificate binding.</summary>
    REGISTERED = 1,

    /// <summary>Certificate bound; node is certified but not yet connected.</summary>
    CERTIFIED = 2,

    /// <summary>Node has established a network connection (transport layer).</summary>
    CONNECTED = 3,

    /// <summary>Node has authenticated (mTLS + JWT verified).</summary>
    AUTHENTICATED = 4,

    /// <summary>Node is active and participating in the KoreNet network.</summary>
    ACTIVE = 5,

    /// <summary>Node is temporarily suspended (e.g., governance action, anomaly detection).</summary>
    SUSPENDED = 6,

    /// <summary>Terminal: node has been decommissioned. Cannot be reactivated.</summary>
    DECOMMISSIONED = 7
}

/// <summary>State of a KoreNet session between nodes.</summary>
public enum SessionState
{
    /// <summary>Session initiated; awaiting handshake.</summary>
    INITIATED = 0,

    /// <summary>Handshake in progress (TLS + KoreID challenge-response).</summary>
    HANDSHAKING = 1,

    /// <summary>Transport established; awaiting authentication.</summary>
    ESTABLISHED = 2,

    /// <summary>Session authenticated (both parties verified).</summary>
    AUTHENTICATED = 3,

    /// <summary>Session is active and ready for settlement/messaging.</summary>
    ACTIVE = 4,

    /// <summary>Terminal: session terminated (either party, graceful or forced).</summary>
    TERMINATED = 5,

    /// <summary>Terminal: session expired due to inactivity.</summary>
    EXPIRED = 6
}

/// <summary>Type of KoreNet node.</summary>
public enum NodeType
{
    /// <summary>Sovereign sovereign: KoreNation genesis participant.</summary>
    SOVEREIGN = 0,

    /// <summary>Institutional: bank, clearinghouse, or regulated financial institution.</summary>
    INSTITUTIONAL = 1,

    /// <summary>Corridor gateway: routes settlement between networks.</summary>
    CORRIDOR_GATEWAY = 2,

    /// <summary>Observer: read-only participant (regulator, auditor).</summary>
    OBSERVER = 3,

    /// <summary>Integration partner: third-party integration node.</summary>
    INTEGRATION_PARTNER = 4
}

/// <summary>State of a connectivity corridor between two nodes.</summary>
public enum CorridorConnectionState
{
    INACTIVE = 0,
    ACTIVATING = 1,
    ACTIVE = 2,
    DEGRADED = 3,
    SUSPENDED = 4,
    TERMINATED = 5
}
