namespace KoreNation.Genesis.Module.Enums;

/// <summary>
/// Role of a participant in the KoreNation ecosystem.
/// LOCKED — Roles define authorization scope. Do not add without security review.
/// </summary>
public enum ParticipantRole
{
    /// <summary>System-level commander. One of three required multi-sig signatories. Bryan Maiden holds this role.</summary>
    COMMANDER = 0,

    /// <summary>Operations controller. One of three required multi-sig signatories.</summary>
    OPERATOR = 1,

    /// <summary>Treasury custodian. One of three required multi-sig signatories.</summary>
    TREASURER = 2,

    /// <summary>Sentinel observer — monitors, escalates, but cannot authorize transactions.</summary>
    SENTINEL = 3,

    /// <summary>GBCC operational participant. Cross-border clearing role.</summary>
    GBCC_OPS = 4,

    /// <summary>KORS go-live coordinator. Controls corridor activation and handover.</summary>
    KORS = 5,

    /// <summary>Life participant — sovereign individual member.</summary>
    LIFE = 6,

    /// <summary>Laure participant — sovereign individual member.</summary>
    LAURE = 7,

    /// <summary>Institutional member with read/reporting access.</summary>
    INSTITUTIONAL_OBSERVER = 8,

    /// <summary>External integration partner with restricted API access.</summary>
    INTEGRATION_PARTNER = 9
}

/// <summary>
/// Enrollment state for a single participant. 
/// Tracks progression from registration to active participation.
/// </summary>
public enum ParticipantEnrollmentState
{
    PENDING_REGISTRATION = 0,
    REGISTERED = 1,
    PENDING_KYC = 2,
    KYC_VERIFIED = 3,
    PENDING_CERTIFICATION = 4,
    CERTIFIED = 5,
    ACTIVE = 6,
    SUSPENDED = 7,
    REVOKED = 8
}

/// <summary>
/// Corridor type between two KoreNet nodes.
/// </summary>
public enum CorridorType
{
    /// <summary>Settlement corridor for S.A.T.O.S.H.I transactions.</summary>
    SATOSHI_SETTLEMENT = 0,

    /// <summary>SWIFT/ISO20022 message corridor.</summary>
    SWIFT_MX = 1,

    /// <summary>Domestic RTGS corridor.</summary>
    RTGS = 2,

    /// <summary>Cross-border ACH/SEPA corridor.</summary>
    ACH_SEPA = 3,

    /// <summary>Crypto/DLT bridge corridor.</summary>
    DLT_BRIDGE = 4,

    /// <summary>Interbank nostro/vostro corridor.</summary>
    NOSTRO_VOSTRO = 5,

    /// <summary>Governance and audit data corridor.</summary>
    GOVERNANCE = 6
}

/// <summary>
/// Operational state of a settlement corridor.
/// </summary>
public enum CorridorState
{
    INACTIVE = 0,
    PROVISIONING = 1,
    HEALTH_CHECK_PENDING = 2,
    HEALTH_CHECK_FAILED = 3,
    ACTIVE = 4,
    DEGRADED = 5,
    SUSPENDED = 6
}
