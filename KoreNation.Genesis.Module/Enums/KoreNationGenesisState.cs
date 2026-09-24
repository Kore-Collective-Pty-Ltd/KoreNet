namespace KoreNation.Genesis.Module.Enums;

/// <summary>
/// LOCKED — DO NOT ADD STATES WITHOUT DAO GOVERNANCE APPROVAL.
///
/// Canonical state machine for KoreNation genesis and live launch.
/// Transitions are strictly ordered; no state may be skipped.
/// Every transition emits an immutable audit event anchored to KoreChain.
///
/// Valid forward transitions:
///   DORMANT → GENESIS_ANCHORED
///   GENESIS_ANCHORED → PARTICIPANTS_ENROLLING
///   PARTICIPANTS_ENROLLING → PARTICIPANTS_ENROLLED
///   PARTICIPANTS_ENROLLED → CORRIDORS_ACTIVATING
///   CORRIDORS_ACTIVATING → CORRIDORS_ACTIVE
///   CORRIDORS_ACTIVE → SATOSHI_ARMING
///   SATOSHI_ARMING → SATOSHI_ARMED
///   SATOSHI_ARMED → LIVE
///
/// Emergency transitions (multi-sig required):
///   Any → SUSPENDED
///   SUSPENDED → resume state (prior non-terminal state)
///
/// Terminal transitions (DAO governance required, irreversible):
///   Any → HALTED
/// </summary>
public enum KoreNationGenesisState
{
    /// <summary>Initial state before any genesis activity. System is dormant.</summary>
    DORMANT = 0,

    /// <summary>Genesis Block 07 has been created and anchored to KoreChain. Network sealed.</summary>
    GENESIS_ANCHORED = 1,

    /// <summary>Participants are being enrolled and certified against KoreID.</summary>
    PARTICIPANTS_ENROLLING = 2,

    /// <summary>All required participants are enrolled, certified, and ready.</summary>
    PARTICIPANTS_ENROLLED = 3,

    /// <summary>Settlement corridors are being activated and health-checked.</summary>
    CORRIDORS_ACTIVATING = 4,

    /// <summary>All required corridors are active and passing health checks.</summary>
    CORRIDORS_ACTIVE = 5,

    /// <summary>S.A.T.O.S.H.I. Settlement Engine is undergoing pre-flight validation.</summary>
    SATOSHI_ARMING = 6,

    /// <summary>S.A.T.O.S.H.I. pre-flight passed. Engine is armed and ready. Awaiting launch authorization.</summary>
    SATOSHI_ARMED = 7,

    /// <summary>
    /// LIVE — KoreNation is fully operational.
    /// All participants active. All corridors open. Settlement engine processing.
    /// This is the target state. Transitions out require SUSPENDED or HALTED.
    /// </summary>
    LIVE = 8,

    /// <summary>Emergency suspension. Multi-sig required to enter and exit. Auditable.</summary>
    SUSPENDED = 9,

    /// <summary>
    /// TERMINAL — System permanently halted. Requires DAO governance to restart from DORMANT.
    /// Immutable once entered. All active transactions must be safely wound down first.
    /// </summary>
    HALTED = 10
}

/// <summary>
/// Reason category for a state transition. Used in audit records.
/// </summary>
public enum GenesisTransitionReason
{
    SYSTEM_INITIALIZATION = 0,
    GENESIS_BLOCK_ANCHORED = 1,
    PARTICIPANT_ENROLLMENT_STARTED = 2,
    ALL_PARTICIPANTS_ENROLLED = 3,
    CORRIDOR_ACTIVATION_STARTED = 4,
    ALL_CORRIDORS_ACTIVE = 5,
    SATOSHI_PREFLIGHT_STARTED = 6,
    SATOSHI_PREFLIGHT_PASSED = 7,
    LAUNCH_AUTHORIZATION_GRANTED = 8,
    EMERGENCY_SUSPENSION = 9,
    SUSPENSION_RESOLVED = 10,
    GOVERNANCE_HALT = 11
}
